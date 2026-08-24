from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.user import User, UserRole
from app.models.complaint import Complaint, StatusHistory, PoliceStatus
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

router = APIRouter(prefix="/police", tags=["Police Dashboard"])

POLICE_ALLOWED_STATUSES = [
    "Submitted",
    "Case Generated",
    "Acknowledged",
    "Investigation in Progress",
    "Resolved",
    "Closed"
]


class PoliceCaseDetailResponse(ComplaintDetailResponse):
    citizen_name: Optional[str] = "[Protected Anonymous]"
    citizen_contact: Optional[str] = "[Protected Anonymous]"
    citizen_email: Optional[str] = "[Protected Anonymous]"


class PoliceDashboardStats(BaseModel):
    total_cases: int
    new_cases: int
    under_investigation: int
    resolved_cases: int


@router.get("/statistics", response_model=PoliceDashboardStats)
def get_police_statistics(
    current_user: User = Depends(require_roles(UserRole.POLICE, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    Returns dashboard statistics for police officials:
    - Total Cases
    - New Cases (Submitted / Case Generated)
    - Investigation in Progress (Acknowledged / Investigation in Progress)
    - Resolved Cases (Resolved / Closed)
    """
    police_complaints = db.query(Complaint).filter(Complaint.authority_type == "Police")
    
    total = police_complaints.count()
    new_count = police_complaints.filter(Complaint.status.in_(["Submitted", "Case Generated"])).count()
    investigating_count = police_complaints.filter(Complaint.status.in_(["Acknowledged", "Investigation in Progress"])).count()
    resolved_count = police_complaints.filter(Complaint.status.in_(["Resolved", "Closed"])).count()

    return PoliceDashboardStats(
        total_cases=total,
        new_cases=new_count,
        under_investigation=investigating_count,
        resolved_cases=resolved_count
    )


@router.get("/cases", response_model=List[ComplaintResponse])
def get_police_cases(
    status_filter: Optional[str] = Query(None, description="Filter by status (e.g. 'Case Generated', 'Investigation in Progress')"),
    category_filter: Optional[str] = Query(None, description="Filter by category (e.g. 'Theft', 'Robbery')"),
    current_user: User = Depends(require_roles(UserRole.POLICE, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    List all Law and Order / Police cases assigned to the department.
    Citizen identity is NOT exposed.
    """
    query = db.query(Complaint).filter(Complaint.authority_type == "Police")
    if status_filter:
        query = query.filter(Complaint.status == status_filter)
    if category_filter:
        query = query.filter(Complaint.category == category_filter)
    
    return query.order_by(Complaint.created_at.desc()).all()


@router.get("/cases/{case_identifier}", response_model=PoliceCaseDetailResponse)
def get_police_case_details(
    case_identifier: str,
    current_user: User = Depends(require_roles(UserRole.POLICE, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    View complete case details, location coordinates, and timeline history.
    Citizen identity is strictly protected unless citizen provided consent (identity_disclosed == True).
    """
    complaint = None
    if case_identifier.isdigit():
        complaint = db.query(Complaint).filter(Complaint.id == int(case_identifier), Complaint.authority_type == "Police").first()
    if not complaint:
        complaint = db.query(Complaint).filter(Complaint.complaint_id == case_identifier.strip(), Complaint.authority_type == "Police").first()

    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Police case '{case_identifier}' not found."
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

    response_data = PoliceCaseDetailResponse.model_validate(complaint)
    response_data.status_history = history_items

    # Identity Protection Check (Section 11 & 12)
    if complaint.identity_disclosed and complaint.citizen and complaint.citizen.citizen_profile:
        response_data.citizen_name = decrypt_pii(complaint.citizen.citizen_profile.encrypted_name)
        response_data.citizen_contact = decrypt_pii(complaint.citizen.citizen_profile.encrypted_phone)
        response_data.citizen_email = decrypt_pii(complaint.citizen.citizen_profile.encrypted_email)
    else:
        response_data.citizen_name = "[Protected Anonymous - Not Disclosed]"
        response_data.citizen_contact = "[Protected Anonymous]"
        response_data.citizen_email = "[Protected Anonymous]"

    return response_data


@router.put("/cases/{case_identifier}/status", response_model=PoliceCaseDetailResponse)
def update_case_status(
    case_identifier: str,
    update_in: StatusUpdate,
    current_user: User = Depends(require_roles(UserRole.POLICE, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    Update police case status through standard workflow:
    Submitted -> Case Generated -> Acknowledged -> Investigation in Progress -> Resolved -> Closed
    Generates status history, audit log, and citizen in-app notification.
    """
    if update_in.status not in POLICE_ALLOWED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid police status '{update_in.status}'. Allowed: {POLICE_ALLOWED_STATUSES}"
        )

    complaint = None
    if case_identifier.isdigit():
        complaint = db.query(Complaint).filter(Complaint.id == int(case_identifier), Complaint.authority_type == "Police").first()
    if not complaint:
        complaint = db.query(Complaint).filter(Complaint.complaint_id == case_identifier.strip(), Complaint.authority_type == "Police").first()

    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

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
        audit_action = "Complaint resolved"
    elif new_status == "Closed":
        audit_action = "Complaint closed"

    audit = AuditLog(
        complaint_id=complaint.id,
        action=audit_action,
        performed_by=current_user.id,
        user_role=current_user.role.value,
        details=f"Police case {complaint.complaint_id} status updated to {new_status}. Remarks: {update_in.remarks}"
    )
    db.add(audit)

    # 4. Generate in-app Notification for citizen if linked
    if complaint.citizen_id:
        notification_msg = f"Your case {complaint.complaint_id} status has been updated to '{new_status}' by the Police Department."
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

    return get_police_case_details(case_identifier, current_user, db)


@router.post("/cases/{case_identifier}/remarks", response_model=PoliceCaseDetailResponse)
def add_case_remarks(
    case_identifier: str,
    remark_in: RemarkCreate,
    current_user: User = Depends(require_roles(UserRole.POLICE, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    Add official investigation notes/remarks to an active police case.
    """
    complaint = None
    if case_identifier.isdigit():
        complaint = db.query(Complaint).filter(Complaint.id == int(case_identifier), Complaint.authority_type == "Police").first()
    if not complaint:
        complaint = db.query(Complaint).filter(Complaint.complaint_id == case_identifier.strip(), Complaint.authority_type == "Police").first()

    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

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
        details=f"Remark added to case {complaint.complaint_id}: {remark_in.remarks}"
    )
    db.add(audit)

    db.commit()
    db.refresh(complaint)

    return get_police_case_details(case_identifier, current_user, db)
