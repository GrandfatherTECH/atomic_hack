import json
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel

from app.core.opensearch_client import opensearch_client
from app.services.viberouter import call_viberouter
from app.core.ai_models import (
    AVAILABLE_MODELS,
    AVAILABLE_THEMES,
    AVAILABLE_STYLES,
    DEFAULT_MODEL,
    get_model_by_id,
)

router = APIRouter(tags=["Structure"])


class StructureGenerationRequest(BaseModel):
    """Request model for structure generation"""
    prompt: Optional[str] = None
    theme: Optional[str] = "professional"
    style: Optional[str] = "formal"
    model: Optional[str] = DEFAULT_MODEL


def extract_json_object(text: str) -> Optional[str]:
    """Extract the first balanced JSON object from raw model output."""

    if not text:
        return None

    in_string = False
    escape_next = False
    depth = 0
    start_idx: Optional[int] = None

    for idx, char in enumerate(text):
        if escape_next:
            escape_next = False
            continue

        if char == "\\":
            escape_next = True
            continue

        if char == '"':
            in_string = not in_string
            continue

        if in_string:
            continue

        if char == "{":
            if depth == 0:
                start_idx = idx
            depth += 1
        elif char == "}" and depth > 0:
            depth -= 1
            if depth == 0 and start_idx is not None:
                return text[start_idx: idx + 1]

    return None


def load_json_with_recovery(payload: str) -> dict:
    """Parse JSON, attempting to trim stray characters if needed."""

    text = (payload or "").strip()
    if not text:
        raise json.JSONDecodeError("Empty JSON payload", text, 0)

    try:
        return json.loads(text)
    except json.JSONDecodeError as first_error:
        candidate = extract_json_object(text)
        if candidate and candidate != text:
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass
        raise first_error


@router.post("/{project_id}/structure")
async def generate_structure(project_id: str):
    return {"message": f"Generate structure for project {project_id}"}


@router.get("/{project_id}/structure")
async def get_structure(project_id: str):
    """Get the current structure for a project"""
    from app.core.logger import setup_logger
    logger = setup_logger(__name__)
    
    try:
        logger.info(f"Getting structure for project: {project_id}")
        drafts_path = Path("data") / "projects" / project_id / "slides" / "drafts.json"
        logger.info(f"Looking for structure at: {drafts_path}")
        logger.info(f"File exists: {drafts_path.exists()}")
        
        if not drafts_path.exists():
            logger.warning(f"Structure not found at {drafts_path}")
            # List directory contents for debugging
            parent_dir = drafts_path.parent
            if parent_dir.exists():
                files = list(parent_dir.iterdir())
                logger.info(f"Files in {parent_dir}: {files}")
            else:
                logger.warning(f"Parent directory {parent_dir} does not exist")
            raise HTTPException(status_code=404, detail="Structure not found")
        
        logger.info(f"Reading structure from {drafts_path}")
        with open(drafts_path, "r", encoding="utf-8") as f:
            structure_data = json.load(f)
        
        logger.info(f"Successfully loaded structure with {len(structure_data.get('slides', []))} slides")
        return structure_data
    except HTTPException:
        # Re-raise HTTP exceptions (like 404) as is
        raise
    except FileNotFoundError:
        logger.error(f"FileNotFoundError for project {project_id}")
        raise HTTPException(status_code=404, detail="Structure not found")
    except Exception as e:
        logger.error(f"Error loading structure for project {project_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error loading structure: {str(e)}")


