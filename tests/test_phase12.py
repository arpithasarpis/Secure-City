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
from app.models.user import User, UserRole
from app.models.complaint import Complaint
from app.models.audit import AuditLog
from app.auth.security import hash_password
from app.services.audit_service import AuditService

# Test database
TEST_DB_URL = "sqlite:///./data/test_audit.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    # 1. Create Admin User & Citizen User
    admin = User(
        username="city_admin",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.ADMIN
    )
    citizen = User(
        username="citizen_tester",
        password_hash=hash_password("CitizenPass123!"),
        role=UserRole.CITIZEN
    )
    db.add_all([admin, citizen])
    db.flush()

    # 2. Create Complaint
    c = Complaint(
        complaint_id="POL-2026-00888",
        citizen_id=citizen.id,
        complaint_type="Law and Order",
        category="Robbery",
        description="Armed robbery report.",
        latitude=12.97,
        longitude=77.59,
        authority_type="Police",
        status="Closed"
    )
    db.add(c)
    db.flush()

    # 3. Create Sample Audit Trail Events covering key actions
    actions = [
        ("Complaint created", citizen.id, "Citizen", "Complaint POL-2026-00888 created"),
        ("Complaint categorized", None, "System", "Classified as Robbery (Law and Order)"),
        ("Complaint routed", None, "System", "Routed to Central Police Station"),
        ("Status changed", admin.id, "Police Official", "Status updated to Investigation in Progress"),
        ("Remark added", admin.id, "Police Official", "Suspect identified via CCTV"),
        ("Complaint resolved", admin.id, "Police Official", "Stolen items recovered"),
        ("Complaint closed", admin.id, "Police Official", "Case officially closed in system")
    ]
    for act, perf_by, role, details in actions:
        AuditService.log(
            db=db,
            action=act,
            user_role=role,
            complaint_id=c.id,
            performed_by=perf_by,
            details=details
        )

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
    if os.path.exists("./data/test_audit.db"):
        try:
            os.remove("./data/test_audit.db")
        except Exception:
            pass


def test_audit_admin_role_restriction(client):
    """Verify non-admin users cannot access audit trail."""
    # 1. Unauthenticated request
    res = client.get("/api/audit")
    assert res.status_code == 401

    # 2. Citizen attempt
    cit_res = client.post(
        "/api/auth/login",
        json={"username": "citizen_tester", "password": "CitizenPass123!"}
    )
    cit_token = cit_res.json()["access_token"]
    forbidden_res = client.get("/api/audit", headers={"Authorization": f"Bearer {cit_token}"})
    assert forbidden_res.status_code == 403


def test_admin_get_audit_logs_and_filtering(client):
    """Verify Admin can retrieve and filter audit logs by action, complaint ID, and role."""
    admin_res = client.post(
        "/api/auth/login",
        json={"username": "city_admin", "password": "AdminPass123!"}
    )
    token = admin_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Get all logs
    res = client.get("/api/audit", headers=headers)
    assert res.status_code == 200
    logs = res.json()
    assert len(logs) >= 7

    # 2. Filter by complaint ID
    comp_res = client.get("/api/audit?complaint_id=POL-2026-00888", headers=headers)
    assert comp_res.status_code == 200
    assert len(comp_res.json()) >= 7

    # 3. Filter by action
    act_res = client.get("/api/audit?action=closed", headers=headers)
    assert act_res.status_code == 200
    assert len(act_res.json()) >= 1
    assert act_res.json()[0]["action"] == "Complaint closed"


def test_audit_statistics(client):
    """Verify Admin can view aggregate audit stats."""
    admin_res = client.post(
        "/api/auth/login",
        json={"username": "city_admin", "password": "AdminPass123!"}
    )
    token = admin_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/audit/stats", headers=headers)
    assert res.status_code == 200
    stats = res.json()
    assert stats["total_events"] >= 7
    assert "action_breakdown" in stats
    assert "Complaint created" in stats["action_breakdown"]
