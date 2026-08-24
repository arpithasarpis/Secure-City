import os
import sys
import pytest
from fastapi.testclient import TestClient

# Ensure backend directory is on sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.main import app
from app.ml.classifier import classify_complaint, classifier_engine

client = TestClient(app)


def test_street_light_classification_requirement():
    """Verify specification example: 'Street light has not been working for three days.'"""
    text = "Street light has not been working for three days."
    result = classify_complaint(text)
    
    assert result["department"] == "Panchayat"
    assert result["category"] == "Street Light"
    assert result["complaint_type"] == "Civic"
    assert result["confidence"] >= 0.85
    assert "street light" in result["matched_keywords"] or "working" in result["matched_keywords"]


def test_robbery_classification_requirement():
    """Verify specification example: 'Someone attempted to rob our shop.'"""
    text = "Someone attempted to rob our shop."
    result = classify_complaint(text)
    
    assert result["department"] == "Police"
    assert result["category"] == "Robbery"
    assert result["complaint_type"] == "Law and Order"
    assert result["confidence"] >= 0.85
    assert "rob" in result["matched_keywords"]


def test_theft_and_law_and_order_classification():
    """Verify theft classification: 'My phone was stolen near the bus stand.'"""
    text = "My phone was stolen near the bus stand."
    result = classify_complaint(text)
    
    assert result["department"] == "Police"
    assert result["category"] == "Theft"
    assert result["complaint_type"] == "Law and Order"
    assert "stolen" in result["matched_keywords"] or "phone" in result["matched_keywords"]


def test_civic_issues_all_categories():
    """Verify classification across all 5 civic categories."""
    cases = [
        ("Huge garbage pile rotting near the school gate", "Garbage", "Panchayat", "Civic"),
        ("There is no water supply in our village", "Water Supply", "Panchayat", "Civic"),
        ("Dangerous potholes on the main highway road", "Road Maintenance", "Panchayat", "Civic"),
        ("Open sewage drain overflowing into residential area", "Drainage", "Panchayat", "Civic"),
        ("Broken street lamp pole fixture", "Street Light", "Panchayat", "Civic")
    ]
    for text, expected_cat, expected_dept, expected_type in cases:
        res = classify_complaint(text)
        assert res["category"] == expected_cat, f"Failed for text '{text}': got {res['category']}"
        assert res["department"] == expected_dept
        assert res["complaint_type"] == expected_type


def test_law_and_order_all_categories():
    """Verify classification across all 5 Law and Order categories."""
    cases = [
        ("Bicycle was stolen outside the store", "Theft", "Police", "Law and Order"),
        ("Armed men attempted a robbery at the gas station", "Robbery", "Police", "Law and Order"),
        ("Repeated harassment and stalking near college", "Harassment", "Police", "Law and Order"),
        ("Head on car collision accident with injuries", "Accident", "Police", "Law and Order"),
        ("Suspicious unidentified individuals checking door locks", "Suspicious Activity", "Police", "Law and Order")
    ]
    for text, expected_cat, expected_dept, expected_type in cases:
        res = classify_complaint(text)
        assert res["category"] == expected_cat, f"Failed for text '{text}': got {res['category']}"
        assert res["department"] == expected_dept
        assert res["complaint_type"] == expected_type


def test_classify_api_endpoint():
    """Verify POST /api/classify endpoint."""
    response = client.post(
        "/api/classify",
        json={"text": "Water pipeline is broken and leaking severely on 2nd cross."}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["department"] == "Panchayat"
    assert data["category"] == "Water Supply"
    assert data["complaint_type"] == "Civic"
    assert data["confidence"] > 0.70
    assert isinstance(data["matched_keywords"], list)
