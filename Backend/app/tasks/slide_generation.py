"""
Worker для генерации презентационных слайдов на основе структуры
"""
import json
from datetime import datetime
from html import escape
from typing import Dict, Any

from app.core.logger import setup_logger
from app.core.opensearch_client import opensearch_client
from app.services.viberouter import call_viberouter_with_fallback
from app.core.task_queue import task_queue
from app.core.config import Config

logger = setup_logger(__name__)


DEFAULT_SLIDE_THEME = {
    "background": "linear-gradient(135deg, #f8fafc 0%, #e0f2fe 100%)",
    "text": "#0f172a",
    "muted": "#475569",
    "accent": "#2563eb",
    "card": "rgba(255, 255, 255, 0.88)",
    "divider": "rgba(15, 23, 42, 0.12)",
    "shadow": "0 32px 60px rgba(15, 23, 42, 0.14)",
}


SLIDE_THEMES: dict[int, dict[str, str]] = {
    1: {
        "background": "linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%)",
        "text": "#e2e8f0",
        "muted": "rgba(226, 232, 240, 0.78)",
        "accent": "#38bdf8",
        "card": "rgba(15, 23, 42, 0.65)",
        "divider": "rgba(148, 163, 184, 0.35)",
        "shadow": "0 40px 80px rgba(2, 6, 23, 0.55)",
    },
    3: {
        "background": "linear-gradient(135deg, #f8fafc 0%, #dbeafe 100%)",
        "text": "#0f172a",
        "muted": "#475569",
        "accent": "#2563eb",
        "card": "rgba(255, 255, 255, 0.9)",
        "divider": "rgba(15, 23, 42, 0.12)",
        "shadow": "0 32px 60px rgba(15, 23, 42, 0.12)",
    },
    5: {
        "background": "linear-gradient(135deg, #fef3c7 0%, #fde68a 100%)",
        "text": "#7c2d12",
        "muted": "#9a3412",
        "accent": "#b45309",
        "card": "rgba(255, 255, 255, 0.85)",
        "divider": "rgba(180, 83, 9, 0.25)",
        "shadow": "0 32px 60px rgba(191, 72, 0, 0.25)",
    },
}


def get_theme(template_id: int) -> dict[str, str]:
    """Return slide theme configuration for the given template id."""

    theme = SLIDE_THEMES.get(template_id, {})
    if not theme:
        return DEFAULT_SLIDE_THEME.copy()

    merged_theme = DEFAULT_SLIDE_THEME.copy()
    merged_theme.update(theme)
    return merged_theme


def safe_text(value: Any) -> str:
    """Convert arbitrary value to escaped string suitable for HTML."""

    if value is None:
        return ""

    if isinstance(value, (int, float)):
        return escape(f"{value}")

    if isinstance(value, str):
        return escape(value.strip())

    return escape(str(value))


def ensure_list(value: Any) -> list[str]:
    """Normalize potential list-like value to a list of non-empty strings."""

    if isinstance(value, list):
        result = []
        for item in value:
            if isinstance(item, str):
                cleaned = item.strip()
                if cleaned:
                    result.append(cleaned)
            elif item is not None:
                result.append(str(item))
        return result

    if isinstance(value, str):
        cleaned = value.strip()
        return [cleaned] if cleaned else []

    if value is None:
        return []

    return [str(value)]


def render_attachment_placeholder(attachment_type: str) -> str:
    """Render a lightweight placeholder for optional attachments."""

    if attachment_type == "image":
        label = "Место для иллюстрации"
    elif attachment_type == "chart":
        label = "Место для диаграммы"
    else:
        return ""

    return (
        "<div class=\"ai-slide-attachment\">"
        "<div class=\"ai-slide-attachment-label\">"
        f"{safe_text(label)}"
        "</div>"
        "<div class=\"ai-slide-attachment-placeholder\">"
        "Добавьте визуальный материал, отражающий ключевую идею слайда"
        "</div>"
        "</div>"
    )


def render_title_bullets_body(generated_content: Dict[str, Any], slide_data: Dict[str, Any]) -> str:
    """Render body for title_bullets layout."""

    parts: list[str] = []
    lead = (
        generated_content.get("summary")
        or generated_content.get("description")
        or generated_content.get("overview")
    )

    if lead:
        parts.append(f"<p class=\"ai-slide-lead\">{safe_text(lead)}</p>")

    bullets = ensure_list(generated_content.get("bullets"))
    if not bullets:
        bullets = ensure_list(generated_content.get("content"))
    if not bullets:
        bullets = ensure_list(slide_data.get("content", []))

    if bullets:
        items = "".join(
            f"<li>{safe_text(item)}</li>" for item in bullets if item.strip()
        )
        parts.append(f"<ul class=\"ai-slide-bullets\">{items}</ul>")

    notes = ensure_list(generated_content.get("notes"))
    if notes:
        parts.append(
            "<div class=\"ai-slide-note\">"
            + "".join(f"<p>{safe_text(note)}</p>" for note in notes)
            + "</div>"
        )

    return "".join(parts)


