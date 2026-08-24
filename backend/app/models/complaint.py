from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class ComplaintType(str, enum.Enum):
    LAW_AND_ORDER = "Law and Order"
    CIVIC = "Civic"


class LawAndOrderCategory(str, enum.Enum):
    THEFT = "Theft"
    HARASSMENT = "Harassment"
    ACCIDENT = "Accident"
    SUSPICIOUS_ACTIVITY = "Suspicious Activity"
    ROBBERY = "Robbery"


class CivicCategory(str, enum.Enum):
    STREET_LIGHT = "Street Light"
    GARBAGE = "Garbage"
    WATER_SUPPLY = "Water Supply"
    ROAD_MAINTENANCE = "Road Maintenance"
    DRAINAGE = "Drainage"


class PoliceStatus(str, enum.Enum):
    SUBMITTED = "Submitted"
    CASE_GENERATED = "Case Generated"
    ACKNOWLEDGED = "Acknowledged"
    INVESTIGATION_IN_PROGRESS = "Investigation in Progress"
    RESOLVED = "Resolved"
    CLOSED = "Closed"


class PanchayatStatus(str, enum.Enum):
    SUBMITTED = "Submitted"
    ACKNOWLEDGED = "Acknowledged"
    IN_PROGRESS = "In Progress"
    RESOLVED = "Resolved"


class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(String(50), unique=True, index=True, nullable=False)  # e.g. POL-2026-00001 or CIV-2026-00001
    citizen_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    complaint_type = Column(String(50), nullable=False, index=True)             # "Law and Order" or "Civic"
    category = Column(String(100), nullable=False, index=True)                  # "Theft", "Street Light", etc.
    description = Column(Text, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    location_name = Column(String(255), nullable=True)
    
    authority_type = Column(String(50), nullable=False)                         # "Police" or "Panchayat"
    authority_id = Column(Integer, ForeignKey("authorities.id", ondelete="SET NULL"), nullable=True, index=True)
    status = Column(String(50), nullable=False, default="Submitted", index=True)
    confidence_score = Column(Float, nullable=True, default=0.0)
    identity_disclosed = Column(Boolean, default=False, nullable=False)
    media_url = Column(Text, nullable=True)                                     # URL or path to uploaded image or video evidence
    media_type = Column(String(50), nullable=True)                             # "image" or "video"
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    citizen = relationship("User", back_populates="complaints", foreign_keys=[citizen_id])
    assigned_authority = relationship("Authority", back_populates="complaints")
    status_history = relationship("StatusHistory", back_populates="complaint", cascade="all, delete-orphan", order_by="StatusHistory.changed_at.desc()")
    notifications = relationship("Notification", back_populates="complaint", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="complaint", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Complaint complaint_id='{self.complaint_id}' category='{self.category}' status='{self.status}'>"


class StatusHistory(Base):
    __tablename__ = "status_history"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True)
    old_status = Column(String(50), nullable=False)
    new_status = Column(String(50), nullable=False)
    remarks = Column(Text, nullable=True)
    changed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    changed_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    complaint = relationship("Complaint", back_populates="status_history")
    actor = relationship("User", back_populates="status_updates", foreign_keys=[changed_by])

    def __repr__(self):
        return f"<StatusHistory complaint_id={self.complaint_id} transition='{self.old_status}'->'{self.new_status}'>"
