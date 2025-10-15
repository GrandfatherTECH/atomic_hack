"""
Configuration for available AI models
"""

# Available AI models for presentation generation
AVAILABLE_MODELS = [
    {
        "id": "deephermes-3-llama-3-8b-preview",
        "name": "DeepHermes 3 Llama 3 8B",
        "description": "Fast and efficient for general presentations",
        "provider": "viberouter",
    },
    {
        "id": "deepseek-r1t2-chimera",
        "name": "DeepSeek R1T2 Chimera",
        "description": "Advanced reasoning capabilities",
        "provider": "viberouter",
    },
    {
        "id": "llama-3.1-8b-instruct-fp8",
        "name": "Llama 3.1 8B Instruct",
        "description": "Balanced performance and quality",
        "provider": "viberouter",
    },
    {
        "id": "llama-4-scout-17b-16e-instruct",
        "name": "Llama 4 Scout 17B",
        "description": "High-quality outputs with larger context",
        "provider": "viberouter",
    },
    {
        "id": "qwen2.5-coder-32b-instruct",
        "name": "Qwen 2.5 Coder 32B",
        "description": "Best for technical presentations",
        "provider": "viberouter",
    },
    {
        "id": "qwen3-4b",
        "name": "Qwen 3 4B",
        "description": "Fast and lightweight option",
        "provider": "viberouter",
    },
    {
        "id": "llama-4-scout-17b-16e-instruct",
        "name": "Llama 4 Scout 17B",
        "description": "High-quality outputs with larger context",
        "provider": "viberouter",
    },
]

# Default model if not specified
DEFAULT_MODEL = "deepseek-r1t2-chimera"

# Available themes for presentations
AVAILABLE_THEMES = [
    {"id": "professional", "name": "Professional", "description": "Clean and corporate"},
    {"id": "creative", "name": "Creative", "description": "Bold and colorful"},
    {"id": "minimal", "name": "Minimal", "description": "Simple and elegant"},
    {"id": "modern", "name": "Modern", "description": "Contemporary design"},
    {"id": "classic", "name": "Classic", "description": "Traditional look"},
]

# Available styling options
AVAILABLE_STYLES = [
    {"id": "formal", "name": "Formal", "description": "Business and professional"},
    {"id": "casual", "name": "Casual", "description": "Friendly and relaxed"},
    {"id": "technical", "name": "Technical", "description": "Detailed and precise"},
    {"id": "storytelling", "name": "Storytelling", "description": "Narrative-driven"},
]


def get_model_by_id(model_id: str):
    """Get model configuration by ID"""
    for model in AVAILABLE_MODELS:
        if model["id"] == model_id:
            return model
    return None


def get_theme_by_id(theme_id: str):
    """Get theme configuration by ID"""
    for theme in AVAILABLE_THEMES:
        if theme["id"] == theme_id:
            return theme
    return None


def get_style_by_id(style_id: str):
    """Get style configuration by ID"""
    for style in AVAILABLE_STYLES:
        if style["id"] == style_id:
            return style
    return None
