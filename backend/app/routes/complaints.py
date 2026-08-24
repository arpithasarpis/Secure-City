import os
import uuid
import shutil
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, File, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.models.complaint import Complaint, StatusHistory
from app.models.authority import Authority, AuthorityType
from app.models.audit import AuditLog
from app.schemas.complaint import (
    ComplaintCreate,
    ComplaintResponse,
    ComplaintDetailResponse,
    StatusHistoryResponse
)
from app.auth.dependencies import get_optional_user, get_current_user, require_roles
from app.utils.id_generator import generate_unique_complaint_id

router = APIRouter(tags=["Complaints"])

from app.ml.classifier import classify_complaint
from app.ml.router import find_nearest_authority

UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/complaints/upload")
async def upload_complaint_media(file: UploadFile = File(...)):
    """
    Upload photo (image) or video evidence for a complaint.
    Returns the media URL and detected media type (image or video).
    """
    if not file.content_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing file content-type"
        )
    
    media_type = None
    if file.content_type.startswith("image/"):
        media_type = "image"
    elif file.content_type.startswith("video/"):
        media_type = "video"
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{file.content_type}'. Please upload an image (JPG, PNG, WebP) or video (MP4, WebM)."
        )
    
    ext = os.path.splitext(file.filename)[1].lower() if file.filename else ""
    if not ext:
        ext = ".jpg" if media_type == "image" else ".mp4"
        
    unique_filename = f"{uuid.uuid4().hex[:12]}_{datetime.now().strftime('%Y%m%d%H%M%S')}{ext}"
    dest_path = os.path.join(UPLOAD_DIR, unique_filename)
    
    try:
        with open(dest_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save evidence file: {str(e)}"
        )
        
    return {
        "url": f"/uploads/{unique_filename}",
        "filename": unique_filename,
        "media_type": media_type
    }


@router.post("/complaints", response_model=ComplaintResponse, status_code=status.HTTP_201_CREATED)
def submit_complaint(
    complaint_in: ComplaintCreate,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db)
):
    """
    Submit a civic or law-and-order complaint.
    Automatically assigns a unique non-duplicating Case/Complaint ID (POL-YYYY-XXXXX / CIV-YYYY-XXXXX),
    categorizes the issue, routes to nearest authority via Haversine distance, links identity only if authorized, and creates audit log.
    """
    # Categorize using AI/NLP engine
    classification = classify_complaint(complaint_in.description)
    category = complaint_in.category if complaint_in.category else classification["category"]
    complaint_type = classification["complaint_type"]
    authority_type = classification["department"]
    confidence = classification["confidence"]

    # 1. Generate unique Case ID
    case_id = generate_unique_complaint_id(db, complaint_type)

    initial_status = "Case Generated" if authority_type == "Police" else "Submitted"

    # 2. Find nearest authority using Haversine calculation
    assigned_authority, distance_km = find_nearest_authority(
        db,
        authority_type,
        complaint_in.latitude,
        complaint_in.longitude
    )
    authority_id = assigned_authority.id if assigned_authority else None

    # 3. Create Complaint record
    citizen_id = current_user.id if current_user else None
    new_complaint = Complaint(
        complaint_id=case_id,
        citizen_id=citizen_id,
        complaint_type=complaint_type,
        category=category,
        description=complaint_in.description.strip(),
        latitude=complaint_in.latitude,
        longitude=complaint_in.longitude,
        location_name=complaint_in.location_name,
        authority_type=authority_type,
        authority_id=authority_id,
        status=initial_status,
        confidence_score=confidence,
        identity_disclosed=complaint_in.identity_disclosed,
        media_url=complaint_in.media_url,
        media_type=complaint_in.media_type
    )
    db.add(new_complaint)
    db.flush()

    # 4. Record initial StatusHistory entry
    status_entry = StatusHistory(
        complaint_id=new_complaint.id,
        old_status="None",
        new_status=initial_status,
        remarks="Complaint filed into system with evidence." if complaint_in.media_url else "Complaint filed into system.",
        changed_by=citizen_id
    )
    db.add(status_entry)

    # 5. Record AuditLog
    actor_role = current_user.role.value if current_user else "Anonymous Citizen"
    audit = AuditLog(
        complaint_id=new_complaint.id,
        action="Complaint created",
        performed_by=citizen_id,
        user_role=actor_role,
        details=f"Complaint {case_id} created with initial status '{initial_status}'"
    )
    db.add(audit)

    db.commit()
    db.refresh(new_complaint)

    return new_complaint


@router.get("/complaints/{complaint_identifier}", response_model=ComplaintDetailResponse)
def get_complaint_by_id(
    complaint_identifier: str,
    db: Session = Depends(get_db)
):
    """
    Public tracking endpoint: Retrieve full complaint status and timeline history by Case/Complaint ID (e.g. POL-2026-00001).
    Does NOT reveal sensitive citizen personal identity.
    """
    complaint = None
    if complaint_identifier.isdigit():
        complaint = db.query(Complaint).filter(Complaint.id == int(complaint_identifier)).first()
    if not complaint:
        complaint = db.query(Complaint).filter(Complaint.complaint_id == complaint_identifier.strip()).first()

    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Complaint '{complaint_identifier}' not found."
        )

    # Prepare status history items
    history_items = []
    for h in complaint.status_history:
        actor_name = h.actor.username if h.actor else "System"
        history_items.append(
            StatusHistoryResponse(
                id=h.id,
                complaint_id=h.complaint_id,
                old_status=h.old_status,
                new_status=h.new_status,
                remarks=h.remarks,
                changed_at=h.changed_at,
                changed_by_name=actor_name
            )
        )

    response_data = ComplaintDetailResponse.model_validate(complaint)
    response_data.status_history = history_items
    return response_data


@router.get("/citizen/complaints", response_model=List[ComplaintResponse])
def get_citizen_complaints(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieve all complaints filed by the currently authenticated citizen.
    """
    complaints = (
        db.query(Complaint)
        .filter(Complaint.citizen_id == current_user.id)
        .order_by(Complaint.created_at.desc())
        .all()
    )
    return complaints
