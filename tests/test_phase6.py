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
from app.models.authority import Authority, AuthorityType
from app.ml.router import haversine_distance_km, find_nearest_authority, route_complaint_location

# Test database
TEST_DB_URL = "sqlite:///./data/test_routing.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    # Seed 2 Police Stations and 2 Panchayats at distinct coordinates
    p1 = Authority(
        name="Indiranagar Police Station",
        authority_type=AuthorityType.POLICE,
        latitude=12.9784,
        longitude=77.6408,
        location="100ft Road, Indiranagar",
        contact="+91-80-22942500",
        service_area="Indiranagar Zone"
    )
    p2 = Authority(
        name="Whitefield Police Station",
        authority_type=AuthorityType.POLICE,
        latitude=12.9698,
        longitude=77.7499,
        location="ITPL Main Road, Whitefield",
        contact="+91-80-22942600",
        service_area="Whitefield Zone"
    )
    c1 = Authority(
        name="Domlur Grama Panchayat",
        authority_type=AuthorityType.PANCHAYAT,
        latitude=12.9609,
        longitude=77.6387,
        location="Old Airport Road, Domlur",
        contact="+91-80-25270000",
        service_area="Domlur Zone"
    )
    c2 = Authority(
        name="Kadugodi Grama Panchayat",
        authority_type=AuthorityType.PANCHAYAT,
        latitude=12.9982,
        longitude=77.7600,
        location="Kadugodi Circle, Station Road",
        contact="+91-80-28450000",
        service_area="Kadugodi Zone"
    )
    db.add_all([p1, p2, c1, c2])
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
    if os.path.exists("./data/test_routing.db"):
        try:
            os.remove("./data/test_routing.db")
        except Exception:
            pass


def test_haversine_distance_calculation():
    """Verify mathematical correctness of Haversine distance."""
    # Indiranagar (12.9784, 77.6408) to Domlur (12.9609, 77.6387) is ~1.95 km
    dist = haversine_distance_km(12.9784, 77.6408, 12.9609, 77.6387)
    assert 1.8 <= dist <= 2.2

    # Same coordinate distance must be 0.0
    zero_dist = haversine_distance_km(12.9784, 77.6408, 12.9784, 77.6408)
    assert zero_dist == 0.0


def test_police_nearest_routing(client):
    """Verify Law and Order complaint close to Indiranagar is assigned to Indiranagar Police Station."""
    db = TestingSessionLocal()
    # Location right next to Indiranagar Metro (12.9780, 77.6400)
    auth, dist = find_nearest_authority(db, "Police", 12.9780, 77.6400)
    assert auth is not None
    assert auth.name == "Indiranagar Police Station"
    assert dist < 0.5  # under 500 meters

    # Location in Whitefield (12.9700, 77.7500)
    wf_auth, wf_dist = find_nearest_authority(db, "Police", 12.9700, 77.7500)
    assert wf_auth is not None
    assert wf_auth.name == "Whitefield Police Station"
    assert wf_dist < 0.5
    db.close()


def test_panchayat_nearest_routing(client):
    """Verify Civic complaint is routed to the nearest Grama Panchayat."""
    db = TestingSessionLocal()
    # Domlur location
    auth, dist = find_nearest_authority(db, "Panchayat", 12.9610, 77.6380)
    assert auth is not None
    assert auth.name == "Domlur Grama Panchayat"

    # Kadugodi location
    kad_auth, kad_dist = find_nearest_authority(db, "Panchayat", 12.9980, 77.7610)
    assert kad_auth is not None
    assert kad_auth.name == "Kadugodi Grama Panchayat"
    db.close()


def test_route_api_endpoint(client):
    """Verify POST /api/route endpoint with distance and metadata."""
    response = client.post(
        "/api/route",
        json={
            "complaint_type": "Law and Order",
            "category": "Theft",
            "latitude": 12.9780,
            "longitude": 77.6400
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["department"] == "Police"
    assert data["assigned_authority"]["name"] == "Indiranagar Police Station"
    assert data["distance_km"] < 1.0
    assert data["routing_status"] == "Success"


def test_authorities_list_api(client):
    """Verify GET /api/authorities endpoint with filter support."""
    res_all = client.get("/api/authorities")
    assert res_all.status_code == 200
    assert len(res_all.json()) >= 4

    res_police = client.get("/api/authorities?authority_type=Police")
    assert res_police.status_code == 200
    assert all(a["authority_type"] == "Police" for a in res_police.json())
