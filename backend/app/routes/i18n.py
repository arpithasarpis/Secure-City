import os
import json
from typing import Dict, List
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

router = APIRouter(prefix="/locales", tags=["Localization & i18n"])

# Locate the frontend locales folder
_possible_paths = [
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "frontend", "locales")),
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "locales")),
    os.path.abspath(os.path.join(os.getcwd(), "frontend", "locales"))
]
LOCALES_DIR = next((p for p in _possible_paths if os.path.exists(p)), _possible_paths[0])


class SupportedLanguage(BaseModel):
    code: str
    name: str
    native_name: str


SUPPORTED_LANGUAGES = [
    SupportedLanguage(code="en", name="English", native_name="English"),
    SupportedLanguage(code="kn", name="Kannada", native_name="ಕನ್ನಡ"),
    SupportedLanguage(code="hi", name="Hindi", native_name="हिन्दी"),
    SupportedLanguage(code="te", name="Telugu", native_name="తెలుగు"),
    SupportedLanguage(code="ta", name="Tamil", native_name="தமிழ்"),
    SupportedLanguage(code="ml", name="Malayalam", native_name="മലയാളം")
]


@router.get("", response_model=List[SupportedLanguage])
def get_supported_languages():
    """
    Returns list of supported UI localization languages.
    """
    return SUPPORTED_LANGUAGES


@router.get("/{lang_code}", response_model=Dict[str, str])
def get_locale_dictionary(lang_code: str):
    """
    Returns full translation key-value mapping for the specified language.
    """
    lang = lang_code.lower().strip()
    file_path = os.path.join(LOCALES_DIR, f"{lang}.json")

    if not os.path.exists(file_path):
        available_codes = [l.code for l in SUPPORTED_LANGUAGES]
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locale '{lang_code}' not supported. Available: {available_codes}"
        )

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load locale dictionary: {str(e)}"
        )