@router.put("/{project_id}/structure")
async def update_structure(project_id: str, structure_data: dict = Body(...)):
    """Update the structure for a project"""
    from app.core.logger import setup_logger
    logger = setup_logger(__name__)
    
    try:
        logger.info(f"Updating structure for project: {project_id}")
        logger.info(f"Received structure_data type: {type(structure_data)}")
        logger.info(f"Structure data keys: {structure_data.keys() if isinstance(structure_data, dict) else 'Not a dict'}")
        
        if not isinstance(structure_data, dict):
            logger.error(f"Invalid structure_data type: expected dict, got {type(structure_data)}")
            raise HTTPException(status_code=400, detail="Structure data must be a dictionary")
        
        project_slides_dir = Path("data") / "projects" / project_id / "slides"
        logger.info(f"Creating directory: {project_slides_dir}")
        project_slides_dir.mkdir(parents=True, exist_ok=True)
        
        drafts_path = project_slides_dir / "drafts.json"
        logger.info(f"Writing structure to: {drafts_path}")
        
        with open(drafts_path, "w", encoding="utf-8") as f:
            json.dump(structure_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Structure successfully updated for project {project_id}")
        return structure_data
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating structure for project {project_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error updating structure: {str(e)}")


@router.get("/{project_id}/sections")
async def get_sections(project_id: str):
    return {"message": f"Get sections in project {project_id}"}


@router.post("/{project_id}/structure/generate")
async def generate_presentation_structure(
    project_id: str,
    request: StructureGenerationRequest = Body(...)
):
    """Generate logical presentation structure based on project content and user preferences"""
    from app.core.logger import setup_logger
    logger = setup_logger(__name__)
    
    try:
        # Validate model
        model = request.model or DEFAULT_MODEL
        model_config = get_model_by_id(model)
        if not model_config:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid model: {model}. Available models: {[m['id'] for m in AVAILABLE_MODELS]}"
            )
        
        # Step 1: Get summary from OpenSearch (top 10 chunks)
        search_body = {
            "query": {
                "term": {
                    "project_id": project_id
                }
            },
            "size": 10,
            "sort": [{"_score": {"order": "desc"}}]
        }
        
        logger.info(f"Searching for chunks with project_id: {project_id}")
        search_result = opensearch_client.search("chunks", search_body)
        logger.info(f"Search result: {search_result}")
        
        # Check if search result is valid
        if not search_result or "hits" not in search_result:
            logger.error(f"Invalid search result: {search_result}")
            raise HTTPException(
                status_code=500,
                detail="Invalid response from search engine"
            )
        
        top_chunks = []
        hits = search_result.get("hits", {}).get("hits", [])
        logger.info(f"Found {len(hits)} hits")
        
        for hit in hits:
            source = hit.get("_source")
            if source and "content" in source:
                top_chunks.append(source["content"])
                logger.info(f"Added chunk with content length: {len(source['content'])}")
        
        if not top_chunks:
            logger.warning(f"No chunks found for project {project_id}")
            raise HTTPException(
                status_code=400,
                detail="No indexed content found. Please upload documents and complete indexing before generating structure."
            )
        
        # Create a summary from top chunks
        summary = " ".join(top_chunks[:10])  # Use up to 10 top chunks
        
        # Step 2: Build enhanced prompts with user preferences
        theme_desc = request.theme or "professional"
        style_desc = request.style or "formal"
        user_input = request.prompt or "Создай презентацию на основе предоставленного контента"
        
        system_prompt = f"""Ты - эксперт по созданию структур презентаций. Твоя задача - создать логичную, хорошо структурированную презентацию на основе предоставленного контента.

ВАЖНО: Ты ДОЛЖЕН вернуть ТОЛЬКО валидный JSON без markdown разметки, без комментариев, без дополнительного текста. Начинай ответ сразу с {{ и заканчивай }}.

ФОРМАТ ВЫВОДА:
{{
  "title": "Краткое название презентации (максимум 60 символов)",
  "metadata": {{
    "theme": "{theme_desc}",
    "style": "{style_desc}",
    "total_slides": 5
  }},
  "slides": [
    {{
      "id": "slide-1",
      "title": "Заголовок слайда",
      "layout": "title_bullets",
      "content": ["Подробный пункт 1 из двух-трех предложений", "Подробный пункт 2", "Подробный пункт 3"],
      "attachment_type": "none"
    }}
  ]
}}

ДОСТУПНЫЕ ТИПЫ СЛАЙДОВ (layout):
1. "title_bullets" - Заголовок + список пунктов (3-5 пунктов, каждый минимум 2-3 предложения и 180-240 символов с конкретными цифрами)
2. "two_column" - Две колонки текста (по 3-4 пункта в каждой, каждый пункт минимум 2 предложения и обязательные факты/метрики)
3. "diagram" - Диаграмма/схема (для описания процесса; каждый шаг опиши двумя предложениями с ответственными и результатом)
4. "chart" - График/диаграмма с данными (каждый пункт содержит value и пояснение из 2 предложений с числовыми ссылками)

ТИПЫ ПРИЛОЖЕНИЙ (attachment_type):
- "none" - Слайд без картинок, диаграмм и графиков (только текст)
- "image" - Слайд с картинкой или фотографией
- "chart" - Слайд с графиком, диаграммой или визуализацией данных

ПРАВИЛА:
- Создавай от 5 до 10 слайдов
- Первый слайд должен быть титульным (layout="title_bullets" с кратким введением, attachment_type="none")
- Последний слайд должен содержать выводы или призыв к действию
- Используй разнообразие типов слайдов (не делай все слайды одного типа)
- Каждый пункт content должен содержать минимум 2 предложения с конкретными цифрами, результатами или примерами
- Для chart и diagram добавляй в content описание того, что должно быть показано и как интерпретировать данные
- Все тексты должны быть на том же языке, что и исходный контент
- ОБЯЗАТЕЛЬНО указывай attachment_type ("none", "image" или "chart") для каждого слайда
- Для слайдов с layout="chart" или layout="diagram" используй attachment_type="chart"
- Для слайдов с изображениями используй attachment_type="image"
- Для текстовых слайдов используй attachment_type="none"
- Для diagram перечисляй шаги процесса или элементы системы в порядке выполнения

ПРИМЕР ПРАВИЛЬНОГО ВЫВОДА:
{{
  "title": "Обзор технологий веб-разработки",
  "metadata": {{
    "theme": "professional",
    "style": "formal",
    "total_slides": 6
  }},
  "slides": [
    {{
      "id": "slide-1",
      "title": "Введение в современную веб-разработку",
      "layout": "title_bullets",
      "content": [
        "Обзор ключевых технологий и подходов",
        "Тренды 2025 года в индустрии",
        "Практическое применение инструментов"
      ],
      "attachment_type": "none"
    }},
    {{
      "id": "slide-2",
      "title": "Frontend технологии",
      "layout": "two_column",
      "content": [
        "React - популярная библиотека для UI",
        "Vue.js - прогрессивный фреймворк",
        "Angular - полноценная платформа",
        "Svelte - компилируемый фреймворк",
        "Next.js - React метафреймворк",
        "TypeScript - типизированный JavaScript"
      ],
      "attachment_type": "none"
    }},
    {{
      "id": "slide-3",
      "title": "Процесс разработки",
      "layout": "diagram",
      "content": [
        "Планирование и анализ требований",
        "Дизайн и прототипирование интерфейса",
        "Разработка и тестирование компонентов",
        "Деплой и мониторинг приложения"
      ],
      "attachment_type": "chart"
    }},
    {{
      "id": "slide-4",
      "title": "Статистика использования фреймворков",
      "layout": "chart",
      "content": [
        "React: 42% разработчиков",
        "Vue.js: 18% разработчиков",
        "Angular: 15% разработчиков",
        "Другие: 25% разработчиков"
      ],
      "attachment_type": "chart"
    }},
    {{
      "id": "slide-5",
      "title": "Лучшие практики",
      "layout": "title_bullets",
      "content": [
        "Использование компонентного подхода",
        "Применение систем контроля версий",
        "Автоматизированное тестирование кода",
        "Непрерывная интеграция и доставка"
      ],
      "attachment_type": "none"
    }},
    {{
      "id": "slide-6",
      "title": "Заключение",
      "layout": "title_bullets",
      "content": [
        "Выбор технологий зависит от задач проекта",
        "Важно следить за трендами индустрии",
        "Постоянное обучение - ключ к успеху"
      ],
      "attachment_type": "none"
    }}
  ]
}}

Тема презентации: {theme_desc}
Стиль изложения: {style_desc}"""
        
        user_prompt = f"""Проанализируй следующий контент и создай структуру презентации.

ЗАПРОС ПОЛЬЗОВАТЕЛЯ: {user_input}

КОНТЕНТ ДЛЯ АНАЛИЗА:
{summary[:3000]}

Верни ТОЛЬКО JSON структуру презентации по формату из system prompt. Не добавляй никакого текста до или после JSON."""
        
        # Step 3: Call viberouter for structure generation
        logger.info(f"Calling viberouter with model: {model}")
        logger.info(f"System prompt length: {len(system_prompt)}")
        logger.info(f"User prompt length: {len(user_prompt)}")
        
        try:
            structure_json_str = call_viberouter(
                model=model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temp=0.7,
                max_tokens=2048
            )
            logger.info(f"Received response from viberouter, length: {len(structure_json_str)}")
        except ValueError as e:
            # Handle specific API response errors
            error_msg = str(e)
            logger.error(f"Viberouter API error: {error_msg}")
            if "Empty choices array" in error_msg:
                raise HTTPException(
                    status_code=500,
                    detail="AI model returned an empty response. This might be due to insufficient content or model availability issues. Please try again or check if documents are properly indexed."
                )
            raise HTTPException(
                status_code=500,
                detail=f"AI model error: {error_msg}"
            )
        except Exception as e:
            logger.error(f"Viberouter call failed: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate structure: {str(e)}"
            )
        
        # Clean up response (remove markdown code blocks if present)
        structure_json_str = structure_json_str.strip()
        if structure_json_str.startswith("```json"):
            structure_json_str = structure_json_str[7:]
        if structure_json_str.startswith("```"):
            structure_json_str = structure_json_str[3:]
        if structure_json_str.endswith("```"):
            structure_json_str = structure_json_str[:-3]
        structure_json_str = structure_json_str.strip()
        
        # Parse the JSON response
        try:
            structure_data = load_json_with_recovery(structure_json_str)
        except json.JSONDecodeError as je:
            raise HTTPException(
                status_code=500,
                detail=f"Invalid JSON response from LLM: {str(je)}"
            )
        
        # Validate structure format
        if "slides" not in structure_data:
            raise HTTPException(
                status_code=500, 
                detail="Invalid structure format: missing 'slides' key"
            )
        
        # Add metadata
        structure_data["metadata"] = {
            "theme": theme_desc,
            "style": style_desc,
            "model": model,
            "prompt": user_input,
        }
        
        # Step 4: Save result to /data/projects/{id}/slides/drafts.json
        project_slides_dir = Path("data") / "projects" / project_id / "slides"
        project_slides_dir.mkdir(parents=True, exist_ok=True)
        
        drafts_path = project_slides_dir / "drafts.json"
        with open(drafts_path, "w", encoding="utf-8") as f:
            json.dump(structure_data, f, ensure_ascii=False, indent=2)
        
        return structure_data
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating presentation structure: {str(e)}")
