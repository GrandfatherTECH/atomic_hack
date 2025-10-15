from pydantic import BaseModel
from datetime import datetime
from typing import Dict, Any, Optional


class Project(BaseModel):
    id: str
    name: str
    ttl_hours: int
    settings: Dict[str, Any]
    status: str
    created_at: datetime
    expires_at: Optional[datetime] = None
    current_task_id: Optional[str] = None
    last_indexed: Optional[str] = None
    indexing_message: Optional[str] = None
    current_task_status: Optional[Dict[str, Any]] = None
    deletion_job_id: Optional[str] = None