def render_two_column_body(generated_content: Dict[str, Any], slide_data: Dict[str, Any]) -> str:
    """Render body for two_column layout."""

    columns: list[Dict[str, Any]] = []
    left = generated_content.get("left_column")
    right = generated_content.get("right_column")

    if isinstance(left, dict):
        columns.append(left)
    if isinstance(right, dict):
        columns.append(right)

    if not columns and isinstance(generated_content.get("columns"), list):
        columns = [col for col in generated_content["columns"] if isinstance(col, dict)]

    if not columns and isinstance(slide_data.get("content"), list):
        # Fallback: treat content list as a single column
        columns.append({"items": slide_data["content"]})

    column_html = []
    for column in columns:
        header = safe_text(column.get("header")) if column.get("header") else ""
        items = ensure_list(column.get("items"))
        paragraphs = ensure_list(column.get("content")) if not items else []

        body_items = ""
        if items:
            body_items = (
                "<ul class=\"ai-slide-bullets\">"
                + "".join(f"<li>{safe_text(item)}</li>" for item in items)
                + "</ul>"
            )
        elif paragraphs:
            body_items = "".join(f"<p>{safe_text(text)}</p>" for text in paragraphs)

        column_markup = "<div class=\"ai-slide-column\">"
        if header:
            column_markup += f"<h4>{header}</h4>"
        column_markup += body_items or "<p>—</p>"
        column_markup += "</div>"
        column_html.append(column_markup)

    return (
        "<div class=\"ai-slide-columns\">" + "".join(column_html) + "</div>"
        if column_html
        else ""
    )


def render_diagram_body(generated_content: Dict[str, Any]) -> str:
    """Render body for diagram layout."""

    nodes = generated_content.get("nodes") or generated_content.get("steps") or []
    connections = generated_content.get("connections") or []
    diagram_type = generated_content.get("diagram_type")

    node_markup = []
    for idx, node in enumerate(nodes, start=1):
        if isinstance(node, dict):
            label = node.get("label") or node.get("title") or node.get("text")
        else:
            label = node

        if not label:
            continue

        node_markup.append(
            f"<div class=\"ai-slide-diagram-node\" data-index=\"{idx}\">"
            f"<span>{safe_text(label)}</span>"
            "</div>"
        )

    connection_markup = []
    for connection in connections:
        if isinstance(connection, dict):
            start = safe_text(connection.get("from"))
            end = safe_text(connection.get("to"))
            if start and end:
                connection_markup.append(f"<span>{start} → {end}</span>")
        elif isinstance(connection, str):
            connection_markup.append(f"<span>{safe_text(connection)}</span>")

    html_parts = []
    if diagram_type:
        html_parts.append(f"<div class=\"ai-slide-diagram-type\">{safe_text(diagram_type)}</div>")

    html_parts.append(
        "<div class=\"ai-slide-diagram\">" + "".join(node_markup) + "</div>" if node_markup else ""
    )

    if connection_markup:
        html_parts.append(
            "<div class=\"ai-slide-diagram-connections\">"
            + "".join(connection_markup)
            + "</div>"
        )

    return "".join(html_parts)


