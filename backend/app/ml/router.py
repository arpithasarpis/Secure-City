import math
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from app.models.authority import Authority, AuthorityType


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great circle distance between two points on the Earth
    in kilometers using the Haversine formula.
    """
    # Earth radius in kilometers
    R = 6371.0

    # Convert degrees to radians
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    # Haversine formula
    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(delta_lambda / 2.0) ** 2)
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    distance = R * c
    return round(distance, 3)


def find_nearest_authority(
    db: Session,
    authority_type: str,
    latitude: float,
    longitude: float
) -> Tuple[Optional[Authority], float]:
    """
    Find the geographically closest authority (Police Station or Grama Panchayat)
    based on the complaint's latitude and longitude using Haversine calculation.
    
    Returns:
      (Authority object or None, distance in kilometers)
    """
    auth_enum = AuthorityType.POLICE if authority_type.lower() in ["police", "law and order", "law_and_order"] else AuthorityType.PANCHAYAT
    
    authorities = db.query(Authority).filter(Authority.authority_type == auth_enum).all()
    if not authorities:
        # Fallback: check any matching string authority
        authorities = db.query(Authority).all()
        if not authorities:
            return None, 0.0

    nearest_authority = None
    min_distance = float("inf")

    for auth in authorities:
        if auth.authority_type == auth_enum:
            dist = haversine_distance_km(latitude, longitude, auth.latitude, auth.longitude)
            if dist < min_distance:
                min_distance = dist
                nearest_authority = auth

    # If no exact type match was found, pick closest from available
    if not nearest_authority and authorities:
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
    computes nearest physical station/panchayat using Haversine, and formats response.
    """
    target_dept = "Police" if complaint_type.lower() in ["law and order", "police", "law_and_order"] else "Panchayat"
    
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
