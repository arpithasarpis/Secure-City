from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


class AuditLog(Base):
    """
    Immutable audit trail recording every critical action in the system.
    Strictly prevents exposing citizen personal identity to unauthorized roles.
    """
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    performed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    user_role = Column(String(50), nullable=False)
    details = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    complaint = relationship("Complaint", back_populates="audit_logs")
    actor = relationship("User", back_populates="audit_logs", foreign_keys=[performed_by])

    def __repr__(self):
        return f"<AuditLog id={self.id} action='{self.action}' role='{self.user_role}'>"
