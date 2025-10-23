"""Worker для генерации презентационных слайдов на основе структуры."""

import html
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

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

BACKGROUND_IMG_PATTERN = re.compile(r"<img[^>]+src=\"([^\"]+)\"", re.IGNORECASE)
NUMBER_PATTERN = re.compile(r"-?\d+(?:[\.,]\d+)?")

STRUCTURED_SLIDE_STYLE = """
<style>
:root { color-scheme: light; }
body { margin: 0; font-family: 'Inter', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif; background: #e7edf6; }
.ai-slide { position: relative; min-height: 860px; padding: 72px 96px; display: flex; justify-content: center; align-items: stretch; box-sizing: border-box; }
.ai-slide-surface { width: 100%; max-width: 1200px; background: rgba(255, 255, 255, 0.88); border-radius: 32px; padding: 48px 56px; box-shadow: 0 18px 48px rgba(13, 52, 102, 0.18); backdrop-filter: blur(6px); display: flex; flex-direction: column; gap: 32px; }
.ai-slide-header { display: flex; flex-direction: column; gap: 12px; }
.ai-slide-title { font-size: 42px; font-weight: 700; line-height: 1.2; color: #0b2d57; margin: 0; }
.ai-slide-subtitle { font-size: 20px; line-height: 1.5; color: #1f3f66; margin: 0; max-width: 80%; }
.ai-slide-content { display: flex; flex-direction: column; gap: 24px; }
.ai-card { background: rgba(255, 255, 255, 0.92); border-radius: 24px; padding: 24px 28px; box-shadow: 0 12px 30px rgba(13, 52, 102, 0.12); display: flex; flex-direction: column; gap: 16px; color: #14365e; }
.ai-card p { margin: 0; font-size: 18px; line-height: 1.6; color: inherit; }
.ai-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 14px; }
.ai-list li { position: relative; padding-left: 28px; font-size: 19px; line-height: 1.6; }
.ai-list li::before { content: '•'; position: absolute; left: 0; top: 2px; font-size: 24px; color: #0c80c5; line-height: 1; }
.ai-two-column { display: grid; gap: 24px; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); }
.ai-column { gap: 16px; }
.ai-column h3 { margin: 0; font-size: 22px; color: #0c3b78; }
.ai-column ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 12px; }
.ai-column ul li { font-size: 18px; line-height: 1.55; position: relative; padding-left: 20px; }
.ai-column ul li::before { content: '–'; position: absolute; left: 0; top: 0; color: #0c80c5; font-weight: 700; }
.ai-diagram { display: flex; flex-direction: column; gap: 18px; }
.ai-diagram-step { display: flex; align-items: flex-start; gap: 18px; position: relative; }
.ai-diagram-index { width: 36px; height: 36px; border-radius: 50%; background: #0c80c5; color: #fff; font-weight: 700; display: flex; align-items: center; justify-content: center; box-shadow: 0 10px 24px rgba(12, 128, 197, 0.25); flex-shrink: 0; margin-top: 4px; }
.ai-diagram-step:not(:last-child)::after { content: ''; position: absolute; left: 18px; top: 44px; width: 2px; height: calc(100% - 44px); background: linear-gradient(180deg, rgba(12, 128, 197, 0.4), rgba(12, 128, 197, 0)); }
.ai-diagram-text { background: rgba(255, 255, 255, 0.96); padding: 18px 24px; border-radius: 20px; box-shadow: 0 8px 18px rgba(12, 52, 102, 0.12); font-size: 18px; line-height: 1.6; color: #14365e; flex: 1; }
.ai-chart { display: flex; flex-direction: column; gap: 18px; }
.ai-chart-type { font-size: 14px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: #0c80c5; }
.ai-chart-row { display: flex; flex-direction: column; gap: 10px; background: rgba(255, 255, 255, 0.96); border-radius: 20px; padding: 18px 22px; box-shadow: 0 8px 20px rgba(12, 52, 102, 0.14); }
.ai-chart-header { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; }
.ai-chart-label { font-size: 20px; font-weight: 600; color: #0c3b78; }
.ai-chart-value { font-size: 18px; font-weight: 600; color: #0c80c5; }
.ai-chart-track { position: relative; width: 100%; height: 16px; border-radius: 12px; background: rgba(12, 128, 197, 0.18); overflow: hidden; }
.ai-chart-bar { position: absolute; inset: 0; background: linear-gradient(90deg, #0c80c5, #3dc1ff); border-radius: 12px; }
.ai-chart-comment { font-size: 16px; color: #355173; line-height: 1.5; }
@media (max-width: 1200px) {
  .ai-slide { padding: 40px 24px; }
  .ai-slide-surface { padding: 32px 28px; border-radius: 24px; }
  .ai-slide-title { font-size: 32px; }
}
</style>
"""


