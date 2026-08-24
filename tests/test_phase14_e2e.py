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

# Test database
TEST_DB_URL = "sqlite:///./data/test_e2e.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    # 1. Setup Authorities
    police_hq = Authority(
        name="Koramangala Police Station",
        authority_type=AuthorityType.POLICE,
        latitude=12.9352,
        longitude=77.6245,
        location="80 Feet Road, Koramangala 4th Block",
        contact="+91-80-22942560"
    )
    panchayat_hq = Authority(
        name="Indiranagar Ward Office",
        authority_type=AuthorityType.PANCHAYAT,
        latitude=12.9784,
        longitude=77.6408,
        location="100 Feet Road, Indiranagar",
        contact="+91-80-22975555"
    )
    db.add_all([police_hq, panchayat_hq])
    db.flush()

    # 2. Setup Official & Admin Users
    police_user = User(
        username="inspector_sharma",
        password_hash=hash_password("PolicePass123!"),
        role=UserRole.POLICE
    )
    panchayat_user = User(
        username="engineer_kumar",
        password_hash=hash_password("PanchayatPass123!"),
        role=UserRole.PANCHAYAT
    )
    admin_user = User(
        username="super_admin",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.ADMIN
    )
    db.add_all([police_user, panchayat_user, admin_user])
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
    if os.path.exists("./data/test_e2e.db"):
        try:
            os.remove("./data/test_e2e.db")
        except Exception:
            pass


def test_full_civic_complaint_e2e_lifecycle(client):
    """
    End-to-End Civic Complaint Lifecycle:
    Citizen Register -> Submit Issue -> AI Categorization & Routing ->
    Panchayat Workflow (Submitted->Ack->Progress->Resolved) -> Notifications -> Tracking -> Audit Trail.
    """
    # 1. Citizen Registration & Login
    reg_res = client.post(
        "/api/auth/register",
        json={
            "username": "citizen_priya",
            "password": "PriyaPassword123!",
            "role": "Citizen",
            "full_name": "Priya Sundaram",
            "phone_number": "+91-9888877777",
            "email": "priya@example.com"
        }
    )
    assert reg_res.status_code == 201
    
    login_res = client.post(
        "/api/auth/login",
        json={"username": "citizen_priya", "password": "PriyaPassword123!"}
    )
    assert login_res.status_code == 200
    cit_token = login_res.json()["access_token"]
    cit_headers = {"Authorization": f"Bearer {cit_token}"}

    # 2. Submit Civic Complaint (Street Light issue near Indiranagar)
    submit_res = client.post(
        "/api/complaints",
        json={
            "description": "Street light pole flickering and area is pitch dark at night on 100ft road.",
            "location": "Near Indiranagar 100ft road junction",
            "latitude": 12.9780,
            "longitude": 77.6405,
            "identity_disclosed": False
        },
        headers=cit_headers
    )
    assert submit_res.status_code == 201
    case_data = submit_res.json()
    case_id = case_data["complaint_id"]
    assert case_id.startswith("CIV-")
    assert case_data["category"] == "Street Light"
    assert case_data["authority_type"] == "Panchayat"
    assert case_data["assigned_authority"]["name"] == "Indiranagar Ward Office"
    assert case_data["status"] == "Submitted"

    # 3. Panchayat Official logs in & inspects case
    pan_login = client.post(
        "/api/auth/login",
        json={"username": "engineer_kumar", "password": "PanchayatPass123!"}
    )
    pan_token = pan_login.json()["access_token"]
    pan_headers = {"Authorization": f"Bearer {pan_token}"}

    comp_detail = client.get(f"/api/panchayat/complaints/{case_id}", headers=pan_headers)
    assert comp_detail.status_code == 200
    assert comp_detail.json()["citizen_name"] == "[Protected Anonymous - Not Disclosed]"

    # 4. Panchayat updates status through lifecycle: Acknowledged -> In Progress -> Resolved
    ack_res = client.put(
        f"/api/panchayat/complaints/{case_id}/status",
        json={"status": "Acknowledged", "remarks": "Assigned to ward electrical team."},
        headers=pan_headers
    )
    assert ack_res.status_code == 200
    assert ack_res.json()["status"] == "Acknowledged"

    prog_res = client.put(
        f"/api/panchayat/complaints/{case_id}/status",
        json={"status": "In Progress", "remarks": "Team replacing LED luminaire fixture."},
        headers=pan_headers
    )
    assert prog_res.status_code == 200
    assert prog_res.json()["status"] == "In Progress"

    res_res = client.put(
        f"/api/panchayat/complaints/{case_id}/status",
        json={"status": "Resolved", "remarks": "New LED light installed and fully working."},
        headers=pan_headers
    )
    assert res_res.status_code == 200
    assert res_res.json()["status"] == "Resolved"

    # 5. Citizen checks in-app notifications
    notifs_res = client.get("/api/notifications", headers=cit_headers)
    assert notifs_res.status_code == 200
    notifs = notifs_res.json()
    assert len(notifs) >= 3
    assert any("Acknowledged" in n["message"] for n in notifs)
    assert any("In Progress" in n["message"] for n in notifs)

    # 6. Citizen Public Tracking Inspection
    track_res = client.get(f"/api/citizen/track/{case_id}")
    assert track_res.status_code == 200
    track_data = track_res.json()
    assert track_data["status"] == "Resolved"
    assert len(track_data["status_history"]) >= 3

    # 7. Admin Audit Trail Verification
    admin_login = client.post(
        "/api/auth/login",
        json={"username": "super_admin", "password": "AdminPass123!"}
    )
    admin_token = admin_login.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    audit_res = client.get(f"/api/audit?complaint_id={case_id}", headers=admin_headers)
    assert audit_res.status_code == 200
    assert len(audit_res.json()) >= 3


