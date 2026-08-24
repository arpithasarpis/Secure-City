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
from app.models.complaint import Complaint, StatusHistory
from app.auth.security import hash_password

# Test database
TEST_DB_URL = "sqlite:///./data/test_citizen.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    # 1. Create Authority
    station = Authority(
        name="Central Police Station",
        authority_type=AuthorityType.POLICE,
        latitude=12.9716,
        longitude=77.5946,
        location="MG Road, City Center",
        contact="+91-80-22942222"
    )
    db.add(station)
    db.flush()

    # 2. Create Citizen User
    citizen = User(
        username="citizen_meera",
        password_hash=hash_password("MeeraPass123!"),
        role=UserRole.CITIZEN
    )
    db.add(citizen)
    db.flush()

    # 3. Create 1 active complaint and 1 resolved complaint for Meera
    c1 = Complaint(
        complaint_id="POL-2026-00099",
        citizen_id=citizen.id,
        complaint_type="Law and Order",
        category="Theft",
        description="Bag stolen at coffee shop.",
        latitude=12.9720,
        longitude=77.5950,
        authority_type="Police",
        authority_id=station.id,
        status="Investigation in Progress"
    )
    c2 = Complaint(
        complaint_id="CIV-2026-00099",
        citizen_id=citizen.id,
        complaint_type="Civic",
        category="Garbage",
        description="Garbage bin cleared.",
        latitude=12.9725,
        longitude=77.5955,
        authority_type="Panchayat",
        status="Resolved"
    )
    db.add_all([c1, c2])
    db.flush()

    # Add StatusHistory entries
    h1 = StatusHistory(
        complaint_id=c1.id,
        old_status="Submitted",
        new_status="Investigation in Progress",
        remarks="Officer inspecting CCTV."
    )
    db.add(h1)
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
    if os.path.exists("./data/test_citizen.db"):
        try:
            os.remove("./data/test_citizen.db")
        except Exception:
            pass


def test_citizen_dashboard_statistics(client):
    """Verify citizen statistics returns total, active, and resolved counts."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "citizen_meera", "password": "MeeraPass123!"}
    )
    token = login_res.json()["access_token"]

    res = client.get(
        "/api/citizen/statistics",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total_complaints"] == 2
    assert data["active_complaints"] == 1
    assert data["resolved_complaints"] == 1


def test_citizen_complaint_history(client):
    """Verify citizen can list all their filed complaints."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "citizen_meera", "password": "MeeraPass123!"}
    )
    token = login_res.json()["access_token"]

    res = client.get(
        "/api/citizen/complaints",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 200
    complaints = res.json()
    assert len(complaints) == 2
    case_ids = [c["complaint_id"] for c in complaints]
    assert "POL-2026-00099" in case_ids
    assert "CIV-2026-00099" in case_ids


def test_citizen_public_tracking_endpoint(client):
    """Verify public lookup endpoint /api/citizen/track/{case_id}."""
    res = client.get("/api/citizen/track/POL-2026-00099")
    assert res.status_code == 200
    data = res.json()
    assert data["complaint_id"] == "POL-2026-00099"
    assert data["category"] == "Theft"
    assert data["status"] == "Investigation in Progress"
    assert len(data["status_history"]) >= 1
    assert data["assigned_authority"]["name"] == "Central Police Station"

    # Non-existent ID returns 404
    missing_res = client.get("/api/citizen/track/POL-2099-99999")
    assert missing_res.status_code == 404
    assert "No case found" in missing_res.json()["detail"]
