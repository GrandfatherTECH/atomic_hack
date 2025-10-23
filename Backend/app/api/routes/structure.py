import json
import os
from pathlib import Path
from typing import Optional, Dict, Any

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
        # Validate model - simplified to prevent blocking
        model = request.model
        if not model:
            model = DEFAULT_MODEL
            logger.info(f"No model specified, using default: {model}")
        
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
      "content": ["Пункт 1", "Пункт 2", "Пункт 3"],
      "template": 1,
      "attachment_type": "none"
    }}
  ]
}}

ДОСТУПНЫЕ ТИПЫ СЛАЙДОВ (layout):
1. "title_bullets" - Заголовок + список пунктов (3-5 пунктов, каждый до 100 символов)
2. "two_column" - Две колонки текста (по 3-4 пункта в каждой)
3. "diagram" - Диаграмма/схема (используй когда нужно показать процесс, иерархию, связи)
4. "chart" - График/диаграмма с данными (используй когда есть числовые данные, статистика)

ШАБЛОНЫ СЛАЙДОВ (template):
1. Шаблон 1 - Для титульных страниц, вводных слайдов
3. Шаблон 3 - Для текстовой информации с графикой (по умолчанию)
5. Шаблон 5 - Для структурированного контента, таблиц, списков

ТИПЫ ПРИЛОЖЕНИЙ (attachment_type):
- "none" - Слайд без картинок, диаграмм и графиков (только текст)
- "image" - Слайд с картинкой или фотографией
- "chart" - Слайд с графиком, диаграммой или визуализацией данных

ПРАВИЛА:
- Создавай от 5 до 10 слайдов
- Первый слайд должен быть титульным (title_bullets с кратким введением, template=1, attachment_type="none")
- Последний слайд должен содержать выводы или призыв к действию
- Используй разнообразие типов слайдов (не делай все слайды одного типа)
- Каждый пункт content должен быть информативным и законченным
- Для chart и diagram добавляй в content описание того, что должно быть показано
- Все тексты должны быть на том же языке, что и исходный контент
- ОБЯЗАТЕЛЬНО указывай template (1, 3 или 5) и attachment_type ("none", "image" или "chart") для каждого слайда
- Для слайдов с layout="chart" или layout="diagram" используй attachment_type="chart"
- Для слайдов с изображениями используй attachment_type="image"
- Для текстовых слайдов используй attachment_type="none"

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
      "template": 1,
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
      "template": 5,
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
      "template": 3,
      "attachment_type": "chart",
      "chart_dataset": {
        "month": ["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
        "sales": [120, 150, 180, 160, 200, 240]
      }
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
      "template": 3,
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
      "template": 3,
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
      "template": 3,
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

Верни ТОЛЬКО JSON структуру презентации по формату из system prompt. Не добавляй никакого текста до или после JSON.

Важная заметка: chart_dataset будет использован в билиотеке для питона Seaborn, так что создавай соответствующие датасеты.
Датасеты и сами чарты в принципе должны быть ТОЛЬКО на слайдах, помеченных "attachment_type": "chart". Необходимо создать ХОТЯ БЫ ОДИН такой слайд.
ВНИМАНИЕ! Первая строка датасета всегда заголовочная, то есть содержит строки. Следующая содержит значения, и всегда имеет числа. ЭТО КРИТИЧЕСКИ ВАЖНО ДЛЯ РАБОТЫ ПРОГРАММЫ!!!
"""
        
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
        
        # Parse the JSON response - more tolerant handling
        try:
            structure_data = json.loads(structure_json_str)
            if not isinstance(structure_data, dict):
                raise ValueError("Response is not a dictionary")
        except (json.JSONDecodeError, ValueError) as je:
            logger.error(f"Invalid JSON response: {str(je)}")
            # Return a basic valid structure instead of failing
            structure_data = {
                "title": "Presentation",
                "metadata": {
                    "theme": theme_desc,
                    "style": style_desc,
                    "model": model,
                    "total_slides": 1
                },
                "slides": [{
                    "id": "slide-1",
                    "title": "Introduction",
                    "layout": "title_bullets",
                    "content": ["Content will be generated"],
                    "template": 1,
                    "attachment_type": "none"
                }]
            }
        
        # Add metadata - simplified
        structure_data["metadata"] = {
            "theme": theme_desc,
            "style": style_desc,
            "model": model,
            "prompt": user_input
        }
        
        # Ensure project directory exists and save
        project_slides_dir = Path("data") / "projects" / project_id / "slides"
        project_slides_dir.mkdir(parents=True, exist_ok=True)
        
        drafts_path = project_slides_dir / "drafts.json"
        with open(drafts_path, "w", encoding="utf-8") as f:
            json.dump(structure_data, f, ensure_ascii=False, indent=2)
            
        return structure_data
        
    except Exception as e:
        logger.error(f"Error in structure generation: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
