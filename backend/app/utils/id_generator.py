from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.complaint import Complaint


def generate_unique_complaint_id(db: Session, complaint_type: str) -> str:
    """
    Generates a unique, non-duplicating Case/Complaint ID.
    Format:
      - Police / Law and Order:    POL-YYYY-00001
      - Civic / Panchayat:         CIV-YYYY-00001
      - Infrastructure / PWD:      PWD-YYYY-00001
      - Municipal Services:        MUN-YYYY-00001
    """
    current_year = datetime.now(timezone.utc).year

    ct_lower = complaint_type.lower().strip()
    if ct_lower in ["police", "law and order", "law_and_order"]:
        prefix = "POL"
    elif ct_lower in ["infrastructure", "pwd"]:
        prefix = "PWD"
    elif ct_lower in ["municipal services", "municipal"]:
        prefix = "MUN"
    else:
        prefix = "CIV"  # Civic / Panchayat default

    pattern = f"{prefix}-{current_year}-%"

    # Query highest sequential number for prefix and current year
    highest_record = (
        db.query(Complaint.complaint_id)
        .filter(Complaint.complaint_id.like(pattern))
        .order_by(Complaint.complaint_id.desc())
        .first()
    )

    if highest_record and highest_record[0]:
        try:
            # Extract numeric suffix: "PWD-2026-00042" → 42
            parts = highest_record[0].split("-")
            seq_num = int(parts[-1]) + 1
        except Exception:
            count = db.query(Complaint).filter(Complaint.complaint_id.like(pattern)).count()
            seq_num = count + 1
    else:
        seq_num = 1

    unique_id = f"{prefix}-{current_year}-{seq_num:05d}"

    # Defensive collision check
    while db.query(Complaint).filter(Complaint.complaint_id == unique_id).first():
        seq_num += 1
        unique_id = f"{prefix}-{current_year}-{seq_num:05d}"

    return unique_id
