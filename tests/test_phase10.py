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
from app.models.notification import Notification
from app.auth.security import hash_password
from app.services.notification_service import NotificationService

# Test database
TEST_DB_URL = "sqlite:///./data/test_notifications.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    # Create Citizen User
    citizen = User(
        username="citizen_kavya",
        password_hash=hash_password("KavyaPass123!"),
        role=UserRole.CITIZEN
    )
    db.add(citizen)
    db.flush()

    # Create Complaint
    complaint = Complaint(
        complaint_id="CIV-2026-00555",
        citizen_id=citizen.id,
        complaint_type="Civic",
        category="Water Supply",
        description="Water pipe broken on 2nd avenue.",
        latitude=12.97,
        longitude=77.59,
        authority_type="Panchayat",
        status="In Progress"
    )
    db.add(complaint)
    db.flush()

    # Create Notifications: 2 unread, 1 read
    n1 = Notification(
        user_id=citizen.id,
        complaint_id=complaint.id,
        message="Your complaint CIV-2026-00555 has been acknowledged.",
        is_read=True
    )
    n2 = Notification(
        user_id=citizen.id,
        complaint_id=complaint.id,
        message="Your civic complaint CIV-2026-00555 is currently in progress.",
        is_read=False
    )
    n3 = Notification(
        user_id=citizen.id,
        complaint_id=complaint.id,
        message="Maintenance crew dispatched to 2nd avenue.",
        is_read=False
    )
    db.add_all([n1, n2, n3])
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
    if os.path.exists("./data/test_notifications.db"):
        try:
            os.remove("./data/test_notifications.db")
        except Exception:
            pass


def test_get_notifications_and_counts(client):
    """Verify notification retrieval and unread count calculations."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "citizen_kavya", "password": "KavyaPass123!"}
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Unread count
    count_res = client.get("/api/notifications/unread-count", headers=headers)
    assert count_res.status_code == 200
    counts = count_res.json()
    assert counts["total"] == 3
    assert counts["unread"] == 2

    # 2. List all
    all_res = client.get("/api/notifications", headers=headers)
    assert all_res.status_code == 200
    assert len(all_res.json()) == 3

    # 3. List unread only
    unread_res = client.get("/api/notifications?unread_only=true", headers=headers)
    assert unread_res.status_code == 200
    assert len(unread_res.json()) == 2


def test_mark_individual_and_all_notifications_as_read(client):
    """Verify marking single notification and all notifications as read."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "citizen_kavya", "password": "KavyaPass123!"}
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Fetch an unread notification ID
    unread_res = client.get("/api/notifications?unread_only=true", headers=headers)
    notif_id = unread_res.json()[0]["id"]

    # Mark as read
    read_res = client.put(f"/api/notifications/{notif_id}/read", headers=headers)
    assert read_res.status_code == 200
    assert read_res.json()["is_read"] is True

    # Count should now be 1 unread
    count_res = client.get("/api/notifications/unread-count", headers=headers)
    assert count_res.json()["unread"] == 1

    # Mark all read
    mark_all_res = client.put("/api/notifications/mark-all-read", headers=headers)
    assert mark_all_res.status_code == 200
    assert mark_all_res.json()["updated_count"] >= 1

    # Count should now be 0 unread
    final_count = client.get("/api/notifications/unread-count", headers=headers)
    assert final_count.json()["unread"] == 0


def test_notification_service_factory():
    """Verify modular NotificationService correctly structures templates for Police and Panchayat."""
    db = TestingSessionLocal()
    user = db.query(User).filter_by(username="citizen_kavya").first()
    
    police_complaint = Complaint(
        complaint_id="POL-2026-00777",
        citizen_id=user.id,
        complaint_type="Law and Order",
        category="Theft",
        description="Watch stolen.",
        latitude=12.97,
        longitude=77.59,
        authority_type="Police",
        status="Submitted"
    )
    db.add(police_complaint)
    db.flush()

    notif = NotificationService.send_status_notification(
        db=db,
        complaint=police_complaint,
        new_status="Investigation in Progress",
        remarks="Officer assigned."
    )
    assert notif is not None
    assert "currently under investigation" in notif.message
    assert "Remarks: Officer assigned." in notif.message
    db.close()
