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
TEST_DB_URL = "sqlite:///./data/test_police.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    # 1. Create Police Station
    station = Authority(
        name="Indiranagar Police Station",
        authority_type=AuthorityType.POLICE,
        latitude=12.9784,
        longitude=77.6408,
        location="100ft Road, Indiranagar",
        contact="+91-80-22942500"
    )
    db.add(station)
    db.flush()

    # 2. Create Police User
    police_user = User(
        username="officer_vikram",
        password_hash=hash_password("PolicePass123!"),
        role=UserRole.POLICE
    )
    # 3. Create Citizen User (Anonymous report)
    citizen_anon = User(
        username="citizen_anon_user",
        password_hash=hash_password("CitizenPass123!"),
        role=UserRole.CITIZEN
    )
    db.add_all([police_user, citizen_anon])
    db.flush()

    # Citizen Profile
    profile_anon = CitizenProfile(
        user_id=citizen_anon.id,
        encrypted_name=encrypt_pii("Anonymous Reporter"),
        encrypted_phone=encrypt_pii("+91-9999988888"),
        encrypted_email=encrypt_pii("anon@secret.com")
    )
    db.add(profile_anon)
    db.flush()

    # 4. Create Complaints: 1 anonymous identity (default), 1 disclosed identity
    c1 = Complaint(
        complaint_id="POL-2026-00001",
        citizen_id=citizen_anon.id,
        complaint_type="Law and Order",
        category="Theft",
        description="Gold chain snatched near market.",
        latitude=12.9780,
        longitude=77.6400,
        authority_type="Police",
        authority_id=station.id,
        status="Case Generated",
        identity_disclosed=False
    )
    c2 = Complaint(
        complaint_id="POL-2026-00002",
        citizen_id=citizen_anon.id,
        complaint_type="Law and Order",
        category="Robbery",
        description="Attempted robbery at jewel shop.",
        latitude=12.9785,
        longitude=77.6410,
        authority_type="Police",
        authority_id=station.id,
        status="Case Generated",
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
    if os.path.exists("./data/test_police.db"):
        try:
            os.remove("./data/test_police.db")
        except Exception:
            pass


def test_police_role_access_control(client):
    """Verify unauthorized citizens cannot access police case endpoints."""
    # Attempt without auth
    res = client.get("/api/police/cases")
    assert res.status_code == 401

    # Login as citizen and attempt
    cit_res = client.post(
        "/api/auth/login",
        json={"username": "citizen_anon_user", "password": "CitizenPass123!"}
    )
    cit_token = cit_res.json()["access_token"]
    forbidden_res = client.get(
        "/api/police/cases",
        headers={"Authorization": f"Bearer {cit_token}"}
    )
    assert forbidden_res.status_code == 403


def test_police_dashboard_and_identity_protection(client):
    """Verify police cases list and that identity is protected by default."""
    # Login as Police
    login_res = client.post(
        "/api/auth/login",
        json={"username": "officer_vikram", "password": "PolicePass123!"}
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Fetch Cases
    cases_res = client.get("/api/police/cases", headers=headers)
    assert cases_res.status_code == 200
    cases = cases_res.json()
    assert len(cases) >= 2

    # 2. Case 1 (identity_disclosed == False): Identity is protected
    c1_res = client.get("/api/police/cases/POL-2026-00001", headers=headers)
    assert c1_res.status_code == 200
    c1_data = c1_res.json()
    assert c1_data["citizen_name"] == "[Protected Anonymous - Not Disclosed]"
    assert c1_data["citizen_contact"] == "[Protected Anonymous]"

    # 3. Case 2 (identity_disclosed == True): Identity is disclosed with consent
    c2_res = client.get("/api/police/cases/POL-2026-00002", headers=headers)
    assert c2_res.status_code == 200
    c2_data = c2_res.json()
    assert c2_data["citizen_name"] == "Anonymous Reporter"
    assert c2_data["citizen_contact"] == "+91-9999988888"


def test_police_status_workflow_and_notifications(client):
    """Verify status update workflow: Acknowledged -> Investigation in Progress -> Resolved -> Closed."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "officer_vikram", "password": "PolicePass123!"}
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update to Acknowledged
    res1 = client.put(
        "/api/police/cases/POL-2026-00001/status",
        json={"status": "Acknowledged", "remarks": "Case acknowledged by Officer Vikram."},
        headers=headers
    )
    assert res1.status_code == 200
    assert res1.json()["status"] == "Acknowledged"

    # Update to Investigation in Progress
    res2 = client.put(
        "/api/police/cases/POL-2026-00001/status",
        json={"status": "Investigation in Progress", "remarks": "Forensic team visiting crime scene."},
        headers=headers
    )
    assert res2.status_code == 200
    assert res2.json()["status"] == "Investigation in Progress"

    # Update to Resolved
    res3 = client.put(
        "/api/police/cases/POL-2026-00001/status",
        json={"status": "Resolved", "remarks": "Culprit apprehended and stolen property recovered."},
        headers=headers
    )
    assert res3.status_code == 200
    assert res3.json()["status"] == "Resolved"

    # Verify notifications and audit logs in database
    db = TestingSessionLocal()
    c1 = db.query(Complaint).filter_by(complaint_id="POL-2026-00001").first()
    notifs = db.query(Notification).filter_by(complaint_id=c1.id).all()
    assert len(notifs) >= 3
    assert any("Investigation in Progress" in n.message for n in notifs)

    audits = db.query(AuditLog).filter_by(complaint_id=c1.id).all()
    assert len(audits) >= 3
    db.close()


def test_police_add_remarks_and_statistics(client):
    """Verify adding investigation remarks and retrieving dashboard stats."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "officer_vikram", "password": "PolicePass123!"}
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Add remark
    rem_res = client.post(
        "/api/police/cases/POL-2026-00002/remarks",
        json={"remarks": "CCTV footage collected from adjacent shop."},
        headers=headers
    )
    assert rem_res.status_code == 200

    # Get stats
    stats_res = client.get("/api/police/statistics", headers=headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_cases"] >= 2
    assert "new_cases" in stats
    assert "under_investigation" in stats
    assert "resolved_cases" in stats
