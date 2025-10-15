from pydantic import BaseModel
from typing import Optional


class TaskStatus(BaseModel):
    id: str
    status: str
    stage: str
    progress: float
    message: str