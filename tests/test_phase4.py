import os
import sys
import pytest
from datetime import datetime, timezone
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
from app.models.authority import Authority, AuthorityType
from app.utils.id_generator import generate_unique_complaint_id

# Test database
TEST_DB_URL = "sqlite:///./data/test_complaints.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    # Seed mock authorities
    db = TestingSessionLocal()
    station = Authority(
        name="Indiranagar Police Station",
        authority_type=AuthorityType.POLICE,
        latitude=12.9784,
        longitude=77.6408,
        location="100ft Road, Indiranagar",
        contact="+91-80-22942500",
        service_area="Indiranagar Zone"
    )
    panchayat = Authority(
        name="Domlur Grama Panchayat",
        authority_type=AuthorityType.PANCHAYAT,
        latitude=12.9609,
        longitude=77.6387,
        location="Old Airport Road, Domlur",
        contact="+91-80-25270000",
        service_area="Domlur Grama"
    )
    db.add_all([station, panchayat])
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
    if os.path.exists("./data/test_complaints.db"):
        try:
            os.remove("./data/test_complaints.db")
        except Exception:
            pass


def test_unique_case_id_generation(client):
    """Verify FR-02: Non-duplicating Case ID format POL-YYYY-XXXXX and CIV-YYYY-XXXXX."""
    db = TestingSessionLocal()
    year = datetime.now(timezone.utc).year

    id1 = generate_unique_complaint_id(db, "Law and Order")
    assert id1 == f"POL-{year}-00001"

    # Mock insert
    c1 = Complaint(
        complaint_id=id1,
        complaint_type="Law and Order",
        category="Theft",
        description="Test theft",
        latitude=12.97,
        longitude=77.59,
        authority_type="Police",
        status="Case Generated"
    )
    db.add(c1)
    db.commit()

    id2 = generate_unique_complaint_id(db, "Law and Order")
    assert id2 == f"POL-{year}-00002"

    civ1 = generate_unique_complaint_id(db, "Civic")
    assert civ1 == f"CIV-{year}-00001"
    db.close()


def test_complaint_submission_and_tracking(client):
    """Verify complaint submission and public status tracking."""
    # 1. Submit Law and Order Complaint
    submit_res = client.post(
        "/api/complaints",
        json={
            "description": "My motorcycle was stolen near the metro parking lot.",
            "latitude": 12.9780,
            "longitude": 77.6400,
            "location_name": "Indiranagar Metro",
            "identity_disclosed": False
        }
    )
    assert submit_res.status_code == 201
    data = submit_res.json()
    case_id = data["complaint_id"]
    assert case_id.startswith("POL-")
    assert data["complaint_type"] == "Law and Order"
    assert data["status"] == "Case Generated"
    assert data["identity_disclosed"] is False

    # 2. Track complaint by Case ID
    track_res = client.get(f"/api/complaints/{case_id}")
    assert track_res.status_code == 200
    track_data = track_res.json()
    assert track_data["complaint_id"] == case_id
    assert track_data["category"] == "Theft"
    assert len(track_data["status_history"]) >= 1
    assert track_data["status_history"][0]["new_status"] == "Case Generated"


def test_civic_complaint_submission(client):
    """Verify civic complaint receives CIV ID and Submitted initial status."""
    submit_res = client.post(
        "/api/complaints",
        json={
            "description": "Street light has not been functioning for 4 days on 5th Cross.",
            "latitude": 12.9600,
            "longitude": 77.6380,
            "location_name": "Domlur 5th Cross",
            "identity_disclosed": False
        }
    )
    assert submit_res.status_code == 201
    data = submit_res.json()
    civ_id = data["complaint_id"]
    assert civ_id.startswith("CIV-")
    assert data["complaint_type"] == "Civic"
    assert data["category"] == "Street Light"
    assert data["status"] == "Submitted"


def test_authenticated_citizen_complaint_history(client):
    """Verify citizen can view their submitted complaints."""
    # 1. Register and login citizen
    client.post(
        "/api/auth/register",
        json={
            "username": "citizen_rajesh",
            "password": "Password123!",
            "role": "Citizen",
            "name": "Rajesh Kumar"
        }
    )
    login_res = client.post(
        "/api/auth/login",
        json={"username": "citizen_rajesh", "password": "Password123!"}
    )
    token = login_res.json()["access_token"]

    # 2. Submit complaint with auth token
    submit_res = client.post(
        "/api/complaints",
        json={
            "description": "Severe garbage accumulation near the community park.",
            "latitude": 12.9610,
            "longitude": 77.6390,
            "location_name": "Domlur Park"
        },
        headers={"Authorization": f"Bearer {token}"}
    )
    assert submit_res.status_code == 201

    # 3. Retrieve citizen's complaints
    list_res = client.get(
        "/api/citizen/complaints",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert list_res.status_code == 200
    complaints = list_res.json()
    assert len(complaints) >= 1
    assert any("garbage" in c["description"].lower() for c in complaints)


def test_upload_image_and_video_evidence(client):
    """Verify image and video evidence upload endpoint."""
    import io

    # 1. Upload sample image
    image_content = b"\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00"
    img_res = client.post(
        "/api/complaints/upload",
        files={"file": ("incident_photo.jpg", io.BytesIO(image_content), "image/jpeg")}
    )
    assert img_res.status_code == 200
    img_data = img_res.json()
    assert img_data["media_type"] == "image"
    assert img_data["url"].startswith("/uploads/")

    # 2. Upload sample video
    video_content = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00isommp42"
    vid_res = client.post(
        "/api/complaints/upload",
        files={"file": ("cctv_footage.mp4", io.BytesIO(video_content), "video/mp4")}
    )
    assert vid_res.status_code == 200
    vid_data = vid_res.json()
    assert vid_data["media_type"] == "video"
    assert vid_data["url"].startswith("/uploads/")


def test_complaint_submission_with_media_evidence(client):
    """Verify complaint submitted with attached media saves and retrieves media_url and media_type."""
    import io
    # 1. Upload photo
    img_res = client.post(
        "/api/complaints/upload",
        files={"file": ("pothole_evidence.png", io.BytesIO(b"fakepngdata"), "image/png")}
    )
    assert img_res.status_code == 200
    media_url = img_res.json()["url"]
    media_type = img_res.json()["media_type"]

    # 2. Submit complaint referencing the media
    submit_res = client.post(
        "/api/complaints",
        json={
            "description": "Dangerous pothole on main road causing accidents.",
            "latitude": 12.9780,
            "longitude": 77.6400,
            "location_name": "Indiranagar 100ft Road",
            "media_url": media_url,
            "media_type": media_type
        }
    )
    assert submit_res.status_code == 201
    created_data = submit_res.json()
    case_id = created_data["complaint_id"]
    assert created_data["media_url"] == media_url
    assert created_data["media_type"] == "image"

    # 3. Track complaint and verify media is in details
    track_res = client.get(f"/api/complaints/{case_id}")
    assert track_res.status_code == 200
    track_data = track_res.json()
    assert track_data["media_url"] == media_url
    assert track_data["media_type"] == "image"