def extract_html_from_response(response: str) -> str:
    """Return cleaned HTML from LLM response, removing code blocks if present."""

    if not response:
        return ""

    match = CODE_BLOCK_PATTERN.search(response)
    if match:
        return match.group(1).strip()

    return response.strip()


def _text(value: Any) -> str:
    """Convert any value to a trimmed string for further processing."""

    if value is None:
        return ""

    if isinstance(value, float):
        return f"{value:.4f}".rstrip("0").rstrip(".")

    return str(value).strip()


def _format_block_text(value: Any) -> str:
    """Escape HTML entities and keep line breaks."""

    text = _text(value)
    if not text:
        return ""

    return html.escape(text).replace("\n", "<br/>")


def _ensure_list(value: Any) -> List[str]:
    """Return a list of non-empty strings from various value types."""

    if isinstance(value, list):
        items = []
        for item in value:
            text = _text(item)
            if text:
                items.append(text)
        return items

    text = _text(value)
    return [text] if text else []


def _to_number(value: Any) -> Optional[float]:
    """Best effort conversion of a value to float."""

    if isinstance(value, (int, float)):
        try:
            return float(value)
        except (TypeError, ValueError):  # pragma: no cover - guard
            return None

    text = _text(value)
    if not text:
        return None

    match = NUMBER_PATTERN.search(text.replace(" ", ""))
    if not match:
        return None

    number_str = match.group(0).replace(",", ".")
    try:
        return float(number_str)
    except ValueError:  # pragma: no cover - guard
        return None


def extract_background_image(template_html: str) -> Optional[str]:
    """Return first image URL from template HTML if present."""

    if not template_html:
        return None

    match = BACKGROUND_IMG_PATTERN.search(template_html)
    if not match:
        return None

    return match.group(1)


def render_paragraphs(paragraphs: List[str]) -> str:
    if not paragraphs:
        return ""

    blocks = [f"<p>{_format_block_text(text)}</p>" for text in paragraphs if _text(text)]
    if not blocks:
        return ""

    return f"<div class=\"ai-card\">{''.join(blocks)}</div>"


def render_bullet_list(items: List[str]) -> str:
    if not items:
        return ""

    bullets = [f"<li>{_format_block_text(item)}</li>" for item in items if _text(item)]
    if not bullets:
        return ""

    return f"<div class=\"ai-card\"><ul class=\"ai-list\">{''.join(bullets)}</ul></div>"


