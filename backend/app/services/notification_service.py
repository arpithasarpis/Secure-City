from typing import Optional
from sqlalchemy.orm import Session
from app.models.notification import Notification
from app.models.complaint import Complaint


class NotificationService:
    """
    Modular notification delivery service.
    Currently manages in-app notifications, and provides extensible hook points
    for future external integrations (Email / SMS / WhatsApp / Push Notifications).
    """

    @staticmethod
    def send_status_notification(
        db: Session,
        complaint: Complaint,
        new_status: str,
        remarks: Optional[str] = None
    ) -> Optional[Notification]:
        """
        Creates and persists an in-app notification for the citizen who filed the complaint.
        """
        if not complaint.citizen_id:
            return None

        # Template messages based on authority and status
        if complaint.authority_type == "Police":
            if new_status == "Acknowledged":
                msg = f"Your case {complaint.complaint_id} has been acknowledged by the Police Department."
            elif new_status == "Investigation in Progress":
                msg = f"Your case {complaint.complaint_id} is currently under investigation by the Police."
            elif new_status in ["Resolved", "Closed"]:
                msg = f"Your case {complaint.complaint_id} has been {new_status.lower()} by the Police."
            else:
                msg = f"Your police case {complaint.complaint_id} status is now '{new_status}'."
        else:
            if new_status == "Acknowledged":
                msg = f"Your complaint {complaint.complaint_id} has been acknowledged by the Grama Panchayat."
            elif new_status == "In Progress":
                msg = f"Your civic complaint {complaint.complaint_id} is currently in progress."
            elif new_status == "Resolved":
                msg = f"Your civic complaint {complaint.complaint_id} has been marked as resolved."
            else:
                msg = f"Your complaint {complaint.complaint_id} status updated to '{new_status}'."

        if remarks:
            msg += f" Remarks: {remarks}"

        notif = Notification(
            user_id=complaint.citizen_id,
            complaint_id=complaint.id,
            message=msg,
            is_read=False
        )
        db.add(notif)
        db.flush()

        # Modular dispatch hooks for future external notification channels:
        NotificationService._dispatch_external_sms(complaint, msg)
        NotificationService._dispatch_external_email(complaint, msg)

        return notif

    @staticmethod
    def _dispatch_external_sms(complaint: Complaint, message: str):
        """Extensible adapter hook for SMS / WhatsApp gateway."""
        pass  # Ready for Twilio / Gupshup / WhatsApp Cloud API integration

    @staticmethod
    def _dispatch_external_email(complaint: Complaint, message: str):
        """Extensible adapter hook for SMTP / SendGrid email service."""
        pass  # Ready for SMTP / SendGrid email dispatch
