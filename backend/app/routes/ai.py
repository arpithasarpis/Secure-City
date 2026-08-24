from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.authority import Authority, AuthorityType
from app.ml.classifier import classify_complaint
from app.ml.router import route_complaint_location, find_nearest_authority
from app.schemas.complaint import AuthoritySimpleResponse

router = APIRouter(tags=["AI & Routing"])


class ClassifyRequest(BaseModel):
    text: str = Field(..., min_length=3, description="Complaint text description to classify")
    latitude: Optional[float] = Field(default=None, description="Optional incident latitude")
    longitude: Optional[float] = Field(default=None, description="Optional incident longitude")


class ClassifyResponse(BaseModel):
    department: str = Field(..., description="Assigned department: Police or Panchayat")
    category: str = Field(..., description="Specific classified category")
    complaint_type: str = Field(..., description="High-level category: Law and Order or Civic")
    confidence: float = Field(..., description="Confidence score between 0.0 and 1.0")
    matched_keywords: List[str] = Field(default=[], description="Extracted domain keywords")


class RouteRequest(BaseModel):
    complaint_type: str = Field(..., description="Complaint type: 'Law and Order' or 'Civic'")
    category: Optional[str] = Field(default=None, description="Category name")
    latitude: float = Field(..., description="Incident Latitude")
    longitude: float = Field(..., description="Incident Longitude")


class RouteResponse(BaseModel):
    department: str
    assigned_authority: Optional[AuthoritySimpleResponse] = None
    distance_km: float
    routing_status: str


@router.post("/classify", response_model=ClassifyResponse)
def classify_text_endpoint(payload: ClassifyRequest):
    """
    Classify complaint text using Scikit-Learn TF-IDF + Naive Bayes + Keyword NLP model.
    Returns the department, category, type, and confidence score.
    """
    result = classify_complaint(payload.text)
    return ClassifyResponse(
        department=result["department"],
        category=result["category"],
        complaint_type=result["complaint_type"],
        confidence=result["confidence"],
        matched_keywords=result["matched_keywords"]
    )


@router.post("/route", response_model=RouteResponse)
def route_location_endpoint(payload: RouteRequest, db: Session = Depends(get_db)):
    """
    Geographical location-based routing using Haversine calculation.
    Finds and assigns the nearest Police Station or Grama Panchayat.
    """
    result = route_complaint_location(
        db=db,
        complaint_type=payload.complaint_type,
        category=payload.category or "",
        latitude=payload.latitude,
        longitude=payload.longitude
    )
    return RouteResponse(
        department=result["department"],
        assigned_authority=result["assigned_authority"],
        distance_km=result["distance_km"],
        routing_status=result["routing_status"]
    )


@router.get("/authorities", response_model=List[AuthoritySimpleResponse])
def list_authorities(
    authority_type: Optional[str] = Query(None, description="Filter by Police or Panchayat"),
    db: Session = Depends(get_db)
):
    """
    List all registered Police Stations and Grama Panchayats.
    """
    query = db.query(Authority)
    if authority_type:
        auth_enum = AuthorityType.POLICE if authority_type.lower() == "police" else AuthorityType.PANCHAYAT
        query = query.filter(Authority.authority_type == auth_enum)
    return query.all()
