import os
import sys
import pytest
from fastapi.testclient import TestClient

# Ensure backend directory is on sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.main import app

client = TestClient(app)


def test_get_supported_languages():
    """Verify localization endpoint lists all supported languages."""
    res = client.get("/api/locales")
    assert res.status_code == 200
    languages = res.json()
    codes = [l["code"] for l in languages]
    expected_codes = ["en", "kn", "hi", "te", "ta", "ml"]
    for code in expected_codes:
        assert code in codes


def test_english_locale_content():
    """Verify English locale contains key application strings."""
    res = client.get("/api/locales/en")
    assert res.status_code == 200
    data = res.json()
    assert data["app_title"] == "Secure City"
    assert "Submit Complaint" in data["nav_submit"]
    assert "Track Existing Case" in data["landing_btn_track"]


def test_all_locales_content_and_key_parity():
    """Verify all 6 locale dictionaries contain matching keys to English and native characters."""
    en_res = client.get("/api/locales/en")
    assert en_res.status_code == 200
    en_keys = set(en_res.json().keys())

    languages_to_test = {
        "kn": "ಸೆಕ್ಯೂರ್ ಸಿಟಿ",
        "hi": "सिक्योर सिटी",
        "te": "సెక్యూర్ సిటీ",
        "ta": "செக்யூர் சிட்டி",
        "ml": "സെക്യൂർ സിറ്റി"
    }

    for code, expected_title_substring in languages_to_test.items():
        res = client.get(f"/api/locales/{code}")
        assert res.status_code == 200, f"Failed to load locale {code}"
        loc_data = res.json()
        loc_keys = set(loc_data.keys())

        # Every key in English must exist in all other languages
        assert en_keys == loc_keys, f"Key mismatch for locale {code}: missing {en_keys - loc_keys}, extra {loc_keys - en_keys}"
        # Verify language strings contain expected script Unicode characters
        assert expected_title_substring in loc_data["app_title"]


def test_unsupported_locale_handling():
    """Verify unsupported locale returns 404."""
    res = client.get("/api/locales/fr")
    assert res.status_code == 404
    assert "not supported" in res.json()["detail"]
