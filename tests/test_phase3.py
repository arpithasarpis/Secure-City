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
from app.utils.crypto import decrypt_pii

# Test database
TEST_DB_URL = "sqlite:///./data/test_auth.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)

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
    if os.path.exists("./data/test_auth.db"):
        try:
            os.remove("./data/test_auth.db")
        except Exception:
            pass


def test_citizen_registration_and_pii_encryption(client):
    """Verify citizen registration and confirm PII is encrypted in database."""
    response = client.post(
        "/api/auth/register",
        json={
            "username": "citizen_priya",
            "password": "SecurePassword123!",
            "role": "Citizen",
            "name": "Priya Sharma",
            "phone": "+91-9876543210",
            "email": "priya.sharma@example.com"
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["user"]["username"] == "citizen_priya"
    assert data["user"]["role"] == "Citizen"

    # Verify directly from database that raw PII was encrypted
    db = TestingSessionLocal()
    user = db.query(User).filter_by(username="citizen_priya").first()
    assert user is not None
    assert user.citizen_profile is not None
    # Ensure plaintext is NOT stored in the database
    assert user.citizen_profile.encrypted_name != "Priya Sharma"
    assert user.citizen_profile.encrypted_phone != "+91-9876543210"
    # Decryption works properly
    assert decrypt_pii(user.citizen_profile.encrypted_name) == "Priya Sharma"
    assert decrypt_pii(user.citizen_profile.encrypted_phone) == "+91-9876543210"
    db.close()


def test_duplicate_username_rejection(client):
    """Verify duplicate usernames cannot register."""
    response = client.post(
        "/api/auth/register",
        json={
            "username": "citizen_priya",
            "password": "AnotherPassword456!",
            "role": "Citizen"
        }
    )
    assert response.status_code == 400
    assert "already registered" in response.json()["detail"]


def test_user_login(client):
    """Verify user login and JWT token receipt."""
    response = client.post(
        "/api/auth/login",
        json={
            "username": "citizen_priya",
            "password": "SecurePassword123!"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["username"] == "citizen_priya"


def test_invalid_login_credentials(client):
    """Verify failed login on wrong password."""
    response = client.post(
        "/api/auth/login",
        json={
            "username": "citizen_priya",
            "password": "WrongPassword!"
        }
    )
    assert response.status_code == 401
    assert "Invalid username or password" in response.json()["detail"]


def test_get_current_user_profile(client):
    """Verify authenticated user can retrieve their profile via /api/auth/me."""
    login_res = client.post(
        "/api/auth/login",
        json={
            "username": "citizen_priya",
            "password": "SecurePassword123!"
        }
    )
    token = login_res.json()["access_token"]

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    profile_data = response.json()
    assert profile_data["username"] == "citizen_priya"
    assert profile_data["role"] == "Citizen"
    assert profile_data["profile"]["name"] == "Priya Sharma"
    assert profile_data["profile"]["phone"] == "+91-9876543210"
    assert profile_data["profile"]["email"] == "priya.sharma@example.com"


def test_police_and_panchayat_registration(client):
    """Verify officials can be registered with appropriate roles."""
    police_res = client.post(
        "/api/auth/register",
        json={
            "username": "inspector_kumar",
            "password": "PolicePassword789!",
            "role": "Police Official"
        }
    )
    assert police_res.status_code == 201
    assert police_res.json()["user"]["role"] == "Police Official"

    panchayat_res = client.post(
        "/api/auth/register",
        json={
            "username": "panchayat_officer_gowda",
            "password": "PanchayatPass321!",
            "role": "Panchayat Official"
        }
    )
    assert panchayat_res.status_code == 201
    assert panchayat_res.json()["user"]["role"] == "Panchayat Official"
