from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.models.complaint import Complaint, StatusHistory, PanchayatStatus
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

router = APIRouter(prefix="/panchayat", tags=["Panchayat Dashboard"])

PANCHAYAT_ALLOWED_STATUSES = [
    "Submitted",
    "Acknowledged",
    "In Progress",
    "Resolved"
]


class PanchayatComplaintDetailResponse(ComplaintDetailResponse):
    citizen_name: Optional[str] = "[Protected Anonymous]"
    citizen_contact: Optional[str] = "[Protected Anonymous]"
    citizen_email: Optional[str] = "[Protected Anonymous]"


class PanchayatDashboardStats(BaseModel):
    total_complaints: int
    submitted: int
    acknowledged: int
    in_progress: int
    resolved: int


@router.get("/statistics", response_model=PanchayatDashboardStats)
def get_panchayat_statistics(
    current_user: User = Depends(require_roles(UserRole.PANCHAYAT, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    Returns dashboard statistics for Grama Panchayat officials:
    - Total Complaints
    - Submitted
    - Acknowledged
    - In Progress
    - Resolved
    """
    civic_complaints = db.query(Complaint).filter(Complaint.authority_type == "Panchayat")
    
    total = civic_complaints.count()
    sub_count = civic_complaints.filter(Complaint.status == "Submitted").count()
    ack_count = civic_complaints.filter(Complaint.status == "Acknowledged").count()
    prog_count = civic_complaints.filter(Complaint.status == "In Progress").count()
    res_count = civic_complaints.filter(Complaint.status == "Resolved").count()

    return PanchayatDashboardStats(
        total_complaints=total,
        submitted=sub_count,
        acknowledged=ack_count,
        in_progress=prog_count,
        resolved=res_count
    )


@router.get("/complaints", response_model=List[ComplaintResponse])
def get_panchayat_complaints(
    status_filter: Optional[str] = Query(None, description="Filter by status (e.g. 'Submitted', 'In Progress')"),
    category_filter: Optional[str] = Query(None, description="Filter by category (e.g. 'Street Light', 'Garbage')"),
    current_user: User = Depends(require_roles(UserRole.PANCHAYAT, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    List all Civic / Grama Panchayat complaints assigned to the department.
    Citizen identity is protected by default.
    """
    query = db.query(Complaint).filter(Complaint.authority_type == "Panchayat")
    if status_filter:
        query = query.filter(Complaint.status == status_filter)
    if category_filter:
        query = query.filter(Complaint.category == category_filter)
    
    return query.order_by(Complaint.created_at.desc()).all()


@router.get("/complaints/{complaint_identifier}", response_model=PanchayatComplaintDetailResponse)
def get_panchayat_complaint_details(
    complaint_identifier: str,
    current_user: User = Depends(require_roles(UserRole.PANCHAYAT, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    View complete civic complaint details, landmark location, and status history.
    Citizen identity is protected unless consent was granted (identity_disclosed == True).
    """
    complaint = None
    if complaint_identifier.isdigit():
        complaint = db.query(Complaint).filter(Complaint.id == int(complaint_identifier), Complaint.authority_type == "Panchayat").first()
    if not complaint:
        complaint = db.query(Complaint).filter(Complaint.complaint_id == complaint_identifier.strip(), Complaint.authority_type == "Panchayat").first()

    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Panchayat complaint '{complaint_identifier}' not found."
        )

    # Build status history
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

    response_data = PanchayatComplaintDetailResponse.model_validate(complaint)
    response_data.status_history = history_items

    # Identity Protection Check
    if complaint.identity_disclosed and complaint.citizen and complaint.citizen.citizen_profile:
        response_data.citizen_name = decrypt_pii(complaint.citizen.citizen_profile.encrypted_name)
        response_data.citizen_contact = decrypt_pii(complaint.citizen.citizen_profile.encrypted_phone)
        response_data.citizen_email = decrypt_pii(complaint.citizen.citizen_profile.encrypted_email)
    else:
        response_data.citizen_name = "[Protected Anonymous - Not Disclosed]"
        response_data.citizen_contact = "[Protected Anonymous]"
        response_data.citizen_email = "[Protected Anonymous]"

    return response_data


@router.put("/complaints/{complaint_identifier}/status", response_model=PanchayatComplaintDetailResponse)
def update_panchayat_complaint_status(
    complaint_identifier: str,
    update_in: StatusUpdate,
    current_user: User = Depends(require_roles(UserRole.PANCHAYAT, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    Update civic complaint status through Panchayat workflow:
    Submitted -> Acknowledged -> In Progress -> Resolved
    Generates status history, audit log, and citizen in-app notification.
    """
    if update_in.status not in PANCHAYAT_ALLOWED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid panchayat status '{update_in.status}'. Allowed: {PANCHAYAT_ALLOWED_STATUSES}"
        )

    complaint = None
    if complaint_identifier.isdigit():
        complaint = db.query(Complaint).filter(Complaint.id == int(complaint_identifier), Complaint.authority_type == "Panchayat").first()
    if not complaint:
        complaint = db.query(Complaint).filter(Complaint.complaint_id == complaint_identifier.strip(), Complaint.authority_type == "Panchayat").first()

    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    old_status = complaint.status
    new_status = update_in.status

    # 1. Update Complaint Status
    complaint.status = new_status
    db.flush()

    # 2. Record StatusHistory transition
    history_entry = StatusHistory(
        complaint_id=complaint.id,
        old_status=old_status,
        new_status=new_status,
        remarks=update_in.remarks or f"Status updated by {current_user.username}",
        changed_by=current_user.id
    )
    db.add(history_entry)

    # 3. Create AuditLog entry
    audit_action = f"Status changed from {old_status} to {new_status}"
    if new_status == "Resolved":
        audit_action = "Civic complaint resolved"

    audit = AuditLog(
        complaint_id=complaint.id,
        action=audit_action,
        performed_by=current_user.id,
        user_role=current_user.role.value,
        details=f"Panchayat complaint {complaint.complaint_id} status updated to {new_status}. Remarks: {update_in.remarks}"
    )
    db.add(audit)

    # 4. Generate in-app Notification for citizen if linked
    if complaint.citizen_id:
        notification_msg = f"Your civic complaint {complaint.complaint_id} has been marked as '{new_status}' by the Grama Panchayat."
        if update_in.remarks:
            notification_msg += f" Remarks: {update_in.remarks}"
        notif = Notification(
            user_id=complaint.citizen_id,
            complaint_id=complaint.id,
            message=notification_msg
        )
        db.add(notif)

    db.commit()
    db.refresh(complaint)

    return get_panchayat_complaint_details(complaint_identifier, current_user, db)


@router.post("/complaints/{complaint_identifier}/remarks", response_model=PanchayatComplaintDetailResponse)
def add_panchayat_remarks(
    complaint_identifier: str,
    remark_in: RemarkCreate,
    current_user: User = Depends(require_roles(UserRole.PANCHAYAT, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    Add civic action/maintenance remarks to an active complaint.
    """
    complaint = None
    if complaint_identifier.isdigit():
        complaint = db.query(Complaint).filter(Complaint.id == int(complaint_identifier), Complaint.authority_type == "Panchayat").first()
    if not complaint:
        complaint = db.query(Complaint).filter(Complaint.complaint_id == complaint_identifier.strip(), Complaint.authority_type == "Panchayat").first()

    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    # Record remark in status history
    history_entry = StatusHistory(
        complaint_id=complaint.id,
        old_status=complaint.status,
        new_status=complaint.status,
        remarks=remark_in.remarks,
        changed_by=current_user.id
    )
    db.add(history_entry)

    # Audit log
    audit = AuditLog(
        complaint_id=complaint.id,
        action="Remark added",
        performed_by=current_user.id,
        user_role=current_user.role.value,
        details=f"Remark added to civic complaint {complaint.complaint_id}: {remark_in.remarks}"
    )
    db.add(audit)

    db.commit()
    db.refresh(complaint)

    return get_panchayat_complaint_details(complaint_identifier, current_user, db)
