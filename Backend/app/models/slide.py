from pydantic import BaseModel
from typing import List, Dict, Any, Literal, Optional


class SlideDraft(BaseModel):
    slide_id: str
    order: int
    title: str
    section: str
    layout_type: str
    content_plan: List[str]
    source_refs: List[Dict[str, Any]]
    status: str
    attachment_type: Literal["none", "image", "chart"] = "none"


class SlideGenerated(BaseModel):
    """Модель для сгенерированного слайда"""

    slide_id: str
    order: int
    title: str
    layout: str  # title_bullets, two_column, diagram, chart
    density: Literal["comfortable", "dense", "compressed"] = "comfortable"
    attachment_type: Literal["none", "image", "chart"] = "none"
    content: Dict[str, Any]
    html: str  # Готовый HTML слайда
    status: Literal["generating", "generated", "error"] = "generated"
    generated_at: Optional[str] = None
    source: Optional[Dict[str, Any]] = None
    render: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