def render_chart_body(generated_content: Dict[str, Any]) -> str:
    """Render body for chart layout as stylised horizontal bars."""

    data = generated_content.get("data")
    if not isinstance(data, list):
        return ""

    chart_type = generated_content.get("chart_type")
    unit = generated_content.get("unit")

    processed_entries: list[tuple[str, float, str]] = []
    for entry in data:
        if isinstance(entry, dict):
            label = entry.get("label") or entry.get("name")
            value = entry.get("value") or entry.get("amount")
            note = entry.get("note") or entry.get("description") or ""
        elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
            label = entry[0]
            value = entry[1]
            note = entry[2] if len(entry) > 2 else ""
        else:
            continue

        try:
            numeric_value = float(value)
        except (TypeError, ValueError):
            continue

        processed_entries.append((safe_text(label), numeric_value, safe_text(note)))

    if not processed_entries:
        return ""

    max_value = max(value for _, value, _ in processed_entries) or 1
    rows = []
    for label, value, note in processed_entries:
        percent = min(100.0, (value / max_value) * 100) if max_value else 0
        rows.append(
            "<div class=\"ai-slide-chart-row\">"
            f"<div class=\"ai-slide-chart-label\">{label}</div>"
            "<div class=\"ai-slide-chart-bar\">"
            f"<div class=\"ai-slide-chart-bar-fill\" style=\"--bar-value: {percent:.2f}%;\"></div>"
            f"<span class=\"ai-slide-chart-value\">{safe_text(value)}</span>"
            "</div>"
            + (f"<div class=\"ai-slide-chart-note\">{note}</div>" if note else "")
            + "</div>"
        )

    meta_parts = [
        safe_text(part) for part in [chart_type, unit] if isinstance(part, str) and part.strip()
    ]
    meta_markup = (
        f"<div class=\"ai-slide-chart-unit\">{' • '.join(meta_parts)}</div>"
        if meta_parts
        else ""
    )

    return "<div class=\"ai-slide-chart\">" + meta_markup + "".join(rows) + "</div>"


def render_generic_body(generated_content: Dict[str, Any], slide_data: Dict[str, Any]) -> str:
    """Render a generic body when layout type is unknown."""

    paragraphs: list[str] = []
    content_value = generated_content.get("content")
    paragraphs.extend(ensure_list(content_value))

    if not paragraphs:
        for key, value in generated_content.items():
            if key in {"title", "subtitle", "summary", "description", "bullets"}:
                continue
            paragraphs.extend(ensure_list(value))

    if not paragraphs and isinstance(slide_data.get("content"), list):
        paragraphs.extend(ensure_list(slide_data["content"]))

    if not paragraphs:
        return ""

    return "".join(f"<p>{safe_text(paragraph)}</p>" for paragraph in paragraphs)


def render_slide_body(
    layout_type: str,
    generated_content: Dict[str, Any],
    slide_data: Dict[str, Any],
) -> str:
    """Return HTML for the main body section based on layout type."""

    if layout_type == "title_bullets":
        return render_title_bullets_body(generated_content, slide_data)
    if layout_type == "two_column":
        return render_two_column_body(generated_content, slide_data)
    if layout_type == "diagram":
        return render_diagram_body(generated_content)
    if layout_type == "chart":
        return render_chart_body(generated_content)

    return render_generic_body(generated_content, slide_data)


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


