from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.notification import Notification
from app.models.complaint import Complaint
from app.auth.dependencies import get_current_user
from app.schemas.notification import NotificationResponse, NotificationCountResponse

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=List[NotificationResponse])
def get_user_notifications(
    unread_only: bool = Query(False, description="Filter only unread notifications"),
    limit: int = Query(50, ge=1, le=100, description="Max records to return"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieve in-app notifications for the currently logged-in user.
    """
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if unread_only:
        query = query.filter(Notification.is_read == False)
    
    notifications = query.order_by(Notification.created_at.desc()).limit(limit).all()
    
    # Enrich with complaint case ID
    result = []
    for n in notifications:
        case_id = n.complaint.complaint_id if n.complaint else None
        res_item = NotificationResponse(
            id=n.id,
            user_id=n.user_id,
            complaint_id=n.complaint_id,
            complaint_case_id=case_id,
            message=n.message,
            is_read=n.is_read,
            created_at=n.created_at
        )
        result.append(res_item)
    return result


@router.get("/unread-count", response_model=NotificationCountResponse)
def get_unread_notification_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get the total and unread notification counts for UI badge counters.
    """
    total = db.query(Notification).filter(Notification.user_id == current_user.id).count()
    unread = db.query(Notification).filter(Notification.user_id == current_user.id, Notification.is_read == False).count()
    return NotificationCountResponse(total=total, unread=unread)


@router.put("/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_as_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mark an individual notification as read.
    """
    notif = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id
    ).first()

    if not notif:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )

    notif.is_read = True
    db.commit()
    db.refresh(notif)

    case_id = notif.complaint.complaint_id if notif.complaint else None
    return NotificationResponse(
        id=notif.id,
        user_id=notif.user_id,
        complaint_id=notif.complaint_id,
        complaint_case_id=case_id,
        message=notif.message,
        is_read=notif.is_read,
        created_at=notif.created_at
    )


@router.put("/mark-all-read", response_model=dict)
def mark_all_notifications_as_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mark all unread notifications for the user as read.
    """
    updated_count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read == False)
        .update({"is_read": True})
    )
    db.commit()
    return {"status": "success", "updated_count": updated_count}
