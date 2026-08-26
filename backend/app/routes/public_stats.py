from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.models.complaint import Complaint

router = APIRouter(prefix="/stats", tags=["Public Statistics"])


class DepartmentStats(BaseModel):
    department: str
    total: int
    pending: int
    in_progress: int
    resolved: int


class AllDepartmentStats(BaseModel):
    police: DepartmentStats
    panchayat: DepartmentStats
    pwd: DepartmentStats
    municipal: DepartmentStats
    grand_total: int


@router.get("/departments", response_model=AllDepartmentStats)
def get_all_department_stats(db: Session = Depends(get_db)):
    """
    Public endpoint: Returns aggregate complaint statistics for all 4 departments.
    No authentication required. Does NOT expose any citizen identity or complaint details.
    """
    def dept_stats(dept_name: str, pending_statuses: list, in_progress_statuses: list, resolved_statuses: list) -> DepartmentStats:
        q = db.query(Complaint).filter(Complaint.authority_type == dept_name)
        total = q.count()
        pending = q.filter(Complaint.status.in_(pending_statuses)).count()
        in_progress = q.filter(Complaint.status.in_(in_progress_statuses)).count()
        resolved = q.filter(Complaint.status.in_(resolved_statuses)).count()
        return DepartmentStats(
            department=dept_name,
            total=total,
            pending=pending,
            in_progress=in_progress,
            resolved=resolved
        )

    police = dept_stats(
        "Police",
        pending_statuses=["Submitted", "Case Generated"],
        in_progress_statuses=["Acknowledged", "Investigation in Progress"],
        resolved_statuses=["Resolved", "Closed"]
    )

    panchayat = dept_stats(
        "Panchayat",
        pending_statuses=["Submitted"],
        in_progress_statuses=["Acknowledged", "In Progress"],
        resolved_statuses=["Resolved"]
    )

    pwd = dept_stats(
        "PWD",
        pending_statuses=["Submitted", "PWD Assigned"],
        in_progress_statuses=["Received", "Site Inspection", "Estimate Prepared", "Approval Pending", "Work Started"],
        resolved_statuses=["Work Completed", "Resolved", "Closed"]
    )

    municipal = dept_stats(
        "Municipal",
        pending_statuses=["Submitted", "Municipal Assigned"],
        in_progress_statuses=["Received", "Inspection", "Action Started"],
        resolved_statuses=["Work Completed", "Resolved", "Closed"]
    )

    grand_total = police.total + panchayat.total + pwd.total + municipal.total

    return AllDepartmentStats(
        police=police,
        panchayat=panchayat,
        pwd=pwd,
        municipal=municipal,
        grand_total=grand_total
    )
