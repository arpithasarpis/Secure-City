import os
import sys
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

# Ensure backend directory is on sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.database import Base
from app.models import (
    User,
    CitizenProfile,
    UserRole,
    Authority,
    AuthorityType,
    Complaint,
    StatusHistory,
    Notification,
    AuditLog,
)

# Test in-memory SQLite database
TEST_DB_URL = "sqlite:///:memory:"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def db():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def test_table_creation(db):
    """Verify all 7 required tables are created in the database schema."""
    inspector = inspect(engine)
    table_names = inspector.get_table_names()
    
    expected_tables = {
        "users",
        "citizen_profiles",
        "authorities",
        "complaints",
        "status_history",
        "notifications",
        "audit_logs"
    }
    for table in expected_tables:
        assert table in table_names, f"Table {table} missing from schema"


def test_user_and_citizen_profile_creation(db):
    """Verify User and CitizenProfile relationship and creation."""
    user = User(
        username="citizen_john",
        password_hash="mock_hashed_pw",
        role=UserRole.CITIZEN
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    profile = CitizenProfile(
        user_id=user.id,
        encrypted_name="enc_JohnDoe",
        encrypted_phone="enc_9876543210",
        encrypted_email="enc_john@example.com"
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)

    assert user.id is not None
    assert user.citizen_profile is not None
    assert user.citizen_profile.encrypted_name == "enc_JohnDoe"
    assert user.role == UserRole.CITIZEN


def test_authority_and_complaint_lifecycle(db):
    """Verify Authority, Complaint, StatusHistory, and AuditLog relational lifecycle."""
    # 1. Create Authority
    station = Authority(
        name="Central Police Station",
        authority_type=AuthorityType.POLICE,
        latitude=12.9716,
        longitude=77.5946,
        location="MG Road, City Center",
        contact="+91-80-22942222",
        service_area="Central Zone"
    )
    db.add(station)
    db.commit()
    db.refresh(station)
    assert station.id is not None

    # 2. Create Complaint
    user = db.query(User).filter_by(username="citizen_john").first()
    complaint = Complaint(
        complaint_id="POL-2026-00001",
        citizen_id=user.id,
        complaint_type="Law and Order",
        category="Theft",
        description="Bicycle stolen outside metro station",
        latitude=12.9720,
        longitude=77.5950,
        location_name="Metro Gate 2",
        authority_type="Police",
        authority_id=station.id,
        status="Case Generated",
        confidence_score=0.95,
        identity_disclosed=False
    )
    db.add(complaint)
    db.commit()
    db.refresh(complaint)
    assert complaint.id is not None
    assert complaint.complaint_id == "POL-2026-00001"
    assert complaint.assigned_authority.name == "Central Police Station"

    # 3. Create StatusHistory transition
    history = StatusHistory(
        complaint_id=complaint.id,
        old_status="Submitted",
        new_status="Investigation in Progress",
        remarks="Investigating officer assigned",
        changed_by=user.id
    )
    db.add(history)
    db.commit()
    db.refresh(history)
    assert len(complaint.status_history) == 1
    assert complaint.status_history[0].new_status == "Investigation in Progress"

    # 4. Create Notification
    notification = Notification(
        user_id=user.id,
        complaint_id=complaint.id,
        message="Your case POL-2026-00001 investigation is now in progress.",
        is_read=False
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    assert notification.id is not None
    assert len(user.notifications) == 1

    # 5. Create AuditLog
    audit = AuditLog(
        complaint_id=complaint.id,
        action="Status changed",
        performed_by=user.id,
        user_role="Police Official",
        details="Updated status to Investigation in Progress"
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)
    assert audit.id is not None
    assert len(complaint.audit_logs) == 1
