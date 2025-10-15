from fastapi import APIRouter

from app.core.ai_models import (
    AVAILABLE_MODELS,
    AVAILABLE_THEMES,
    AVAILABLE_STYLES,
    DEFAULT_MODEL,
)

router = APIRouter(tags=["Models"])


@router.get("/models")
async def get_available_models():
    """Get list of available AI models, themes, and styles"""
    return {
        "models": AVAILABLE_MODELS,
        "themes": AVAILABLE_THEMES,
        "styles": AVAILABLE_STYLES,
        "default_model": DEFAULT_MODEL,
    }