def render_two_column(left: Dict[str, Any], right: Dict[str, Any], fallback: List[str]) -> str:
    left_items = _ensure_list(left.get("items"))
    right_items = _ensure_list(right.get("items"))

    if not left_items and not right_items and fallback:
        midpoint = max(1, len(fallback) // 2)
        left_items = fallback[:midpoint]
        right_items = fallback[midpoint:]

    columns_html = []
    for header, items in ((left.get("header") or left.get("title"), left_items), (right.get("header") or right.get("title"), right_items)):
        column_items = [f"<li>{_format_block_text(item)}</li>" for item in items if _text(item)]
        if not column_items and not _text(header):
            continue

        header_html = f"<h3>{_format_block_text(header)}</h3>" if _text(header) else ""
        items_html = f"<ul>{''.join(column_items)}</ul>" if column_items else ""
        columns_html.append(f"<div class=\"ai-card ai-column\">{header_html}{items_html}</div>")

    if not columns_html:
        return ""

    return f"<div class=\"ai-two-column\">{''.join(columns_html)}</div>"


def render_diagram(nodes: List[Dict[str, str]]) -> str:
    if not nodes:
        return ""

    inner = []
    for idx, node in enumerate(nodes, start=1):
        label_html = _format_block_text(node.get("label"))
        if not label_html:
            continue
        inner.append(
            f"<div class=\"ai-diagram-step\"><div class=\"ai-diagram-index\">{idx}</div><div class=\"ai-diagram-text\">{label_html}</div></div>"
        )

    if not inner:
        return ""

    return f"<div class=\"ai-card ai-diagram\">{''.join(inner)}</div>"


def render_chart(visualization: Dict[str, Any]) -> str:
    data = visualization.get("data", [])
    if not data:
        return ""

    max_value = max(
        (abs(item.get("value", 0.0)) for item in data if isinstance(item.get("value"), (int, float))),
        default=0.0,
    )
    max_value = max_value if max_value > 0 else 1.0

    rows = []
    for item in data:
        label_html = _format_block_text(item.get("label"))
        if not label_html:
            continue

        numeric_value = item.get("value")
        display_value = item.get("displayValue") or ""
        unit = visualization.get("unit")

        if unit and unit not in display_value:
            display_value = f"{display_value} {unit}".strip()

        if not display_value and isinstance(numeric_value, (int, float)):
            display_value = f"{numeric_value:g}" + (f" {unit}" if unit else "")

        width = 100.0
        if isinstance(numeric_value, (int, float)):
            width = max(6.0, min(100.0, (abs(numeric_value) / max_value) * 100.0))

        comment_html = _format_block_text(item.get("comment"))
        rows.append(
            """
            <div class=\"ai-chart-row\">
                <div class=\"ai-chart-header\">
                    <div class=\"ai-chart-label\">{label}</div>
                    {value}
                </div>
                <div class=\"ai-chart-track\"><div class=\"ai-chart-bar\" style=\"width: {width:.1f}%;\"></div></div>
                {comment}
            </div>
            """.strip().format(
                label=label_html,
                value=f"<div class=\"ai-chart-value\">{html.escape(display_value)}</div>" if display_value else "",
                width=width,
                comment=f"<div class=\"ai-chart-comment\">{comment_html}</div>" if comment_html else "",
            )
        )

    if not rows:
        return ""

    chart_type = _text(visualization.get("chartType"))
    type_html = f"<div class=\"ai-chart-type\">{html.escape(chart_type)}</div>" if chart_type else ""

    return f"<div class=\"ai-card ai-chart\">{type_html}{''.join(rows)}</div>"


def build_visualization_payload(layout: str, generated_content: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if layout == "chart":
        chart_type = _text(generated_content.get("chart_type")) or "bar"
        unit = _text(generated_content.get("unit"))
        data_entries = []

        raw_items = generated_content.get("data")
        if isinstance(raw_items, list):
            for item in raw_items:
                if isinstance(item, dict):
                    label = _text(item.get("label") or item.get("name") or item.get("title"))
                    if not label:
                        continue
                    value_num = _to_number(item.get("value"))
                    display_value = _text(item.get("value"))
                    comment = _text(item.get("comment") or item.get("description"))
                else:
                    label = _text(item)
                    value_num = _to_number(item)
                    display_value = _text(item)
                    comment = ""

                if not label:
                    continue

                data_entries.append({
                    "label": label,
                    "value": value_num,
                    "displayValue": display_value,
                    "comment": comment or None,
                })

        if not data_entries:
            fallback_items = _ensure_list(generated_content.get("content"))
            for raw in fallback_items:
                if not raw:
                    continue
                if ":" in raw:
                    label, rest = raw.split(":", 1)
                else:
                    parts = raw.split("-", 1)
                    label = parts[0]
                    rest = parts[1] if len(parts) > 1 else ""
                value_num = _to_number(rest)
                display_value = _text(rest) or _text(value_num)
                data_entries.append({
                    "label": _text(label),
                    "value": value_num,
                    "displayValue": display_value,
                    "comment": None,
                })

        if data_entries:
            return {
                "kind": "chart",
                "chartType": chart_type,
                "unit": unit,
                "data": data_entries,
            }

    if layout == "diagram":
        diagram_type = _text(generated_content.get("diagram_type")) or "flowchart"
        nodes: List[Dict[str, str]] = []

        raw_nodes = generated_content.get("nodes")
        if isinstance(raw_nodes, list):
            for node in raw_nodes:
                if isinstance(node, dict):
                    label = _text(node.get("label") or node.get("title"))
                    node_id = _text(node.get("id") or node.get("key"))
                else:
                    label = _text(node)
                    node_id = ""

                if not label:
                    continue

                nodes.append({
                    "id": node_id or str(len(nodes) + 1),
                    "label": label,
                })

        if not nodes:
            fallback_items = _ensure_list(generated_content.get("content"))
            nodes = [
                {"id": str(idx + 1), "label": item}
                for idx, item in enumerate(fallback_items)
                if item
            ]

        if nodes:
            raw_connections = generated_content.get("connections")
            connections: List[Dict[str, str]] = []
            if isinstance(raw_connections, list):
                for conn in raw_connections:
                    if not isinstance(conn, dict):
                        continue
                    start = _text(conn.get("from") or conn.get("source"))
                    end = _text(conn.get("to") or conn.get("target"))
                    if start and end:
                        connections.append({"from": start, "to": end})

            return {
                "kind": "diagram",
                "diagramType": diagram_type,
                "nodes": nodes,
                "connections": connections,
            }

    return None


def build_structured_slide_html(
    template_html: str,
    slide_data: Dict[str, Any],
    generated_content: Dict[str, Any],
    visualization: Optional[Dict[str, Any]],
) -> str:
    """Create clean HTML layout without overlapping content."""

    background = extract_background_image(template_html)
    layout = slide_data.get("layout", "title_bullets")

    title = _text(
        generated_content.get("title")
        or slide_data.get("title")
        or slide_data.get("heading")
        or "Слайд"
    )

    subtitle = ""
    for key in ("subtitle", "summary", "description"):
        candidate = _text(generated_content.get(key))
        if candidate and candidate.lower() != title.lower():
            subtitle = candidate
            break

    body_sections: List[str] = []

    if layout == "title_bullets":
        bullets = _ensure_list(generated_content.get("bullets")) or _ensure_list(generated_content.get("content"))
        section = render_bullet_list(bullets)
        if section:
            body_sections.append(section)
    elif layout == "two_column":
        fallback_items = _ensure_list(generated_content.get("content"))
        section = render_two_column(
            generated_content.get("left_column", {}),
            generated_content.get("right_column", {}),
            fallback_items,
        )
        if section:
            body_sections.append(section)
        else:
            body_sections.append(render_paragraphs(fallback_items))
    elif layout == "diagram":
        nodes = []
        if visualization and visualization.get("kind") == "diagram":
            nodes = visualization.get("nodes", [])
        section = render_diagram(nodes)
        if section:
            body_sections.append(section)
        else:
            body_sections.append(render_paragraphs(_ensure_list(generated_content.get("content"))))
    elif layout == "chart":
        if visualization and visualization.get("kind") == "chart":
            chart_html = render_chart(visualization)
            if chart_html:
                body_sections.append(chart_html)
        if not body_sections:
            body_sections.append(render_paragraphs(_ensure_list(generated_content.get("content"))))
    else:
        body_sections.append(render_paragraphs(_ensure_list(generated_content.get("content"))))

    extras: List[str] = []
    for key in ("insights", "notes", "recommendations", "actions"):
        extras.extend(_ensure_list(generated_content.get(key)))

    if extras:
        extra_section = render_paragraphs(extras)
        if extra_section:
            body_sections.append(extra_section)

    body_sections = [section for section in body_sections if section]

    if not body_sections:
        fallback = render_paragraphs(_ensure_list(slide_data.get("content")))
        if fallback:
            body_sections.append(fallback)
        else:
            body_sections.append(
                "<div class=\"ai-card\"><p>Контент для этого слайда пока не доступен.</p></div>"
            )

    subtitle_html = f"<p class=\"ai-slide-subtitle\">{_format_block_text(subtitle)}</p>" if subtitle else ""

    if background:
        style_parts = [
            "background-size: cover",
            "background-position: center",
            "background-repeat: no-repeat",
            "background-image: linear-gradient(135deg, rgba(8, 32, 66, 0.72), rgba(8, 32, 66, 0.24)), url('" + background + "')",
        ]
    else:
        style_parts = [
            "background: radial-gradient(circle at top left, #1e4c7f, #0b2343)"
        ]

    style_attr = "; ".join(style_parts) + ";"

    return """<!DOCTYPE html>
<html lang=\"ru\">
<head>
<meta charset=\"utf-8\"/>
<title>{title}</title>
{styles}
</head>
<body>
  <div class=\"ai-slide\" style=\"{style}\">
    <div class=\"ai-slide-surface\">
      <div class=\"ai-slide-header\">
        <h1 class=\"ai-slide-title\">{title_text}</h1>
        {subtitle_html}
      </div>
      <div class=\"ai-slide-content\">
        {body_html}
      </div>
    </div>
  </div>
</body>
</html>
""".format(
        title=html.escape(title) if title else "Слайд",
        styles=STRUCTURED_SLIDE_STYLE,
        style=style_attr,
        title_text=_format_block_text(title) or "Слайд",
        subtitle_html=subtitle_html,
        body_html="".join(body_sections),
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


def generate_slide_html(
    template_html: str,
    slide_data: Dict[str, Any],
    generated_content: Dict[str, Any],
    model: str,
) -> Dict[str, Any]:
    """Return structured HTML together with extracted visualization data."""

    visualization = build_visualization_payload(
        slide_data.get("layout", "title_bullets"),
        generated_content,
    )

    try:
        html_output = build_structured_slide_html(
            template_html,
            slide_data,
            generated_content,
            visualization,
        )
        return {"html": html_output, "visualization": visualization}
    except Exception:
        logger.error("Failed to build structured slide HTML, falling back to template", exc_info=True)

        # Optional fallback via LLM if available
        try:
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
                "ШАБЛОН:
```html
"
                f"{template_html}
```

"
                "ДАННЫЕ:
"
                f"Название слайда: {slide_title}
"
                f"Тип компоновки: {layout}
"
                f"Тип вложения: {attachment}

"
                f"{json.dumps(generated_content, ensure_ascii=False, indent=2)}

"
                "Верни единственный ```html блок с готовой разметкой без комментариев."
            )

            response = call_viberouter_with_fallback(
                model=model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temp=0.2,
                max_tokens=7500,
                use_fallback=True,
            )

            if response and response.strip():
                filled_html = extract_html_from_response(response)
                if filled_html and any(marker in filled_html for marker in ["<html", "<div", "<body", "<!DOCTYPE"]):
                    return {"html": filled_html, "visualization": visualization}
        except Exception:
            logger.exception("Fallback HTML generation via LLM failed")

        return {"html": template_html, "visualization": visualization}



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
            
            # Генерируем финальный HTML и данные визуализаций
            html_result = generate_slide_html(
                template_html,
                slide_data,
                generated_content,
                model
            )

            final_html = html_result.get("html", template_html)
            visualization = html_result.get("visualization")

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
                "visualization": visualization,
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

