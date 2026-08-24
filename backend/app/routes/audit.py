from typing import List, Optional, Dict
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.user import User, UserRole
from app.models.audit import AuditLog
from app.models.complaint import Complaint
from app.auth.dependencies import require_roles
from app.schemas.audit import AuditLogResponse, AuditStatsResponse

router = APIRouter(prefix="/audit", tags=["Audit Trail"])


@router.get("", response_model=List[AuditLogResponse])
def get_audit_logs(
    complaint_id: Optional[str] = Query(None, description="Filter by Complaint/Case ID"),
    action: Optional[str] = Query(None, description="Filter by action keyword"),
    user_role: Optional[str] = Query(None, description="Filter by user role"),
    limit: int = Query(100, ge=1, le=500, description="Max logs to retrieve"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    Retrieve internal system audit logs (Admin only).
    Logs chronological record of creations, categorizations, routings, status updates, remarks, and closures.
    """
    query = db.query(AuditLog)

    if complaint_id:
        # Check if integer ID or string case ID
        if complaint_id.isdigit():
            query = query.filter(AuditLog.complaint_id == int(complaint_id))
        else:
            c = db.query(Complaint).filter(Complaint.complaint_id == complaint_id.strip()).first()
            if c:
                query = query.filter(AuditLog.complaint_id == c.id)
            else:
                return []

    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action}%"))

    if user_role:
        query = query.filter(AuditLog.user_role == user_role)

    logs = query.order_by(AuditLog.timestamp.desc()).offset(offset).limit(limit).all()

    # Format responses with actor usernames and Case IDs
    results = []
    for log in logs:
        actor_name = log.actor.username if log.actor else "System"
        case_id = log.complaint.complaint_id if log.complaint else None
        results.append(
            AuditLogResponse(
                id=log.id,
                complaint_id=log.complaint_id,
                complaint_case_id=case_id,
                action=log.action,
                performed_by=log.performed_by,
                performed_by_name=actor_name,
                user_role=log.user_role,
                details=log.details,
                timestamp=log.timestamp
            )
        )
    return results


@router.get("/stats", response_model=AuditStatsResponse)
def get_audit_statistics(
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """
    Aggregated summary of system actions and event metrics.
    """
    total = db.query(AuditLog).count()
    
    # Action breakdown
    action_counts = (
        db.query(AuditLog.action, func.count(AuditLog.id))
        .group_by(AuditLog.action)
        .all()
    )
    breakdown: Dict[str, int] = {row[0]: row[1] for row in action_counts}

    return AuditStatsResponse(
        total_events=total,
        action_breakdown=breakdown
    )
