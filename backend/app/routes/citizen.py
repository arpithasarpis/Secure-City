from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.models.complaint import Complaint, StatusHistory
from app.auth.dependencies import get_current_user
from app.schemas.complaint import (
    ComplaintResponse,
    ComplaintDetailResponse,
    StatusHistoryResponse
)

router = APIRouter(prefix="/citizen", tags=["Citizen Dashboard & Tracking"])


class CitizenDashboardStats(BaseModel):
    total_complaints: int
    active_complaints: int
    resolved_complaints: int


@router.get("/statistics", response_model=CitizenDashboardStats)
def get_citizen_statistics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns dashboard statistics for the currently logged-in citizen:
    - Total Complaints
    - Active Complaints (Submitted / Case Generated / Acknowledged / In Progress / Investigation in Progress)
    - Resolved Complaints (Resolved / Closed)
    """
    user_complaints = db.query(Complaint).filter(Complaint.citizen_id == current_user.id)
    
    total = user_complaints.count()
    resolved = user_complaints.filter(Complaint.status.in_(["Resolved", "Closed"])).count()
    active = total - resolved

    return CitizenDashboardStats(
        total_complaints=total,
        active_complaints=active,
        resolved_complaints=resolved
    )


@router.get("/complaints", response_model=List[ComplaintResponse])
def get_citizen_complaint_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieve all civic and law-and-order complaints filed by the current citizen.
    """
    return (
        db.query(Complaint)
        .filter(Complaint.citizen_id == current_user.id)
        .order_by(Complaint.created_at.desc())
        .all()
    )


@router.get("/track/{case_identifier}", response_model=ComplaintDetailResponse)
def track_complaint_by_case_id(
    case_identifier: str,
    db: Session = Depends(get_db)
):
    """
    Public tracking endpoint for citizens to look up the real-time status and timeline
    of any complaint/case by Case ID (e.g. POL-2026-00001, CIV-2026-00001).
    Strictly protects sensitive identity information.
    """
    clean_id = case_identifier.strip()
    complaint = None
    if clean_id.isdigit():
        complaint = db.query(Complaint).filter(Complaint.id == int(clean_id)).first()
    if not complaint:
        complaint = db.query(Complaint).filter(Complaint.complaint_id == clean_id).first()

    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No case found with Case ID '{case_identifier}'."
        )

    # Format status history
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

    response_data = ComplaintDetailResponse.model_validate(complaint)
    response_data.status_history = history_items
    return response_data
