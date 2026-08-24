import os
import sys
import pytest
from fastapi.testclient import TestClient

# Ensure backend directory is on sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.main import app
from app.config import settings

client = TestClient(app)


def test_root_endpoint():
    """Verify root endpoint returns project metadata and status."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["project"] == settings.PROJECT_NAME
    assert data["version"] == settings.PROJECT_VERSION
    assert data["status"] == "online"
    assert "server_time" in data


def test_health_check_endpoint():
    """Verify health endpoint returns healthy status and connected database."""
    response = client.get(f"{settings.API_V1_STR}/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "Secure City API"
    assert data["database"] == "connected"
    assert "timestamp" in data


def test_openapi_docs():
    """Verify Swagger OpenAPI schema is generated properly."""
    response = client.get(f"{settings.API_V1_STR}/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == settings.PROJECT_NAME
    assert "/api/health" in schema["paths"]
