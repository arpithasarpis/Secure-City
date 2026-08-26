from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.models.complaint import Complaint, StatusHistory
from app.models.notification import Notification
from app.models.audit import AuditLog
from app.auth.dependencies import require_roles
from app.schemas.complaint import (
    ComplaintResponse,
    ComplaintDetailResponse,
    StatusHistoryResponse,
    StatusUpdate,
    RemarkCreate
)
from app.utils.crypto import decrypt_pii

router = APIRouter(prefix="/pwd", tags=["PWD Dashboard"])

PWD_ALLOWED_STATUSES = [
    "Submitted",
    "PWD Assigned",
    "Received",
    "Site Inspection",
    "Estimate Prepared",
    "Approval Pending",
    "Work Started",
    "Work Completed",
    "Resolved",
    "Closed"
]


class PWDComplaintDetailResponse(ComplaintDetailResponse):
    citizen_name: Optional[str] = "[Protected Anonymous]"
    citizen_contact: Optional[str] = "[Protected Anonymous]"
    citizen_email: Optional[str] = "[Protected Anonymous]"


class PWDDashboardStats(BaseModel):
    total_complaints: int
    pending: int
    in_progress: int
    resolved: int


@router.get("/statistics", response_model=PWDDashboardStats)
def get_pwd_statistics(
    current_user: User = Depends(require_roles(UserRole.PWD, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """Returns dashboard statistics for PWD officials."""
    pwd_complaints = db.query(Complaint).filter(Complaint.authority_type == "PWD")

    total = pwd_complaints.count()
    pending_count = pwd_complaints.filter(
        Complaint.status.in_(["Submitted", "PWD Assigned"])
    ).count()
    in_progress_count = pwd_complaints.filter(
        Complaint.status.in_(["Received", "Site Inspection", "Estimate Prepared", "Approval Pending", "Work Started"])
    ).count()
    resolved_count = pwd_complaints.filter(
        Complaint.status.in_(["Work Completed", "Resolved", "Closed"])
    ).count()

    return PWDDashboardStats(
        total_complaints=total,
        pending=pending_count,
        in_progress=in_progress_count,
        resolved=resolved_count
    )


@router.get("/complaints", response_model=List[ComplaintResponse])
def get_pwd_complaints(
    status_filter: Optional[str] = Query(None),
    category_filter: Optional[str] = Query(None),
    current_user: User = Depends(require_roles(UserRole.PWD, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """List all PWD Infrastructure complaints. Citizen identity protected."""
    query = db.query(Complaint).filter(Complaint.authority_type == "PWD")
    if status_filter:
        query = query.filter(Complaint.status == status_filter)
    if category_filter:
        query = query.filter(Complaint.category == category_filter)
    return query.order_by(Complaint.created_at.desc()).all()


@router.get("/complaints/{complaint_identifier}", response_model=PWDComplaintDetailResponse)
def get_pwd_complaint_details(
    complaint_identifier: str,
    current_user: User = Depends(require_roles(UserRole.PWD, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """View complete PWD complaint details. Citizen identity protected unless disclosed."""
    complaint = None
    if complaint_identifier.isdigit():
        complaint = db.query(Complaint).filter(
            Complaint.id == int(complaint_identifier), Complaint.authority_type == "PWD"
        ).first()
    if not complaint:
        complaint = db.query(Complaint).filter(
            Complaint.complaint_id == complaint_identifier.strip(), Complaint.authority_type == "PWD"
        ).first()

    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"PWD complaint '{complaint_identifier}' not found."
        )

    history_items = []
    for h in complaint.status_history:
        actor_name = h.actor.username if h.actor else "System"
        history_items.append(
            StatusHistoryResponse(
                id=h.id,
                complaint_id=h.complaint_id,
                old_status=h.old_status,
                new_status=h.new_status,
                remarks=h.remarks,
                changed_at=h.changed_at,
                changed_by_name=actor_name
            )
        )

    response_data = PWDComplaintDetailResponse.model_validate(complaint)
    response_data.status_history = history_items

    if complaint.identity_disclosed and complaint.citizen and complaint.citizen.citizen_profile:
        response_data.citizen_name = decrypt_pii(complaint.citizen.citizen_profile.encrypted_name)
        response_data.citizen_contact = decrypt_pii(complaint.citizen.citizen_profile.encrypted_phone)
        response_data.citizen_email = decrypt_pii(complaint.citizen.citizen_profile.encrypted_email)
    else:
        response_data.citizen_name = "[Protected Anonymous - Not Disclosed]"
        response_data.citizen_contact = "[Protected Anonymous]"
        response_data.citizen_email = "[Protected Anonymous]"

    return response_data


@router.put("/complaints/{complaint_identifier}/status", response_model=PWDComplaintDetailResponse)
def update_pwd_complaint_status(
    complaint_identifier: str,
    update_in: StatusUpdate,
    current_user: User = Depends(require_roles(UserRole.PWD, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    Update PWD complaint through workflow:
    PWD Assigned → Received → Site Inspection → Estimate Prepared → Approval Pending
    → Work Started → Work Completed → Resolved
    """
    if update_in.status not in PWD_ALLOWED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid PWD status. Allowed: {PWD_ALLOWED_STATUSES}"
        )

    complaint = None
    if complaint_identifier.isdigit():
        complaint = db.query(Complaint).filter(
            Complaint.id == int(complaint_identifier), Complaint.authority_type == "PWD"
        ).first()
    if not complaint:
        complaint = db.query(Complaint).filter(
            Complaint.complaint_id == complaint_identifier.strip(), Complaint.authority_type == "PWD"
        ).first()

    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PWD complaint not found")

    old_status = complaint.status
    new_status = update_in.status
    complaint.status = new_status
    db.flush()

    history_entry = StatusHistory(
        complaint_id=complaint.id,
        old_status=old_status,
        new_status=new_status,
        remarks=update_in.remarks or f"PWD status updated by {current_user.username}",
        changed_by=current_user.id
    )
    db.add(history_entry)

    audit = AuditLog(
        complaint_id=complaint.id,
        action=f"PWD status changed to {new_status}",
        performed_by=current_user.id,
        user_role=current_user.role.value,
        details=f"PWD complaint {complaint.complaint_id} updated to {new_status}. Remarks: {update_in.remarks}"
    )
    db.add(audit)

    if complaint.citizen_id:
        msg = f"Your PWD complaint {complaint.complaint_id} status has been updated to '{new_status}'."
        if update_in.remarks:
            msg += f" Remarks: {update_in.remarks}"
        notif = Notification(user_id=complaint.citizen_id, complaint_id=complaint.id, message=msg)
        db.add(notif)

    db.commit()
    db.refresh(complaint)
    return get_pwd_complaint_details(complaint_identifier, current_user, db)


@router.post("/complaints/{complaint_identifier}/remarks", response_model=PWDComplaintDetailResponse)
def add_pwd_remarks(
    complaint_identifier: str,
    remark_in: RemarkCreate,
    current_user: User = Depends(require_roles(UserRole.PWD, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """Add official PWD engineer remarks to an active complaint."""
    complaint = None
    if complaint_identifier.isdigit():
        complaint = db.query(Complaint).filter(
            Complaint.id == int(complaint_identifier), Complaint.authority_type == "PWD"
        ).first()
    if not complaint:
        complaint = db.query(Complaint).filter(
            Complaint.complaint_id == complaint_identifier.strip(), Complaint.authority_type == "PWD"
        ).first()

    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PWD complaint not found")

    history_entry = StatusHistory(
        complaint_id=complaint.id,
        old_status=complaint.status,
        new_status=complaint.status,
        remarks=remark_in.remarks,
        changed_by=current_user.id
    )
    db.add(history_entry)

    audit = AuditLog(
        complaint_id=complaint.id,
        action="PWD remark added",
        performed_by=current_user.id,
        user_role=current_user.role.value,
        details=f"PWD remark: {remark_in.remarks}"
    )
    db.add(audit)

    db.commit()
    db.refresh(complaint)
    return get_pwd_complaint_details(complaint_identifier, current_user, db)
