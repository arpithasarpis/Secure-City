from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class UserRole(str, enum.Enum):
    CITIZEN = "Citizen"
    POLICE = "Police Official"
    PANCHAYAT = "Panchayat Official"
    PWD = "PWD Official"
    MUNICIPAL = "Municipal Official"
    ADMIN = "Admin"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(SQLEnum(UserRole), default=UserRole.CITIZEN, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    citizen_profile = relationship("CitizenProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    complaints = relationship("Complaint", back_populates="citizen", foreign_keys="Complaint.citizen_id")
    status_updates = relationship("StatusHistory", back_populates="actor", foreign_keys="StatusHistory.changed_by")
    notifications = relationship("Notification", back_populates="recipient", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="actor", foreign_keys="AuditLog.performed_by")

    def __repr__(self):
        return f"<User id={self.id} username='{self.username}' role='{self.role}'>"


class CitizenProfile(Base):
    """
    Stores encrypted PII separately from public user and complaint records.
    Never exposed to police or panchayat officials unless explicit disclosure is granted.
    """
    __tablename__ = "citizen_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    encrypted_name = Column(String(500), nullable=True)
    encrypted_phone = Column(String(500), nullable=True)
    encrypted_email = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationship
    user = relationship("User", back_populates="citizen_profile")

    def __repr__(self):
        return f"<CitizenProfile id={self.id} user_id={self.user_id}>"
