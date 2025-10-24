"""Worker для генерации презентационных слайдов на основе структуры."""

import base64
import json
import re
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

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

VISUAL_SLOT_PATTERN = re.compile(
    r"(<div\b[^>]*data-visual-slot[^>]*>)(.*?)(</div>)",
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


def _coerce_float(value: Any) -> Optional[float]:
    """Convert incoming value to float if possible."""

    if isinstance(value, (int, float)):
        return float(value)

    if isinstance(value, str):
        cleaned = value.strip().replace(" ", "").replace(",", ".")
        try:
            return float(cleaned)
        except ValueError:
            return None

    return None


def _format_value(value: Optional[float], unit: Optional[str]) -> str:
    """Format numeric value with optional unit for display."""

    if value is None:
        return ""

    if abs(value - round(value)) < 1e-6:
        value_str = f"{int(round(value))}"
    else:
        value_str = f"{value:.1f}".rstrip("0").rstrip(".")

    if unit:
        return f"{value_str} {escape(str(unit))}"
    return value_str


def inject_visual_component(html: str, visual_markup: str) -> str:
    """Inject generated visual markup into the slide template."""

    if not html or not visual_markup:
        return html

    match = VISUAL_SLOT_PATTERN.search(html)
    if match:
        start, end = match.span(2)
        return html[:start] + visual_markup + html[end:]

    if "</body>" in html:
        return html.replace("</body>", f"{visual_markup}</body>", 1)

    if "</html>" in html:
        return html.replace("</html>", f"{visual_markup}</html>", 1)

    return html + visual_markup


def build_chart_markup(generated_content: Dict[str, Any]) -> Optional[str]:
    """Create a simple bar chart representation from generated JSON content."""

    if not isinstance(generated_content, dict):
        return None

    chart_payload: Dict[str, Any]
    if "chart" in generated_content and isinstance(generated_content["chart"], dict):
        chart_payload = generated_content["chart"]
    else:
        chart_payload = generated_content

    data_points = chart_payload.get("data")
    if not isinstance(data_points, Iterable) or isinstance(data_points, (str, bytes)):
        return None

    processed_points = []
    for entry in data_points:
        if not isinstance(entry, dict):
            continue

        value = _coerce_float(entry.get("value"))
        if value is None:
            continue

        processed_points.append(
            {
                "label": escape(str(entry.get("label", ""))),
                "comment": escape(str(entry.get("comment", ""))) if entry.get("comment") else "",
                "value": value,
            }
        )

    if not processed_points:
        return None

    max_value = max(point["value"] for point in processed_points)
    if max_value <= 0:
        return None

    unit = chart_payload.get("unit")
    chart_title = escape(str(chart_payload.get("title", "Диаграмма")))

    bars_html = []
    for point in processed_points:
        width_pct = min(100.0, (point["value"] / max_value) * 100)
        value_str = _format_value(point["value"], unit)
        comment_block = (
            f"<p class=\"chart-bar-comment\">{point['comment']}</p>" if point["comment"] else ""
        )
        bars_html.append(
            """
            <div class=\"chart-bar\">
              <div class=\"chart-bar-header\">
                <span class=\"chart-bar-label\">{label}</span>
                <span class=\"chart-bar-value\">{value}</span>
              </div>
              <div class=\"chart-bar-track\">
                <div class=\"chart-bar-fill\" style=\"width:{width:.1f}%\"></div>
              </div>
              {comment}
            </div>
            """.format(
                label=point["label"],
                value=value_str,
                width=width_pct,
                comment=comment_block,
            )
        )

    styles = """
    <style>
    .auto-chart {display:flex;flex-direction:column;gap:24px;color:#0f172a;}
    .auto-chart .chart-title-block {display:flex;align-items:flex-end;gap:16px;justify-content:space-between;}
    .auto-chart .chart-title {font-size:32px;line-height:1.2;font-weight:700;margin:0;}
    .auto-chart .chart-bars {display:flex;flex-direction:column;gap:18px;}
    .auto-chart .chart-bar {padding:20px 24px;border-radius:18px;background:rgba(15,91,174,0.06);border:1px solid rgba(15,91,174,0.18);}
    .auto-chart .chart-bar-header {display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:12px;gap:16px;}
    .auto-chart .chart-bar-label {font-size:22px;font-weight:600;flex:1;}
    .auto-chart .chart-bar-value {font-size:22px;font-weight:600;color:#0f5bae;}
    .auto-chart .chart-bar-track {position:relative;height:14px;border-radius:999px;background:rgba(15,23,42,0.08);overflow:hidden;}
    .auto-chart .chart-bar-fill {position:absolute;top:0;left:0;bottom:0;background:linear-gradient(90deg,#0f5bae,#4f46e5);border-radius:999px;}
    .auto-chart .chart-bar-comment {margin:12px 0 0 0;font-size:18px;line-height:1.4;color:rgba(15,23,42,0.7);}
    .auto-chart .chart-unit {font-size:18px;color:rgba(15,23,42,0.6);font-weight:500;}
    </style>
    """

    header_unit = (
        f"<span class=\"chart-unit\">{escape(str(unit))}</span>" if unit else ""
    )

    return (
        f"<div class=\"auto-chart\" data-generated=\"true\">{styles}"
        f"<div class=\"chart-title-block\"><h2 class=\"chart-title\">{chart_title}</h2>{header_unit}</div>"
        f"<div class=\"chart-bars\">{''.join(bars_html)}</div>"
        "</div>"
    )


def build_diagram_markup(generated_content: Dict[str, Any]) -> Optional[str]:
    """Create a simple step diagram from generated JSON content."""

    if not isinstance(generated_content, dict):
        return None

    diagram_payload: Dict[str, Any]
    if "diagram" in generated_content and isinstance(generated_content["diagram"], dict):
        diagram_payload = generated_content["diagram"]
    else:
        diagram_payload = generated_content

    nodes = diagram_payload.get("nodes")
    if not isinstance(nodes, Iterable) or isinstance(nodes, (str, bytes)):
        return None

    processed_nodes = []
    for node in nodes:
        if not isinstance(node, dict):
            continue
        label = str(node.get("label") or node.get("title") or "").strip()
        if not label:
            continue
        processed_nodes.append(escape(label))

    if not processed_nodes:
        return None

    diagram_title = escape(str(diagram_payload.get("title", "Схема процесса")))

    steps_html = []
    for idx, label in enumerate(processed_nodes, start=1):
        steps_html.append(
            """
            <div class=\"diagram-step\" data-index=\"{idx}\">
              <div class=\"diagram-step-label\">{label}</div>
            </div>
            """.format(idx=idx, label=label)
        )

    styles = """
    <style>
    .auto-diagram {display:flex;flex-direction:column;gap:24px;color:#0f172a;}
    .auto-diagram .diagram-title {margin:0;font-size:32px;line-height:1.2;font-weight:700;}
    .auto-diagram .diagram-steps {display:flex;flex-direction:column;gap:28px;position:relative;}
    .auto-diagram .diagram-step {position:relative;padding-left:64px;min-height:72px;}
    .auto-diagram .diagram-step::before {content:attr(data-index);position:absolute;left:0;top:0;width:48px;height:48px;border-radius:16px;background:linear-gradient(135deg,#0f5bae,#38bdf8);display:flex;align-items:center;justify-content:center;font-weight:700;color:#f8fafc;font-size:22px;}
    .auto-diagram .diagram-step::after {content:'';position:absolute;left:23px;top:52px;width:2px;height:calc(100% - 52px);background:rgba(15,91,174,0.35);}
    .auto-diagram .diagram-step:last-child::after {display:none;}
    .auto-diagram .diagram-step-label {font-size:22px;line-height:1.5;font-weight:600;}
    </style>
    """

    return (
        f"<div class=\"auto-diagram\" data-generated=\"true\">{styles}"
        f"<h2 class=\"diagram-title\">{diagram_title}</h2>"
        f"<div class=\"diagram-steps\">{''.join(steps_html)}</div>"
        "</div>"
    )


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


def inject_plot_to_slide_html(html_content: str, plot_path: str) -> str:
    """Inject a plot image into the slide HTML at the visual slot.
    
    Args:
        html_content: The HTML content of the slide
        plot_path: Path to the plot image to inject
        
    Returns:
        Updated HTML with the plot image injected
    """
    try:
        # Read the plot image and encode it as base64
        with open(plot_path, "rb") as img_file:
            img_data = img_file.read()
            img_base64 = base64.b64encode(img_data).decode('utf-8')
        
        # Create the image HTML to inject
        img_html = f'<img src="data:image/png;base64,{img_base64}" alt="Generated chart" style="max-width:100%; max-height:100%; object-fit:contain;">'
        
        # Look for the visual slot in the HTML to inject the image
        # First, try to find the data-visual-slot div and replace its content
        visual_slot_pattern = re.compile(
            r"(<div\b[^>]*data-visual-slot[^>]*>)(.*?)(</div>)",
            re.IGNORECASE | re.DOTALL,
        )
        
        match = visual_slot_pattern.search(html_content)
        if match:
            # Replace content inside the visual slot
            start, end = match.span(2)
            new_html = html_content[:start] + img_html + html_content[end:]
            return new_html
        else:
            # If no visual slot found, try to inject in the slide-visual div
            slide_visual_pattern = re.compile(
                r'(<div\s+[^>]*class\s*=\s*["\'][^"\']*slide-visual[^"\']*["\'][^>]*>)(.*?)(</div>)',
                re.IGNORECASE | re.DOTALL,
            )
            
            match = slide_visual_pattern.search(html_content)
            if match:
                start, end = match.span(2)
                new_html = html_content[:start] + img_html + html_content[end:]
                return new_html
        
        # If no appropriate slot found, append to the HTML
        if "</body>" in html_content:
            return html_content.replace("</body>", f"{img_html}</body>", 1)
        
        if "</html>" in html_content:
            return html_content.replace("</html>", f"{img_html}</html>", 1)
        
        return html_content + img_html
        
    except Exception as e:
        logger.error(f"Error injecting plot to slide HTML: {str(e)}")
        return html_content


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
- Формируй блоки с 1-2 предложениями по 12-18 слов, добавляй факты, цифры и выводы
- Используй не более 3-4 пунктов в каждом списке, каждый пункт до 18-20 слов
- Следи, чтобы суммарный текст в каждом блоке помещался в выделенную область без переполнения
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

        layout_type = str(slide_data.get("layout", "")).lower()

        final_html = filled_html

        if layout_type == "chart":
            chart_markup = build_chart_markup(generated_content)
            if chart_markup:
                final_html = inject_visual_component(final_html, chart_markup)
        elif layout_type == "diagram":
            diagram_markup = build_diagram_markup(generated_content)
            if diagram_markup:
                final_html = inject_visual_component(final_html, diagram_markup)

        logger.info("Successfully generated HTML slide")
        return final_html
    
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
        
        # 5. Generate plots if chart datasets are present
        logger.info(f"Checking for chart datasets to generate plots for project {project_id}")
        plot_mapping = {}
        try:
            plot_mapping = generate_plots(project_id)
            if plot_mapping:
                logger.info(f"Generated plots for {len(plot_mapping)} slides: {list(plot_mapping.keys())}")
            else:
                logger.info(f"No chart datasets found, no plots generated for project {project_id}")
        except Exception as e:
            logger.error(f"Error generating plots for project {project_id}: {str(e)}")
            # Continue execution even if plot generation fails
        
        # 6. Inject plots into the appropriate slides if they exist
        if plot_mapping:
            logger.info(f"Injecting plots into slides: {list(plot_mapping.keys())}")
            for slide_id, plot_path in plot_mapping.items():
                slide_dir = slides_dir / slide_id
                slide_file = slide_dir / "slide.json"
                
                if slide_file.exists():
                    # Load the slide JSON
                    with open(slide_file, "r", encoding="utf-8") as f:
                        slide_data = json.load(f)
                    
                    # Inject the plot into the slide HTML
                    updated_html = inject_plot_to_slide_html(slide_data["html"], plot_path)
                    slide_data["html"] = updated_html
                    slide_data["has_plot"] = True  # Mark that this slide has a plot
                    slide_data["plot_path"] = plot_path  # Store plot path reference
                    
                    # Save the updated slide data
                    with open(slide_file, "w", encoding="utf-8") as f:
                        json.dump(slide_data, f, ensure_ascii=False, indent=2)
                    
                    logger.info(f"Injected plot into slide {slide_id}")
        
        # 7. Завершаем генерацию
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

