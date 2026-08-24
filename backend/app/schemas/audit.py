from datetime import datetime
from typing import Optional, Dict
from pydantic import BaseModel, ConfigDict


class AuditLogResponse(BaseModel):
    id: int
    complaint_id: Optional[int] = None
    complaint_case_id: Optional[str] = None
    action: str
    performed_by: Optional[int] = None
    performed_by_name: Optional[str] = "System"
    user_role: str
    details: Optional[str] = None
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class AuditStatsResponse(BaseModel):
    total_events: int
    action_breakdown: Dict[str, int]
