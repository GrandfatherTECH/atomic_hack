"""Worker для генерации презентационных слайдов на основе структуры."""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from app.core.logger import setup_logger
from app.services.viberouter import call_viberouter_with_fallback
from app.core.task_queue import task_queue
from app.core.config import Config

logger = setup_logger(__name__)


def update_generation_status(task_id: str, status: str, progress: float, message: str):
    """Обновить статус генерации презентации"""
    try:
        redis_conn = task_queue.get_redis_connection()
        status_data = {
            "task_id": task_id,
            "status": status,
            "stage": "slide_generation",
            "progress": progress,
            "message": message,
            "updated_at": datetime.utcnow().isoformat()
        }
        redis_conn.setex(
            f"task:{task_id}",
            3600,  # TTL 1 час
            json.dumps(status_data)
        )
        logger.info(f"Task {task_id}: {message} ({progress*100:.1f}%)")
    except Exception as e:
        logger.error(f"Failed to update generation status: {str(e)}")


# REMOVED: get_relevant_context - no longer needed
# Content is now taken directly from the structure, not from OpenSearch
# OpenSearch was already used during structure generation

CODE_BLOCK_PATTERN = re.compile(r"```(?:html)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)

SLIDE_NUMBER_STYLE = """
<style>
.ai-slide-footer {
    position: fixed;
    right: 56px;
    bottom: 48px;
    padding: 10px 22px;
    border-radius: 999px;
    font-family: 'Montserrat', 'Arial', sans-serif;
    font-size: 24px;
    font-weight: 600;
    letter-spacing: 0.08em;
    color: #f8fafc;
    background: rgba(15, 23, 42, 0.6);
    backdrop-filter: blur(6px);
    box-shadow: 0 18px 40px rgba(15, 23, 42, 0.28);
}

.ai-slide-footer span {
    display: inline-block;
    min-width: 48px;
    text-align: center;
}
</style>
"""

FOOTER_STYLE_PATTERN = re.compile(
    r"<style\b[^>]*>.*?\.ai-slide-footer\s*\{.*?</style>",
    re.IGNORECASE | re.DOTALL,
)

FOOTER_BLOCK_PATTERN = re.compile(
    r"<div\b[^>]*class\s*=\s*['\"]?[^>'\"]*ai-slide-footer[^>'\"]*['\"]?[^>]*>.*?</div>",
    re.IGNORECASE | re.DOTALL,
)


def extract_html_from_response(response: str) -> str:
    """Return cleaned HTML from LLM response, removing code blocks if present."""

    if not response:
        return ""

    match = CODE_BLOCK_PATTERN.search(response)
    if match:
        return match.group(1).strip()

    return response.strip()


def inject_slide_number(html: str, slide_number: int) -> str:
    """Append a styled footer with slide number, deduplicating prior inserts."""

    if not html:
        return html

    # Remove any legacy footers so JSON doesn't accumulate duplicates
    html = FOOTER_STYLE_PATTERN.sub("", html)
    html = FOOTER_BLOCK_PATTERN.sub("", html)

    if "</head>" in html:
        html = html.replace("</head>", f"{SLIDE_NUMBER_STYLE}</head>", 1)
    else:
        html = SLIDE_NUMBER_STYLE + html

    footer_markup = (
        "<div class=\"ai-slide-footer\">"
        f"<span>{slide_number}</span>"
        "</div>"
    )

    if "</body>" in html:
        html = html.replace("</body>", f"{footer_markup}</body>", 1)
    elif "</html>" in html:
        html = html.replace("</html>", f"{footer_markup}</html>", 1)
    else:
        html += footer_markup

    return html


def load_template(template_id: int) -> str:
    """
    Загружает HTML-шаблон слайда
    
    Args:
        template_id: ID шаблона (1, 3, 5...)
    
    Returns:
        HTML content of the template
    """
    template_path = Path("app/templates/slides") / f"template-{template_id}.html"
    
    if not template_path.exists():
        logger.warning(f"Template {template_id} not found, using default template-3.html")
        template_path = Path("app/templates/slides") / "template-3.html"
        
        # If template-3 also doesn't exist, try template-1
        if not template_path.exists():
            logger.warning(f"Template 3 not found, trying template-1.html")
            template_path = Path("app/templates/slides") / "template-1.html"
            
            # If nothing exists, raise error
            if not template_path.exists():
                raise FileNotFoundError(f"No templates found in app/templates/slides/")
    
    with open(template_path, "r", encoding="utf-8") as f:
        return f.read()


def generate_slide_html(
    template_html: str,
    slide_data: Dict[str, Any],
    generated_content: Dict[str, Any],
    model: str,
) -> str:
    """Generate final HTML for a slide by asking the LLM to fill the template."""

    layout = slide_data.get("layout", "title_bullets")
    attachment = slide_data.get("attachment_type", "none")
    slide_title = generated_content.get("title") or slide_data.get("title", "")

    system_prompt = """Ты — арт-директор по презентациям. Тебе передан готовый HTML-шаблон с позиционированием и стилями. Заполни его насыщенным текстом из структуры проекта.

КРИТИЧЕСКИ ВАЖНО:
1. Верни ТОЛЬКО HTML код в блоке ```html
2. Сохрани все существующие теги, атрибуты, CSS классы и inline-стили
3. Не меняй размеры и позиционирование элементов, не добавляй новые абсолютные блоки
4. Замени плейсхолдеры на содержательные тексты, используй язык исходных данных
5. Списки <li> дублируй по количеству пунктов, не добавляй пустые элементы

Дополнительно:
- Формируй блоки с 2-3 предложениями по 18-30 слов, добавляй факты, цифры и выводы
- Используй переносы строк <br/> внутри блоков, если текст не помещается, но избегай визуального переполнения
- Избегай повторов и общих фраз, добавляй конкретные факты из данных
- Если требуется вложить изображение или диаграмму, добавь placeholder div с data-type
"""

    user_prompt = (
        "ШАБЛОН:\n```html\n"
        f"{template_html}\n```\n\n"
        "ДАННЫЕ:\n"
        f"Название слайда: {slide_title}\n"
        f"Тип компоновки: {layout}\n"
        f"Тип вложения: {attachment}\n\n"
        f"{json.dumps(generated_content, ensure_ascii=False, indent=2)}\n\n"
        "Верни единственный ```html блок с готовой разметкой без комментариев."
    )

    try:
        logger.info(f"Generating HTML for slide using model {model}")
        response = call_viberouter_with_fallback(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temp=0.2,
            max_tokens=7500,
            use_fallback=True
        )

        if not response or len(response.strip()) == 0:
            logger.warning("Received empty response from API, using template as fallback")
            return template_html

        filled_html = extract_html_from_response(response)
        if not filled_html:
            logger.warning("LLM response did not contain HTML, using template as fallback")
            return template_html

        # Проверяем, что получили валидный HTML
        if not any(marker in filled_html for marker in ["<html", "<div", "<body", "<!DOCTYPE"]):
            logger.warning("Response doesn't look like HTML, using template as fallback")
            logger.debug(f"Invalid HTML response (first 300 chars): {filled_html[:300]}")
            return template_html

        logger.info("Successfully generated HTML slide")
        return filled_html
    
    except Exception as e:
        logger.error(f"Error generating slide HTML: {str(e)}")
        # Возвращаем шаблон без изменений как fallback
        return template_html


def generate_slide_content(
    slide_data: Dict[str, Any],
    model: str
) -> Dict[str, Any]:
    """
    Генерировать контент для слайда на основе данных из структуры
    
    Контекст уже включен в content поле при генерации структуры,
    поэтому не нужно делать повторный lookup в OpenSearch
    
    Args:
        slide_data: Данные о слайде из структуры (title, layout, content)
        model: Модель для генерации
    
    Returns:
        Словарь с сгенерированным контентом
    """
    layout_type = slide_data.get("layout", "title_bullets")
    slide_title = slide_data.get("title", "")
    content_plan = slide_data.get("content", [])
    
    # Контент для промпта берем из структуры
    # Это уже релевантная информация, отобранная при генерации структуры
    context_from_structure = "\n".join(content_plan) if isinstance(content_plan, list) else str(content_plan)
    
    # Создаем промпт в зависимости от типа слайда
    system_prompt = f"""Ты - эксперт по созданию контента для презентационных слайдов.

КРИТИЧЕСКИ ВАЖНО: 
1. Верни ТОЛЬКО валидный JSON
2. Оберни JSON в кодовый блок ```json
3. НЕ ДОБАВЛЯЙ рассуждения, пояснения или другой текст
4. СТРОГО следуй формату ниже

ФОРМАТ ОТВЕТА ДЛЯ ТИПА "{layout_type}":

```json
"""

    # Добавляем специфичные форматы для разных типов слайдов
    if layout_type == "title_bullets":
        system_prompt += """{
  "title": "Заголовок слайда",
  "bullets": [
    "Развернутый тезис с ключевой мыслью и уточняющим фактом (до 220 символов)",
    "Второй тезис с дополнительными деталями и цифрами",
    "Третий тезис с конкретным выводом"
  ]
}
```"""
    elif layout_type == "two_column":
        system_prompt += """{
  "title": "Заголовок слайда",
  "left_column": {
    "header": "Заголовок левой колонки",
    "items": [
      "Детальный тезис с фактами и пояснениями",
      "Еще один насыщенный пункт с выводами",
      "Итоговый тезис с конкретикой"
    ]
  },
  "right_column": {
    "header": "Заголовок правой колонки",
    "items": [
      "Детальный тезис с фактами и пояснениями",
      "Еще один насыщенный пункт с выводами",
      "Итоговый тезис с конкретикой"
    ]
  }
}
```"""
    elif layout_type == "diagram":
        system_prompt += """{
  "title": "Заголовок диаграммы",
  "diagram_type": "flowchart",
  "nodes": [
    {"id": "1", "label": "Начало процесса: подробное описание шага"},
    {"id": "2", "label": "Второй этап с ключевыми действиями"},
    {"id": "3", "label": "Результат с измеримым эффектом"}
  ],
  "connections": [
    {"from": "1", "to": "2"},
    {"from": "2", "to": "3"}
  ]
}
```"""
    elif layout_type == "chart":
        system_prompt += """{
  "title": "Заголовок графика",
  "chart_type": "bar",
  "data": [
    {"label": "Категория 1", "value": 45, "comment": "Пояснение с фактором роста"},
    {"label": "Категория 2", "value": 30, "comment": "Причина изменения показателя"},
    {"label": "Категория 3", "value": 25, "comment": "Ожидаемый результат"}
  ],
  "unit": "процентов"
}
```"""
    else:
        # Дефолтный формат
        system_prompt += """{
  "title": "Заголовок слайда",
  "content": [
    "Развернутый абзац с ключевыми фактами",
    "Дополнительная деталь с цифрами или примерами"
  ]
}
```"""

    system_prompt += """

ПРАВИЛА:
- Извлекай информацию ТОЛЬКО из предоставленного контекста
- Пиши развернутыми блоками: минимум 2 предложения или 20-32 слова в каждом пункте
- Используй профессиональный язык
- Все тексты на том же языке, что и контекст
- Каждый пункт делай конкретным, добавляй цифры, факты и выводы, избегай общих формулировок
- Сохраняй порядок идей из контента структуры
- ВЕРНИ ТОЛЬКО JSON В КОДОВОМ БЛОКЕ, без рассуждений"""

    user_prompt = f"""ЗАГОЛОВОК: {slide_title}
ТИП: {layout_type}

КОНТЕКСТ:
{context_from_structure}

Верни ```json блок с данными."""

    try:
        logger.info(f"Generating content for slide '{slide_title}' (type: {layout_type}) using model {model}")
        content_str = call_viberouter_with_fallback(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temp=0.3,
            max_tokens=4500,
            use_fallback=True
        )
        
        if not content_str or len(content_str.strip()) == 0:
            logger.warning("Received empty response from API, using fallback content")
            return {
                "title": slide_title,
                "content": content_plan if isinstance(content_plan, list) else [str(content_plan)]
            }
        
        # Очищаем и парсим - функция extract_from_code_blocks уже применена в viberouter
        content_str = content_str.strip()
        logger.debug(f"Content to parse (first 200 chars): {content_str[:200]}")
        
        # Парсим JSON
        content_json = json.loads(content_str)
        logger.info(f"Successfully generated and parsed content JSON for slide '{slide_title}'")
        return content_json
    
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing JSON for slide content: {str(e)}")
        logger.debug(f"Failed to parse content: {content_str[:500] if 'content_str' in locals() else 'No content'}")
        # Fallback контент
        return {
            "title": slide_title,
            "content": content_plan if isinstance(content_plan, list) else [str(content_plan)]
        }
    except Exception as e:
        logger.error(f"Error generating slide content: {str(e)}")
        # Fallback контент
        return {
            "title": slide_title,
            "content": content_plan if isinstance(content_plan, list) else [str(content_plan)]
        }


def generate_presentation_slides(project_id: str):
    """
    Главная функция для генерации всех слайдов презентации
    
    Args:
        project_id: ID проекта
    """
    # Получаем task_id из контекста RQ
    from rq import get_current_job
    job = get_current_job()
    task_id = job.id if job else "unknown"
    
    try:
        update_generation_status(task_id, "running", 0.0, "Начинаем генерацию презентации")
        
        # 1. Загружаем структуру презентации
        drafts_path = Config.PROJECTS_DIR / project_id / "slides" / "drafts.json"
        if not drafts_path.exists():
            raise FileNotFoundError("Structure not found. Generate structure first.")
        
        with open(drafts_path, "r", encoding="utf-8") as f:
            structure = json.load(f)
        
        slides = structure.get("slides", [])
        if not slides:
            raise ValueError("No slides found in structure")
        
        # 2. Получаем модель из metadata структуры (приоритет) или настроек проекта
        model = structure.get("metadata", {}).get("model")
        
        # Define project_meta_path - will be needed later for status updates
        project_meta_path = Config.PROJECTS_DIR / project_id / "meta.json"
        
        if not model:
            # Fallback: пытаемся получить из настроек проекта
            if project_meta_path.exists():
                with open(project_meta_path, "r", encoding="utf-8") as f:
                    project_meta = json.load(f)
                    model = project_meta.get("settings", {}).get("model")
        
        # Если модель все еще не найдена, используем дефолтную
        if not model:
            model = "qwen2.5-coder-32b-instruct"
        
        logger.info(f"Generating presentation for project {project_id} using model {model}")
        
        # 3. Создаем директорию для слайдов
        slides_dir = Config.PROJECTS_DIR / project_id / "slides"
        slides_dir.mkdir(parents=True, exist_ok=True)
        
        # 4. Генерируем каждый слайд по очереди
        total_slides = len(slides)
        
        for idx, slide_data in enumerate(slides):
            slide_id = slide_data.get("id", f"slide-{idx+1}")
            slide_title = slide_data.get("title", f"Slide {idx+1}")
            
            update_generation_status(
                task_id,
                "running",
                idx / total_slides,
                f"Генерируем слайд {idx+1}/{total_slides}: {slide_title}"
            )
            
            # Создаем директорию для слайда
            slide_dir = slides_dir / slide_id
            slide_dir.mkdir(exist_ok=True)
            
            # Генерируем контент слайда напрямую из данных структуры
            # Контекст уже включен в структуру при её генерации
            generated_content = generate_slide_content(
                slide_data,
                model
            )
            
            # Загружаем шаблон
            template_id = slide_data.get("template", 3)
            template_html = load_template(template_id)
            
            # Генерируем финальный HTML
            final_html = generate_slide_html(
                template_html,
                slide_data,
                generated_content,
                model
            )

            final_html = inject_slide_number(final_html, idx + 1)

            # Сохраняем слайд
            slide_file = slide_dir / "slide.json"
            slide_content = {
                "slide_id": slide_id,
                "order": idx + 1,
                "title": slide_title,
                "layout": slide_data.get("layout", "title_bullets"),
                "template": template_id,
                "attachment_type": slide_data.get("attachment_type", "none"),
                "generated_content": generated_content,
                "html": final_html,
                "status": "generated",
                "generated_at": datetime.utcnow().isoformat()
            }
            
            with open(slide_file, "w", encoding="utf-8") as f:
                json.dump(slide_content, f, ensure_ascii=False, indent=2)
            
            logger.info(f"Generated slide {slide_id} ({idx+1}/{total_slides})")
        
        # 5. Завершаем генерацию
        update_generation_status(
            task_id,
            "completed",
            1.0,
            f"Презентация сгенерирована успешно! Всего слайдов: {total_slides}"
        )
        
        # Обновляем статус проекта
        if project_meta_path.exists():
            with open(project_meta_path, "r", encoding="utf-8") as f:
                project_meta = json.load(f)
            
            project_meta["status"] = "slides_generated"
            project_meta["current_task_id"] = None
            
            with open(project_meta_path, "w", encoding="utf-8") as f:
                json.dump(project_meta, f, ensure_ascii=False, default=str)
        
        return {
            "status": "success",
            "slides_generated": total_slides
        }
    
    except Exception as e:
        error_msg = f"Error generating presentation: {str(e)}"
        logger.error(error_msg)
        update_generation_status(task_id, "failed", 0.0, error_msg)
        raise

