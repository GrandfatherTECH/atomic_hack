from pydantic import BaseModel
from typing import List, Dict, Any, Literal, Optional
from datetime import datetime


class SlideDraft(BaseModel):
    slide_id: str
    order: int
    title: str
    section: str
    layout_type: str
    content_plan: List[str]
    source_refs: List[Dict[str, Any]]
    status: str
    template: Literal[1, 3, 5] = 3  # Шаблон слайда: 1=титульная, 3=текст+графика, 5=структурированный
    attachment_type: Literal["none", "image", "chart"] = "none"  # Тип приложения: none, image, chart


class SlideGenerated(BaseModel):
    """Модель для сгенерированного слайда"""
    slide_id: str
    order: int
    title: str
    layout: str  # title_bullets, two_column, diagram, chart
    template: Literal[1, 3, 5] = 3
    attachment_type: Literal["none", "image", "chart"] = "none"
    generated_content: Dict[str, Any]  # JSON с контентом от нейронки
    html: str  # Готовый HTML слайда
    visualization: Optional[Dict[str, Any]] = None
    status: Literal["generating", "generated", "error"] = "generated"
    generated_at: Optional[str] = None
    error_message: Optional[str] = None
