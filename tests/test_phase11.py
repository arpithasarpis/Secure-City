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
from app.auth.security import hash_password
from app.utils.crypto import encrypt_pii, decrypt_pii

# Test database
TEST_DB_URL = "sqlite:///./data/test_security.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    # 1. Authorities
    p_auth = Authority(
        name="Security Test Police Station",
        authority_type=AuthorityType.POLICE,
        latitude=12.97,
        longitude=77.59,
        location="Central HQ",
        contact="+91-80-11111111"
    )
    pan_auth = Authority(
        name="Security Test Panchayat",
        authority_type=AuthorityType.PANCHAYAT,
        latitude=12.96,
        longitude=77.60,
        location="Panchayat HQ",
        contact="+91-80-22222222"
    )
    db.add_all([p_auth, pan_auth])
    db.flush()

    # 2. Users: Citizen (Private), Police, Panchayat
    citizen = User(
        username="private_citizen",
        password_hash=hash_password("SuperSecretPass123!"),
        role=UserRole.CITIZEN
    )
    police = User(
        username="police_investigator",
        password_hash=hash_password("PolicePass123!"),
        role=UserRole.POLICE
    )
    panchayat = User(
        username="panchayat_admin",
        password_hash=hash_password("PanchayatPass123!"),
        role=UserRole.PANCHAYAT
    )
    db.add_all([citizen, police, panchayat])
    db.flush()

    # 3. Citizen Profile with Sensitive PII
    profile = CitizenProfile(
        user_id=citizen.id,
        encrypted_name=encrypt_pii("Secret Citizen Name"),
        encrypted_phone=encrypt_pii("+91-9988776655"),
        encrypted_email=encrypt_pii("secret.citizen@privacy.org")
    )
    db.add(profile)
    db.flush()

    # 4. Undisclosed Complaint (identity_disclosed = False)
    c_private_police = Complaint(
        complaint_id="POL-2026-00007",
        citizen_id=citizen.id,
        complaint_type="Law and Order",
        category="Harassment",
        description="Harassment incident at bus depot.",
        latitude=12.97,
        longitude=77.59,
        authority_type="Police",
        authority_id=p_auth.id,
        status="Investigation in Progress",
        identity_disclosed=False
    )
    c_private_civic = Complaint(
        complaint_id="CIV-2026-00007",
        citizen_id=citizen.id,
        complaint_type="Civic",
        category="Drainage",
        description="Drain blockage on 1st main.",
        latitude=12.96,
        longitude=77.60,
        authority_type="Panchayat",
        authority_id=pan_auth.id,
        status="In Progress",
        identity_disclosed=False
    )
    db.add_all([c_private_police, c_private_civic])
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
    if os.path.exists("./data/test_security.db"):
        try:
            os.remove("./data/test_security.db")
        except Exception:
            pass


def test_password_hash_never_exposed_in_responses(client):
    """Verify password_hash is never exposed in user registration, login, or profile payloads."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "private_citizen", "password": "SuperSecretPass123!"}
    )
    assert login_res.status_code == 200
    login_data = login_res.json()
    assert "password" not in str(login_data).lower()
    assert "password_hash" not in login_data["user"]
    assert "password_hash" not in str(login_data)

    token = login_data["access_token"]
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert "password" not in str(me_data).lower()


def test_database_at_rest_pii_encryption():
    """Verify raw PII is never stored in plaintext inside the database storage layer."""
    db = TestingSessionLocal()
    profile = db.query(CitizenProfile).first()
    assert profile is not None
    # Must NOT equal plaintext
    assert profile.encrypted_name != "Secret Citizen Name"
    assert profile.encrypted_phone != "+91-9988776655"
    assert profile.encrypted_email != "secret.citizen@privacy.org"
    # Cryptographic decryption must match original
    assert decrypt_pii(profile.encrypted_name) == "Secret Citizen Name"
    assert decrypt_pii(profile.encrypted_phone) == "+91-9988776655"
    assert decrypt_pii(profile.encrypted_email) == "secret.citizen@privacy.org"
    db.close()


def test_public_tracking_strict_identity_redaction(client):
    """Verify public case tracking never leaks citizen identity or contact info."""
    track_res = client.get("/api/citizen/track/POL-2026-00007")
    assert track_res.status_code == 200
    data = track_res.json()
    assert "Secret Citizen Name" not in str(data)
    assert "+91-9988776655" not in str(data)
    assert "secret.citizen@privacy.org" not in str(data)


def test_police_zero_knowledge_identity_protection(client):
    """Verify Police official CANNOT see citizen identity when identity_disclosed is False."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "police_investigator", "password": "PolicePass123!"}
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    case_res = client.get("/api/police/cases/POL-2026-00007", headers=headers)
    assert case_res.status_code == 200
    case_data = case_res.json()
    assert case_data["citizen_name"] == "[Protected Anonymous - Not Disclosed]"
    assert case_data["citizen_contact"] == "[Protected Anonymous]"
    assert "Secret Citizen Name" not in str(case_data)
    assert "+91-9988776655" not in str(case_data)


def test_panchayat_zero_knowledge_identity_protection(client):
    """Verify Panchayat official CANNOT see citizen identity when identity_disclosed is False."""
    login_res = client.post(
        "/api/auth/login",
        json={"username": "panchayat_admin", "password": "PanchayatPass123!"}
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    comp_res = client.get("/api/panchayat/complaints/CIV-2026-00007", headers=headers)
    assert comp_res.status_code == 200
    comp_data = comp_res.json()
    assert comp_data["citizen_name"] == "[Protected Anonymous - Not Disclosed]"
    assert comp_data["citizen_contact"] == "[Protected Anonymous]"
    assert "Secret Citizen Name" not in str(comp_data)
    assert "+91-9988776655" not in str(comp_data)


def test_jwt_tamper_and_invalid_token_rejection(client):
    """Verify tampered and forged JWT tokens are strictly rejected."""
    # 1. Invalid Bearer Token
    res = client.get("/api/police/cases", headers={"Authorization": "Bearer invalid_forged_jwt_token"})
    assert res.status_code == 401

    # 2. Missing authorization header on protected route
    res2 = client.get("/api/police/cases")
    assert res2.status_code == 401