def generate_slide_html(
    slide_data: Dict[str, Any],
    generated_content: Dict[str, Any],
    slide_number: int,
    total_slides: int,
) -> str:
    """
    Сформировать современный HTML слайд на основе структурированных данных.

    Args:
        slide_data: Сырые данные слайда из структуры
        generated_content: Сгенерированный JSON контент
        slide_number: Порядковый номер слайда (1-based)
        total_slides: Общее количество слайдов в презентации

    Returns:
        HTML разметка слайд
    """

    template_id = int(slide_data.get("template", 3) or 3)
    layout_type = slide_data.get("layout", "title_bullets")
    theme = get_theme(template_id)

    title = (
        generated_content.get("title")
        or slide_data.get("title")
        or f"Слайд {slide_number}"
    )
    subtitle = (
        generated_content.get("subtitle")
        or generated_content.get("summary")
        or slide_data.get("subtitle")
    )
    kicker = (
        generated_content.get("category")
        or slide_data.get("section")
        or slide_data.get("layout_title")
        or slide_data.get("type")
    )

    body_html = render_slide_body(layout_type, generated_content, slide_data)

    if not body_html:
        # Гарантируем, что на слайде есть текстовое содержимое
        fallback_points = ensure_list(generated_content.get("bullets") or slide_data.get("content"))
        if fallback_points:
            body_html = (
                "<ul class=\"ai-slide-bullets\">"
                + "".join(f"<li>{safe_text(point)}</li>" for point in fallback_points)
                + "</ul>"
            )

    if not body_html:
        body_html = "<p class=\"ai-slide-lead\">Контент для этого слайда пока отсутствует.</p>"

    attachment_html = render_attachment_placeholder(
        slide_data.get("attachment_type", "none")
    )

    theme_vars = "; ".join(
        [
            f"--slide-background: {theme['background']}",
            f"--slide-text: {theme['text']}",
            f"--slide-muted: {theme['muted']}",
            f"--slide-accent: {theme['accent']}",
            f"--slide-card: {theme['card']}",
            f"--slide-divider: {theme['divider']}",
            f"--slide-shadow: {theme['shadow']}",
        ]
    )

    footer_parts: list[str] = []
    if kicker:
        footer_parts.append(f"<span class=\"ai-slide-section\">{safe_text(kicker)}</span>")

    slide_total = max(total_slides, slide_number)
    footer_parts.append(
        f"<span class=\"ai-slide-number\">{slide_number:02d} / {slide_total:02d}</span>"
    )

    subtitle_html = (
        f"<p class=\"ai-slide-subtitle\">{safe_text(subtitle)}</p>" if subtitle else ""
    )
    kicker_html = f"<div class=\"ai-slide-kicker\">{safe_text(kicker)}</div>" if kicker else ""

    style_block = """
<style>
:root {
  --slide-width: 1440px;
  --slide-height: 810px;
}
*, *::before, *::after {
  box-sizing: border-box;
}
.ai-slide-wrapper {
  width: var(--slide-width);
  height: var(--slide-height);
}
.ai-slide {
  width: 100%;
  height: 100%;
  padding: 72px 96px 96px;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  background: var(--slide-background);
  color: var(--slide-text);
  font-family: 'Inter', 'Segoe UI', 'Arial', sans-serif;
  border-radius: 32px;
  box-shadow: var(--slide-shadow);
  position: relative;
  overflow: hidden;
}
.ai-slide::before {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(145deg, rgba(255,255,255,0.16) 0%, rgba(255,255,255,0) 55%);
  pointer-events: none;
}
.ai-slide-header {
  margin-bottom: 32px;
  z-index: 1;
}
.ai-slide-kicker {
  text-transform: uppercase;
  letter-spacing: 0.28em;
  font-weight: 600;
  font-size: 20px;
  margin-bottom: 20px;
  color: var(--slide-muted);
}
.ai-slide-title {
  margin: 0;
  font-size: 64px;
  line-height: 1.05;
  font-weight: 700;
}
.ai-slide-subtitle {
  font-size: 30px;
  line-height: 1.35;
  margin: 18px 0 0;
  color: var(--slide-muted);
  max-width: 80%;
}
.ai-slide-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 28px;
  z-index: 1;
}
.ai-slide-lead {
  font-size: 30px;
  line-height: 1.4;
  margin: 0;
  color: var(--slide-muted);
  max-width: 80%;
}
.ai-slide-bullets {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.ai-slide-bullets li {
  position: relative;
  font-size: 32px;
  line-height: 1.35;
  padding-left: 36px;
}
.ai-slide-bullets li::before {
  content: '•';
  position: absolute;
  left: 0;
  top: 0;
  color: var(--slide-accent);
  font-size: 36px;
  line-height: 1;
}
.ai-slide-note {
  background: var(--slide-card);
  padding: 20px 24px;
  border-radius: 22px;
  font-size: 26px;
  line-height: 1.4;
  color: var(--slide-text);
  box-shadow: inset 0 0 0 1px var(--slide-divider);
}
.ai-slide-note p {
  margin: 0;
}
.ai-slide-columns {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(0, 1fr));
  gap: 28px;
}
.ai-slide-column {
  background: var(--slide-card);
  border-radius: 24px;
  padding: 28px 32px;
  display: flex;
  flex-direction: column;
  gap: 18px;
  box-shadow: inset 0 0 0 1px var(--slide-divider);
}
.ai-slide-column h4 {
  margin: 0;
  font-size: 30px;
  color: var(--slide-accent);
}
.ai-slide-column p {
  margin: 0;
  font-size: 28px;
  line-height: 1.4;
}
.ai-slide-diagram-type {
  font-size: 24px;
  color: var(--slide-muted);
  text-transform: uppercase;
  letter-spacing: 0.14em;
}
.ai-slide-diagram {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding-left: 32px;
}
.ai-slide-diagram::before {
  content: "";
  position: absolute;
  left: 12px;
  top: 0;
  bottom: 0;
  width: 4px;
  background: var(--slide-divider);
  border-radius: 999px;
}
.ai-slide-diagram-node {
  position: relative;
  padding: 18px 24px;
  background: var(--slide-card);
  border-radius: 20px;
  font-size: 28px;
  line-height: 1.35;
  color: var(--slide-text);
  box-shadow: 0 16px 40px rgba(15, 23, 42, 0.08);
}
.ai-slide-diagram-node::before {
  content: attr(data-index);
  position: absolute;
  left: -54px;
  top: 50%;
  transform: translateY(-50%);
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--slide-accent);
  color: #ffffff;
  display: grid;
  place-items: center;
  font-weight: 700;
}
.ai-slide-diagram-connections {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 24px;
  color: var(--slide-muted);
}
.ai-slide-chart {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.ai-slide-chart-unit {
  font-size: 24px;
  color: var(--slide-muted);
  text-transform: uppercase;
  letter-spacing: 0.12em;
}
.ai-slide-chart-row {
  display: flex;
  flex-direction: column;
  gap: 12px;
  background: var(--slide-card);
  border-radius: 20px;
  padding: 20px 24px;
  box-shadow: 0 16px 40px rgba(15, 23, 42, 0.08);
}
.ai-slide-chart-label {
  font-size: 28px;
  font-weight: 600;
}
.ai-slide-chart-bar {
  position: relative;
  height: 24px;
  background: rgba(255,255,255,0.45);
  border-radius: 999px;
  overflow: hidden;
}
.ai-slide-chart-bar-fill {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: var(--bar-value, 0%);
  background: var(--slide-accent);
  border-radius: inherit;
}
.ai-slide-chart-value {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 22px;
  font-weight: 600;
  color: var(--slide-text);
}
.ai-slide-chart-note {
  font-size: 24px;
  color: var(--slide-muted);
}
.ai-slide-attachment {
  background: var(--slide-card);
  border-radius: 24px;
  padding: 24px;
  border: 1px dashed var(--slide-divider);
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.ai-slide-attachment-label {
  font-size: 24px;
  text-transform: uppercase;
  letter-spacing: 0.18em;
  color: var(--slide-muted);
  font-weight: 600;
}
.ai-slide-attachment-placeholder {
  font-size: 26px;
  line-height: 1.4;
}
.ai-slide-footer {
  margin-top: 48px;
  padding-top: 24px;
  border-top: 1px solid var(--slide-divider);
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 24px;
  color: var(--slide-muted);
}
.ai-slide-footer .ai-slide-number {
  font-weight: 700;
  font-size: 28px;
  color: var(--slide-accent);
}
.ai-slide-footer .ai-slide-section {
  text-transform: uppercase;
  letter-spacing: 0.24em;
  font-weight: 600;
}
@media print {
  .ai-slide {
    box-shadow: none;
  }
}
</style>
"""

    html_parts = [
        style_block,
        '<div class="ai-slide-wrapper">',
        f'<section class="ai-slide" data-template="{template_id}" data-layout="{safe_text(layout_type)}" '
        f'style="{theme_vars}">',
        '<header class="ai-slide-header">',
        kicker_html,
        f'<h1 class="ai-slide-title">{safe_text(title)}</h1>',
        subtitle_html,
        '</header>',
        f'<div class="ai-slide-body">{body_html}{attachment_html}</div>',
        '<footer class="ai-slide-footer">' + "".join(footer_parts) + '</footer>',
        '</section>',
        '</div>',
    ]

    return "".join(part for part in html_parts if part)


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
    "Первый ключевой пункт (краткий, до 100 символов)",
    "Второй важный момент",
    "Третий аспект темы"
  ]
}
```"""
    elif layout_type == "two_column":
        system_prompt += """{
  "title": "Заголовок слайда",
  "left_column": {
    "header": "Заголовок левой колонки",
    "items": ["Пункт 1", "Пункт 2", "Пункт 3"]
  },
  "right_column": {
    "header": "Заголовок правой колонки",
    "items": ["Пункт 1", "Пункт 2", "Пункт 3"]
  }
}
```"""
    elif layout_type == "diagram":
        system_prompt += """{
  "title": "Заголовок диаграммы",
  "diagram_type": "flowchart",
  "nodes": [
    {"id": "1", "label": "Начало процесса"},
    {"id": "2", "label": "Второй этап"},
    {"id": "3", "label": "Результат"}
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
    {"label": "Категория 1", "value": 45},
    {"label": "Категория 2", "value": 30},
    {"label": "Категория 3", "value": 25}
  ],
  "unit": "процентов"
}
```"""
    else:
        # Дефолтный формат
        system_prompt += """{
  "title": "Заголовок слайда",
  "content": ["Контент слайда"]
}
```"""

    system_prompt += """

ПРАВИЛА:
- Извлекай информацию ТОЛЬКО из предоставленного контекста
- Будь кратким и информативным
- Используй профессиональный язык
- Все тексты на том же языке, что и контекст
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
            max_tokens=3000,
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
            
            template_id = int(slide_data.get("template", 3) or 3)

            # Генерируем финальный HTML
            final_html = generate_slide_html(
                slide_data,
                generated_content,
                idx + 1,
                total_slides,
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
