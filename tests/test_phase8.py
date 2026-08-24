import os
import sys
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend directory is on sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.database import Base, get_db
from app.main import app
from app.models.user import User, CitizenProfile, UserRole
from app.models.authority import Authority, AuthorityType
from app.models.complaint import Complaint
from app.models.notification import Notification
from app.models.audit import AuditLog
from app.auth.security import hash_password
from app.utils.crypto import encrypt_pii

# Test database
TEST_DB_URL = "sqlite:///./data/test_panchayat.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    # 1. Create Grama Panchayat
    panchayat = Authority(
        name="Domlur Grama Panchayat",
        authority_type=AuthorityType.PANCHAYAT,
        latitude=12.9609,
        longitude=77.6387,
        location="Old Airport Road, Domlur",
        contact="+91-80-25270000"
    )
    db.add(panchayat)
    db.flush()

    # 2. Create Panchayat User
    panchayat_user = User(
        username="officer_gowda",
        password_hash=hash_password("PanchayatPass123!"),
        role=UserRole.PANCHAYAT
    )
    # 3. Create Citizen Users
    citizen_user = User(
        username="citizen_ramesh",
        password_hash=hash_password("CitizenPass123!"),
        role=UserRole.CITIZEN
    )
    db.add_all([panchayat_user, citizen_user])
    db.flush()

    # Citizen Profile
    profile = CitizenProfile(
        user_id=citizen_user.id,
        encrypted_name=encrypt_pii("Ramesh Patel"),
        encrypted_phone=encrypt_pii("+91-9876500000"),
        encrypted_email=encrypt_pii("ramesh@example.com")
    )
    db.add(profile)
    db.flush()

    # 4. Create Civic Complaints: 1 anonymous identity (default), 1 disclosed identity
    c1 = Complaint(
        complaint_id="CIV-2026-00001",
        citizen_id=citizen_user.id,
        complaint_type="Civic",
        category="Street Light",
        description="Street light pole broken outside 3rd cross.",
        latitude=12.9600,
        longitude=77.6380,
        authority_type="Panchayat",
        authority_id=panchayat.id,
        status="Submitted",
        identity_disclosed=False
    )
    c2 = Complaint(
        complaint_id="CIV-2026-00002",
        citizen_id=citizen_user.id,
        complaint_type="Civic",
        category="Water Supply",
        description="Main drinking water supply contaminated.",
        latitude=12.9610,
        longitude=77.6390,
        authority_type="Panchayat",
        authority_id=panchayat.id,
        status="Submitted",
        identity_disclosed=True
    )
    db.add_all([c1, c2])
    db.commit()
    db.close()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./data/test_panchayat.db"):
        try:
            os.remove("./data/test_panchayat.db")
        except Exception:
            pass


def test_panchayat_role_access_control(client):
    """Verify unauthorized citizens cannot access panchayat complaint endpoints."""
    # Attempt without auth
    res = client.get("/api/panchayat/complaints")
    assert res.status_code == 401

    # Login as citizen and attempt
    cit_res = client.post(
        "/api/auth/login",
        json={"username": "citizen_ramesh", "password": "CitizenPass123!"}
    )
    cit_token = cit_res.json()["access_token"]
    forbidden_res = client.get(
        "/api/panchayat/complaints",
        headers={"Authorization": f"Bearer {cit_token}"}
    )
    assert forbidden_res.status_code == 403


def test_panchayat_dashboard_and_identity_protection(client):
    """Verify panchayat complaints list and identity protection by default."""
    # Login as Panchayat Official
    login_res = client.post(
        "/api/auth/login",
        json={"username": "officer_gowda", "password": "PanchayatPass123!"}
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Fetch Complaints
    complaints_res = client.get("/api/panchayat/complaints", headers=headers)
    assert complaints_res.status_code == 200
    complaints = complaints_res.json()
    assert len(complaints) >= 2

    # 2. Complaint 1 (identity_disclosed == False): Identity protected
    c1_res = client.get("/api/panchayat/complaints/CIV-2026-00001", headers=headers)
    assert c1_res.status_code == 200
    c1_data = c1_res.json()
    assert c1_data["citizen_name"] == "[Protected Anonymous - Not Disclosed]"
    assert c1_data["citizen_contact"] == "[Protected Anonymous]"

    # 3. Complaint 2 (identity_disclosed == True): Identity disclosed with consent
    c2_res = client.get("/api/panchayat/complaints/CIV-2026-00002", headers=headers)
    assert c2_res.status_code == 200
    c2_data = c2_res.json()
    assert c2_data["citizen_name"] == "Ramesh Patel"
    assert c2_data["citizen_contact"] == "+91-9876500000"


def test_panchayat_status_workflow_and_notifications(client):
    """Verify status update workflow: Submitted -> Acknowledged -> In Progress -> Resolved."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "officer_gowda", "password": "PanchayatPass123!"}
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update to Acknowledged
    res1 = client.put(
        "/api/panchayat/complaints/CIV-2026-00001/status",
        json={"status": "Acknowledged", "remarks": "Complaint acknowledged by Panchayat."},
        headers=headers
    )
    assert res1.status_code == 200
    assert res1.json()["status"] == "Acknowledged"

    # Update to In Progress
    res2 = client.put(
        "/api/panchayat/complaints/CIV-2026-00001/status",
        json={"status": "In Progress", "remarks": "Electrician team dispatched to 3rd cross."},
        headers=headers
    )
    assert res2.status_code == 200
    assert res2.json()["status"] == "In Progress"

    # Update to Resolved
    res3 = client.put(
        "/api/panchayat/complaints/CIV-2026-00001/status",
        json={"status": "Resolved", "remarks": "Street light bulb replaced and operational."},
        headers=headers
    )
    assert res3.status_code == 200
    assert res3.json()["status"] == "Resolved"

    # Verify notifications and audit logs in database
    db = TestingSessionLocal()
    c1 = db.query(Complaint).filter_by(complaint_id="CIV-2026-00001").first()
    notifs = db.query(Notification).filter_by(complaint_id=c1.id).all()
    assert len(notifs) >= 3
    assert any("In Progress" in n.message for n in notifs)

    audits = db.query(AuditLog).filter_by(complaint_id=c1.id).all()
    assert len(audits) >= 3
    db.close()


def test_panchayat_add_remarks_and_statistics(client):
    """Verify adding resolution remarks and retrieving dashboard stats."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "officer_gowda", "password": "PanchayatPass123!"}
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Add remark
    rem_res = client.post(
        "/api/panchayat/complaints/CIV-2026-00002/remarks",
        json={"remarks": "Water quality test samples sent to laboratory."},
        headers=headers
    )
    assert rem_res.status_code == 200

    # Get stats
    stats_res = client.get("/api/panchayat/statistics", headers=headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_complaints"] >= 2
    assert "submitted" in stats
    assert "acknowledged" in stats
    assert "in_progress" in stats
    assert "resolved" in stats
