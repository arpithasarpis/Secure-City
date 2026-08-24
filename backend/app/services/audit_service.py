from typing import Optional
from sqlalchemy.orm import Session
from app.models.audit import AuditLog


class AuditService:
    """
    Centralized event logger recording system actions immutably into the database.
    """

    @staticmethod
    def log(
        db: Session,
        action: str,
        user_role: str,
        complaint_id: Optional[int] = None,
        performed_by: Optional[int] = None,
        details: Optional[str] = None
    ) -> AuditLog:
        """
        Record a new audit log entry.
        """
        audit_entry = AuditLog(
            complaint_id=complaint_id,
            action=action,
            performed_by=performed_by,
            user_role=user_role,
            details=details
        )
        db.add(audit_entry)
        db.flush()
        return audit_entry
