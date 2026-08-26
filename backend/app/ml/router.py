import math
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from app.models.authority import Authority, AuthorityType


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great circle distance between two points on the Earth
    in kilometers using the Haversine formula.
    """
    R = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(delta_lambda / 2.0) ** 2)
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    distance = R * c
    return round(distance, 3)


def _dept_to_authority_type(authority_type: str) -> Optional[AuthorityType]:
    """Map department string to AuthorityType enum."""
    mapping = {
        "police": AuthorityType.POLICE,
        "law and order": AuthorityType.POLICE,
        "law_and_order": AuthorityType.POLICE,
        "panchayat": AuthorityType.PANCHAYAT,
        "civic": AuthorityType.PANCHAYAT,
        "pwd": AuthorityType.PWD,
        "infrastructure": AuthorityType.PWD,
        "municipal": AuthorityType.MUNICIPAL,
        "municipal services": AuthorityType.MUNICIPAL,
    }
    return mapping.get(authority_type.lower().strip())


def find_nearest_authority(
    db: Session,
    authority_type: str,
    latitude: float,
    longitude: float
) -> Tuple[Optional[Authority], float]:
    """
    Find the geographically closest authority for the given department type
    using Haversine calculation.

    Supports: Police, Panchayat, PWD, Municipal

    Returns:
      (Authority object or None, distance in kilometers)
    """
    auth_enum = _dept_to_authority_type(authority_type)

    if auth_enum:
        authorities = db.query(Authority).filter(Authority.authority_type == auth_enum).all()
    else:
        authorities = db.query(Authority).all()

    if not authorities:
        return None, 0.0

    nearest_authority = None
    min_distance = float("inf")

    for auth in authorities:
        dist = haversine_distance_km(latitude, longitude, auth.latitude, auth.longitude)
        if dist < min_distance:
            min_distance = dist
            nearest_authority = auth

    return nearest_authority, min_distance if nearest_authority else 0.0


def route_complaint_location(
    db: Session,
    complaint_type: str,
    category: str,
    latitude: float,
    longitude: float
) -> Dict[str, Any]:
    """
    Complete routing workflow: Selects authority department from classification,
    computes nearest physical station using Haversine, and formats response.
    Supports Police, Panchayat, PWD, and Municipal.
    """
    # Determine target dept from complaint_type (set by classifier)
    dept_map = {
        "law and order": "Police",
        "civic": "Panchayat",
        "infrastructure": "PWD",
        "municipal services": "Municipal",
    }
    target_dept = dept_map.get(complaint_type.lower(), "Panchayat")

    nearest_auth, distance_km = find_nearest_authority(db, target_dept, latitude, longitude)

    auth_data = None
    if nearest_auth:
        auth_data = {
            "id": nearest_auth.id,
            "name": nearest_auth.name,
            "authority_type": nearest_auth.authority_type.value,
            "latitude": nearest_auth.latitude,
            "longitude": nearest_auth.longitude,
            "location": nearest_auth.location,
            "contact": nearest_auth.contact,
            "service_area": nearest_auth.service_area
        }

    return {
        "department": target_dept,
        "assigned_authority": auth_data,
        "distance_km": distance_km,
        "routing_status": "Success" if nearest_auth else "No Authority in Service Area"
    }
