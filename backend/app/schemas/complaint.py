from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict
from app.models.authority import AuthorityType


class AuthoritySimpleResponse(BaseModel):
    id: int
    name: str
    authority_type: AuthorityType
    latitude: float
    longitude: float
    location: str
    contact: str
    service_area: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class StatusHistoryResponse(BaseModel):
    id: int
    complaint_id: int
    old_status: str
    new_status: str
    remarks: Optional[str] = None
    changed_at: datetime
    changed_by_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ComplaintCreate(BaseModel):
    description: str = Field(..., min_length=5, description="Detailed description of the complaint/incident")
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude of the incident location")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Longitude of the incident location")
    location_name: Optional[str] = Field(default=None, description="Landmark or location address name")
    category: Optional[str] = Field(default=None, description="Optional manual category; auto-classified if omitted")
    identity_disclosed: bool = Field(default=False, description="Consent to disclose identity for follow-up")
    # Single file (legacy)
    media_url: Optional[str] = Field(default=None, description="URL/path of uploaded photo or video evidence")
    media_type: Optional[str] = Field(default=None, description="Type of evidence media ('image' or 'video')")
    # Multiple files (new)
    media_urls: Optional[str] = Field(default=None, description="JSON array string of multiple media URLs")


class SOSCreate(BaseModel):
    description: str = Field(default="SOS Emergency Alert", description="Brief SOS description")
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Current GPS latitude")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Current GPS longitude")
    location_name: Optional[str] = Field(default=None, description="Location name")


class ComplaintResponse(BaseModel):
    id: int
    complaint_id: str
    citizen_id: Optional[int] = None
    complaint_type: str
    category: str
    description: str
    latitude: float
    longitude: float
    location_name: Optional[str] = None
    authority_type: str
    authority_id: Optional[int] = None
    assigned_authority: Optional[AuthoritySimpleResponse] = None
    status: str
    confidence_score: Optional[float] = 0.0
    identity_disclosed: bool
    media_url: Optional[str] = None
    media_type: Optional[str] = None
    media_urls: Optional[str] = None
    severity: Optional[str] = "Medium"
    police_involvement: Optional[bool] = False
    ai_summary: Optional[str] = None
    is_sos: Optional[bool] = False
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ComplaintDetailResponse(ComplaintResponse):
    status_history: List[StatusHistoryResponse] = []

    model_config = ConfigDict(from_attributes=True)


class StatusUpdate(BaseModel):
    status: str = Field(..., description="New complaint status")
    remarks: Optional[str] = Field(default=None, description="Investigation or action remarks")


class RemarkCreate(BaseModel):
    remarks: str = Field(..., min_length=2, description="Remarks or update note")