def test_full_law_and_order_complaint_e2e_lifecycle(client):
    """
    End-to-End Law and Order Lifecycle:
    Citizen Submit -> AI Categorization as 'Robbery' -> Geolocation to Police Station ->
    Police Dashboard -> Identity Protected -> Status Workflow (Case Generated->Ack->Investigation->Resolved->Closed).
    """
    # 1. Citizen Login
    cit_login = client.post(
        "/api/auth/login",
        json={"username": "citizen_priya", "password": "PriyaPassword123!"}
    )
    cit_headers = {"Authorization": f"Bearer {cit_login.json()['access_token']}"}

    # 2. Submit Law and Order Complaint (Robbery near Koramangala)
    submit_res = client.post(
        "/api/complaints",
        json={
            "description": "Armed robbery at gunpoint at electronics store near 80ft road.",
            "location": "Near 80 Feet Road Koramangala",
            "latitude": 12.9350,
            "longitude": 77.6240,
            "identity_disclosed": False
        },
        headers=cit_headers
    )
    assert submit_res.status_code == 201
    case_data = submit_res.json()
    case_id = case_data["complaint_id"]
    assert case_id.startswith("POL-")
    assert case_data["category"] == "Robbery"
    assert case_data["authority_type"] == "Police"
    assert case_data["assigned_authority"]["name"] == "Koramangala Police Station"

    # 3. Police logs in
    pol_login = client.post(
        "/api/auth/login",
        json={"username": "inspector_sharma", "password": "PolicePass123!"}
    )
    pol_headers = {"Authorization": f"Bearer {pol_login.json()['access_token']}"}

    # 4. Inspect Case & verify identity protection
    case_res = client.get(f"/api/police/cases/{case_id}", headers=pol_headers)
    assert case_res.status_code == 200
    assert case_res.json()["citizen_name"] == "[Protected Anonymous - Not Disclosed]"

    # 5. Police advances investigation workflow
    for next_status in ["Acknowledged", "Investigation in Progress", "Resolved", "Closed"]:
        stat_res = client.put(
            f"/api/police/cases/{case_id}/status",
            json={"status": next_status, "remarks": f"Officer updated status to {next_status}."},
            headers=pol_headers
        )
        assert stat_res.status_code == 200
        assert stat_res.json()["status"] == next_status

    # 6. Verify Citizen Tracking and Notification
    track_res = client.get(f"/api/citizen/track/{case_id}")
    assert track_res.status_code == 200
    assert track_res.json()["status"] == "Closed"
    assert len(track_res.json()["status_history"]) >= 4
