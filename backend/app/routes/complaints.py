import os
import uuid
import json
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
    StatusHistoryResponse,
    SOSCreate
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
    Upload a single photo (image) or video evidence file for a complaint.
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


@router.post("/complaints/upload-multiple")
async def upload_multiple_media(files: List[UploadFile] = File(...)):
    """
    Upload multiple photo/video evidence files in a single request.
    Returns list of media URLs.
    """
    if len(files) > 10:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Maximum 10 files allowed per complaint.")

    results = []
    for file in files:
        if not file.content_type:
            continue
        if not (file.content_type.startswith("image/") or file.content_type.startswith("video/")):
            continue
        media_type = "image" if file.content_type.startswith("image/") else "video"
        ext = os.path.splitext(file.filename)[1].lower() if file.filename else ""
        if not ext:
            ext = ".jpg" if media_type == "image" else ".mp4"
        unique_filename = f"{uuid.uuid4().hex[:12]}_{datetime.now().strftime('%Y%m%d%H%M%S')}{ext}"
        dest_path = os.path.join(UPLOAD_DIR, unique_filename)
        try:
            with open(dest_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            results.append({"url": f"/uploads/{unique_filename}", "media_type": media_type})
        except Exception:
            continue

    return {"uploaded": results, "count": len(results)}


@router.post("/complaints/sos", response_model=ComplaintResponse, status_code=status.HTTP_201_CREATED)
def submit_sos_emergency(
    sos_in: SOSCreate,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db)
):
    """
    SOS Emergency Fast-Path: Immediately creates a Critical Police complaint,
    bypassing normal AI classification queue. Returns complaint ID instantly.
    """
    case_id = generate_unique_complaint_id(db, "Law and Order")
    citizen_id = current_user.id if current_user else None

    # Find nearest police station
    assigned_authority, distance_km = find_nearest_authority(
        db, "Police", sos_in.latitude, sos_in.longitude
    )
    authority_id = assigned_authority.id if assigned_authority else None

    ai_summary = (
        "SOS EMERGENCY ALERT | Category: Emergency | Department: Police | "
        "Severity: Critical | Police Involvement Required: Yes | Fast-Path Routed"
    )

    sos_complaint = Complaint(
        complaint_id=case_id,
        citizen_id=citizen_id,
        complaint_type="Law and Order",
        category="Emergency",
        description=sos_in.description.strip() if sos_in.description else "SOS Emergency Alert",
        latitude=sos_in.latitude,
        longitude=sos_in.longitude,
        location_name=sos_in.location_name or f"GPS: {sos_in.latitude:.4f}, {sos_in.longitude:.4f}",
        authority_type="Police",
        authority_id=authority_id,
        status="Case Generated",
        confidence_score=1.0,
        identity_disclosed=True,  # SOS always shares identity for emergency response
        severity="Critical",
        police_involvement=True,
        ai_summary=ai_summary,
        is_sos=True
    )
    db.add(sos_complaint)
    db.flush()

    # Record initial status history
    status_entry = StatusHistory(
        complaint_id=sos_complaint.id,
        old_status="None",
        new_status="Case Generated",
        remarks="SOS Emergency Alert — Fast-path created. Routed to nearest police station.",
        changed_by=citizen_id
    )
    db.add(status_entry)

    # Audit log
    audit = AuditLog(
        complaint_id=sos_complaint.id,
        action="SOS Emergency Created",
        performed_by=citizen_id,
        user_role=current_user.role.value if current_user else "Anonymous Citizen",
        details=f"SOS emergency {case_id} filed. GPS: {sos_in.latitude}, {sos_in.longitude}"
    )
    db.add(audit)

    db.commit()
    db.refresh(sos_complaint)
    return sos_complaint


@router.post("/complaints", response_model=ComplaintResponse, status_code=status.HTTP_201_CREATED)
def submit_complaint(
    complaint_in: ComplaintCreate,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db)
):
    """
    Submit a civic, law-and-order, infrastructure, or municipal services complaint.
    AI classifies the complaint into department, category, severity, and police-involvement.
    Automatically routes to nearest authority unit using GPS + Haversine distance.
    """
    # AI Classification
    classification = classify_complaint(complaint_in.description)
    category = complaint_in.category if complaint_in.category else classification["category"]
    complaint_type = classification["complaint_type"]
    authority_type = classification["department"]
    confidence = classification["confidence"]
    severity = classification.get("severity", "Medium")
    police_involvement = classification.get("police_involvement", False)
    ai_summary = classification.get("ai_summary", "")

    # Generate unique Case ID
    case_id = generate_unique_complaint_id(db, complaint_type)

    # Determine initial status
    if authority_type == "Police":
        initial_status = "Case Generated"
    elif authority_type == "PWD":
        initial_status = "PWD Assigned"
    elif authority_type == "Municipal":
        initial_status = "Municipal Assigned"
    else:
        initial_status = "Submitted"

    # Find nearest authority
    assigned_authority, distance_km = find_nearest_authority(
        db,
        authority_type,
        complaint_in.latitude,
        complaint_in.longitude
    )
    authority_id = assigned_authority.id if assigned_authority else None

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
        media_type=complaint_in.media_type,
        media_urls=complaint_in.media_urls,
        severity=severity,
        police_involvement=police_involvement,
        ai_summary=ai_summary,
        is_sos=False
    )
    db.add(new_complaint)
    db.flush()

    # Record initial StatusHistory
    has_evidence = bool(complaint_in.media_url or complaint_in.media_urls)
    status_entry = StatusHistory(
        complaint_id=new_complaint.id,
        old_status="None",
        new_status=initial_status,
        remarks="Complaint filed into system with evidence." if has_evidence else "Complaint filed into system.",
        changed_by=citizen_id
    )
    db.add(status_entry)

    # Audit log
    actor_role = current_user.role.value if current_user else "Anonymous Citizen"
    audit = AuditLog(
        complaint_id=new_complaint.id,
        action="Complaint created",
        performed_by=citizen_id,
        user_role=actor_role,
        details=f"Complaint {case_id} created with status '{initial_status}', dept={authority_type}, severity={severity}"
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
    Public tracking endpoint: Retrieve full complaint status and timeline by Case/Complaint ID.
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
