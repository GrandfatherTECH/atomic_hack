"""Helpers for composing presentation slide HTML from structured content."""

from __future__ import annotations

import re
import textwrap
from html import escape
from typing import Any, Dict, Iterable, List, Sequence

from app.core.logger import setup_logger

logger = setup_logger(__name__)


THEME_PRESETS: Dict[int, Dict[str, str]] = {
    1: {
        "background": "linear-gradient(135deg, #0f172a 0%, #1d4ed8 100%)",
        "overlay": "linear-gradient(135deg, rgba(15, 23, 42, 0.65) 0%, rgba(15, 23, 42, 0.25) 100%)",
        "accent": "#38bdf8",
        "accent_soft": "rgba(56, 189, 248, 0.18)",
        "card_bg": "rgba(15, 23, 42, 0.55)",
        "card_border": "rgba(56, 189, 248, 0.32)",
        "text_primary": "#f8fafc",
        "text_secondary": "rgba(226, 232, 240, 0.88)",
        "muted": "rgba(148, 163, 184, 0.75)",
    },
    3: {
        "background": "linear-gradient(135deg, #111827 0%, #312e81 100%)",
        "overlay": "linear-gradient(145deg, rgba(17, 24, 39, 0.68) 0%, rgba(49, 46, 129, 0.32) 100%)",
        "accent": "#c084fc",
        "accent_soft": "rgba(192, 132, 252, 0.18)",
        "card_bg": "rgba(17, 24, 39, 0.62)",
        "card_border": "rgba(192, 132, 252, 0.35)",
        "text_primary": "#f4f4ff",
        "text_secondary": "rgba(224, 231, 255, 0.88)",
        "muted": "rgba(196, 181, 253, 0.72)",
    },
    5: {
        "background": "linear-gradient(135deg, #0f766e 0%, #14b8a6 100%)",
        "overlay": "linear-gradient(145deg, rgba(15, 118, 110, 0.65) 0%, rgba(20, 184, 166, 0.28) 100%)",
        "accent": "#facc15",
        "accent_soft": "rgba(250, 204, 21, 0.2)",
        "card_bg": "rgba(6, 95, 70, 0.55)",
        "card_border": "rgba(250, 204, 21, 0.32)",
        "text_primary": "#ecfeff",
        "text_secondary": "rgba(207, 250, 254, 0.88)",
        "muted": "rgba(165, 243, 252, 0.78)",
    },
}

DEFAULT_THEME = THEME_PRESETS[3]


SLIDE_BASE_TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8"/>
<title>{page_title}</title>
<style>
:root {{
  color-scheme: light dark;
}}
* {{
  box-sizing: border-box;
}}
body {{
  margin: 0;
  padding: 0;
  background: #020817;
  font-family: 'Montserrat', 'Segoe UI', 'SF Pro Display', sans-serif;
  color: {text_primary};
}}
.slide-canvas {{
  position: relative;
  width: 1280px;
  height: 720px;
  margin: 0 auto;
  padding: 64px 92px;
  border-radius: 32px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  background: {background};
  box-shadow: 0 44px 80px rgba(15, 23, 42, 0.45);
}}
.slide-canvas::before {{
  content: "";
  position: absolute;
  inset: 0;
  background: {overlay};
}}
.slide-layer {{
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 32px;
  height: 100%;
}}
.slide-heading {{
  display: flex;
  flex-direction: column;
  gap: 12px;
}}
.slide-title {{
  margin: 0;
  font-size: 56px;
  font-weight: 700;
  line-height: 1.1;
  letter-spacing: -0.02em;
  color: {text_primary};
}}
.slide-subtitle {{
  margin: 0;
  font-size: 24px;
  color: {text_secondary};
  font-weight: 500;
}}
.slide-description {{
  margin: 0;
  font-size: 20px;
  color: {muted};
  max-width: 80%;
  line-height: 1.5;
}}
.slide-main {{
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 24px;
}}
.bullet-section {{
  display: flex;
  flex-direction: column;
  gap: 16px;
}}
.bullet-list {{
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}}
.bullet-list li {{
  display: flex;
  gap: 16px;
  padding: 18px 22px;
  border-radius: 20px;
  background: {card_bg};
  border: 1px solid {card_border};
  backdrop-filter: blur(6px);
  font-size: 26px;
  line-height: 1.35;
  color: {text_primary};
}}
.bullet-icon {{
  flex-shrink: 0;
  width: 14px;
  height: 14px;
  margin-top: 12px;
  border-radius: 999px;
  background: {accent};
  box-shadow: 0 0 0 4px {accent_soft};
}}
.bullet-text {{
  display: block;
  flex: 1;
}}
.columns {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 24px;
}}
.column {{
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 24px 28px;
  border-radius: 24px;
  background: {card_bg};
  border: 1px solid {card_border};
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.05);
}}
.column-title {{
  margin: 0;
  font-size: 24px;
  font-weight: 600;
  color: {text_primary};
}}
.column-list {{
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
  font-size: 22px;
  line-height: 1.45;
  color: {text_secondary};
}}
.diagram-section {{
  display: flex;
  flex-direction: column;
  gap: 18px;
}}
.diagram-flow {{
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
}}
.diagram-node {{
  position: relative;
  padding: 18px 22px 18px 64px;
  border-radius: 24px;
  background: {card_bg};
  border: 1px solid {card_border};
  font-size: 22px;
  font-weight: 600;
  color: {text_primary};
  min-width: 220px;
}}
.diagram-node .diagram-index {{
  position: absolute;
  left: 22px;
  top: 22px;
  width: 32px;
  height: 32px;
  border-radius: 12px;
  background: {accent};
  color: #0b1220;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 6px 14px {accent_soft};
}}
.diagram-arrow {{
  width: 56px;
  height: 2px;
  background: {accent};
  position: relative;
}}
.diagram-arrow::after {{
  content: "";
  position: absolute;
  right: -2px;
  top: -6px;
  border-top: 8px solid transparent;
  border-bottom: 8px solid transparent;
  border-left: 12px solid {accent};
}}
.chart-wrapper {{
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 28px;
  border-radius: 24px;
  background: {card_bg};
  border: 1px solid {card_border};
}}
.chart-grid {{
  display: flex;
  flex-direction: column;
  gap: 16px;
}}
.chart-row {{
  display: grid;
  grid-template-columns: 220px 1fr;
  gap: 16px;
  align-items: center;
}}
.chart-label {{
  font-size: 20px;
  font-weight: 600;
  color: {text_primary};
}}
.chart-bar {{
  position: relative;
  height: 32px;
  border-radius: 16px;
  background: {accent_soft};
  overflow: hidden;
}}
.chart-bar-fill {{
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: {accent};
  width: calc(var(--value, 0) * 100%);
}}
.chart-value {{
  position: absolute;
  right: 16px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 18px;
  font-weight: 600;
  color: #0b1220;
}}
.slide-note {{
  font-size: 20px;
  color: {text_secondary};
  background: {card_bg};
  padding: 18px 22px;
  border-radius: 18px;
  border: 1px solid {card_border};
}}
.slide-footer {{
  display: flex;
  gap: 12px;
  align-items: center;
  margin-top: auto;
  padding-top: 12px;
}}
.badge {{
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 16px;
  font-weight: 600;
  padding: 10px 16px;
  border-radius: 999px;
  background: {accent_soft};
  color: {text_primary};
  border: 1px solid {card_border};
  text-transform: uppercase;
  letter-spacing: 0.08em;
}}
.badge::before {{
  content: "";
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: {accent};
}}
.meta-note {{
  font-size: 16px;
  color: {muted};
}}
</style>
</head>
<body>
<div class="slide-canvas">
  <div class="slide-layer">
    <header class="slide-heading">
      <h1 class="slide-title">{title}</h1>
      {subtitle_block}
    </header>
    <main class="slide-main {layout_class}">
      {body}
    </main>
    {footer_block}
  </div>
</div>
</body>
</html>
"""


def build_slide_html(slide_data: Dict[str, Any], generated_content: Dict[str, Any]) -> str:
    """Compose a slide HTML document from structured content."""

    if not isinstance(generated_content, dict):
        logger.warning("Generated content is not a dict. Using fallback structure for slide body.")
        generated_content = {"content": generated_content}

    theme = THEME_PRESETS.get(int(slide_data.get("template", 3) or 3), DEFAULT_THEME)
    layout = slide_data.get("layout", "title_bullets")

    title = clamp_text(
        generated_content.get("title")
        or slide_data.get("title")
        or "Слайд",
        90,
    )
    subtitle_text = clamp_text(
        generated_content.get("subtitle")
        or slide_data.get("subtitle")
        or slide_data.get("section"),
        140,
    )
    description_text = clamp_text(
        generated_content.get("description")
        or generated_content.get("summary")
        or slide_data.get("description"),
        220,
    )

    body_html = render_layout(layout, generated_content)

    footer_badges: List[str] = []
    attachment = slide_data.get("attachment_type")
    if attachment and attachment != "none":
        footer_badges.append(normalize_badge_text(attachment))

    if slide_data.get("category"):
        footer_badges.append(normalize_badge_text(slide_data["category"]))

    if generated_content.get("tagline"):
        footer_badges.append(normalize_badge_text(generated_content["tagline"]))

    note_text = clamp_text(
        generated_content.get("note")
        or generated_content.get("insight")
        or slide_data.get("notes"),
        180,
    )

    footer_block = build_footer_block(footer_badges, note_text)

    subtitle_parts = []
    if subtitle_text:
        subtitle_parts.append(f"<p class=\"slide-subtitle\">{escape(subtitle_text)}</p>")
    if description_text:
        subtitle_parts.append(f"<p class=\"slide-description\">{escape(description_text)}</p>")
    subtitle_block = "\n".join(subtitle_parts) if subtitle_parts else ""

    html = SLIDE_BASE_TEMPLATE.format(
        page_title=escape(title or "Слайд"),
        text_primary=theme["text_primary"],
        text_secondary=theme["text_secondary"],
        muted=theme["muted"],
        background=theme["background"],
        overlay=theme["overlay"],
        accent=theme["accent"],
        accent_soft=theme["accent_soft"],
        card_bg=theme["card_bg"],
        card_border=theme["card_border"],
        title=escape(title or ""),
        subtitle_block=subtitle_block,
        layout_class=f"layout-{layout.replace('_', '-')}" if layout else "",
        body=body_html,
        footer_block=footer_block,
    )

    logger.debug("Built slide HTML for layout '%s'", layout)
    return html


def render_layout(layout: str, content: Dict[str, Any]) -> str:
    """Render layout-specific HTML blocks."""

    builders = {
        "title_bullets": render_title_bullets,
        "bullets": render_title_bullets,
        "two_column": render_two_column,
        "comparison": render_two_column,
        "diagram": render_diagram,
        "process": render_diagram,
        "chart": render_chart,
        "graph": render_chart,
    }

    builder = builders.get(layout, render_generic)
    try:
        return builder(content)
    except Exception as exc:  # pragma: no cover - safety net
        logger.error("Failed to render layout '%s': %s", layout, exc)
        return render_generic(content)


def render_title_bullets(content: Dict[str, Any]) -> str:
    bullets = normalize_list(
        content.get("bullets")
        or content.get("points")
        or content.get("content")
        or content.get("items")
    )

    if not bullets:
        bullets = ["Добавьте ключевые факты из структуры проекта"]

    bullet_html = "".join(
        f"<li><span class=\"bullet-icon\"></span><span class=\"bullet-text\">{escape(clamp_text(point, 170))}</span></li>"
        for point in bullets[:6]
    )

    note = clamp_text(
        content.get("conclusion") or content.get("insight") or content.get("summary"),
        200,
    )
    note_html = f"<div class=\"slide-note\">{escape(note)}</div>" if note else ""

    return f"<section class=\"bullet-section\"><ul class=\"bullet-list\">{bullet_html}</ul>{note_html}</section>"


def render_two_column(content: Dict[str, Any]) -> str:
    left = content.get("left_column") or content.get("left") or {}
    right = content.get("right_column") or content.get("right") or {}

    if not isinstance(left, dict):
        left = {"items": left}
    if not isinstance(right, dict):
        right = {"items": right}

    left_items = normalize_list(left.get("items") or left.get("bullets") or left.get("points"))
    right_items = normalize_list(right.get("items") or right.get("bullets") or right.get("points"))

    if not left_items and not right_items:
        return render_title_bullets(content)

    left_title = clamp_text(left.get("header") or left.get("title") or "Основные факты", 64)
    right_title = clamp_text(right.get("header") or right.get("title") or "Детали", 64)

    left_html = "".join(f"<li>{escape(clamp_text(item, 140))}</li>" for item in left_items[:6]) or "<li>Добавьте данные</li>"
    right_html = "".join(f"<li>{escape(clamp_text(item, 140))}</li>" for item in right_items[:6]) or "<li>Добавьте данные</li>"

    return (
        "<section class=\"columns\">"
        f"<div class=\"column\"><h3 class=\"column-title\">{escape(left_title)}</h3><ul class=\"column-list\">{left_html}</ul></div>"
        f"<div class=\"column\"><h3 class=\"column-title\">{escape(right_title)}</h3><ul class=\"column-list\">{right_html}</ul></div>"
        "</section>"
    )


def render_diagram(content: Dict[str, Any]) -> str:
    raw_nodes: Sequence[Any] = content.get("nodes") or content.get("steps") or content.get("stages") or []

    nodes: List[str] = []
    for node in raw_nodes:
        if isinstance(node, dict):
            label = node.get("label") or node.get("title") or node.get("text")
        else:
            label = node
        label = clamp_text(label, 140)
        if label:
            nodes.append(label)

    if not nodes:
        nodes = normalize_list(content.get("bullets") or content.get("content"))

    if not nodes:
        return render_title_bullets(content)

    pieces: List[str] = []
    for idx, label in enumerate(nodes[:6], start=1):
        pieces.append(
            f"<div class=\"diagram-node\"><span class=\"diagram-index\">{idx}</span><span>{escape(label)}</span></div>"
        )
        if idx < min(len(nodes), 6):
            pieces.append("<span class=\"diagram-arrow\"></span>")

    note = clamp_text(content.get("explanation") or content.get("summary"), 200)
    note_html = f"<div class=\"slide-note\">{escape(note)}</div>" if note else ""

    return f"<section class=\"diagram-section\"><div class=\"diagram-flow\">{''.join(pieces)}</div>{note_html}</section>"


def render_chart(content: Dict[str, Any]) -> str:
    data_points = content.get("data") or content.get("series") or []

    if isinstance(data_points, dict):
        data_points = data_points.get("values") or data_points.get("items") or []

    rows = []
    for point in data_points:
        if isinstance(point, dict):
            label = clamp_text(point.get("label") or point.get("category") or point.get("name"), 80)
            raw_value = point.get("value")
        else:
            label = clamp_text(point, 80)
            raw_value = None

        value_number = try_parse_number(raw_value)
        rows.append((label or "Категория", value_number, raw_value))

    if not rows:
        return render_title_bullets(content)

    max_value = max((abs(value) for _, value, _ in rows if value is not None), default=1)

    row_html = []
    for label, value, raw_value in rows[:6]:
        value_fraction = 0.0
        if value is not None and max_value:
            value_fraction = max(0.0, min(1.0, abs(value) / max_value))
        display_value = raw_value if raw_value is not None else f"{value:.2f}" if value is not None else "—"
        row_html.append(
            "<div class=\"chart-row\">"
            f"<span class=\"chart-label\">{escape(label)}</span>"
            "<div class=\"chart-bar\">"
            f"<div class=\"chart-bar-fill\" style=\"--value: {value_fraction:.4f};\"></div>"
            f"<span class=\"chart-value\">{escape(str(display_value))}</span>"
            "</div>"
            "</div>"
        )

    unit = clamp_text(content.get("unit") or content.get("measurement"), 60)
    unit_html = f"<div class=\"meta-note\">Единицы измерения: {escape(unit)}</div>" if unit else ""

    insight = clamp_text(content.get("insight") or content.get("summary"), 200)
    insight_html = f"<div class=\"slide-note\">{escape(insight)}</div>" if insight else ""

    return f"<section class=\"chart-wrapper\"><div class=\"chart-grid\">{''.join(row_html)}</div>{unit_html}{insight_html}</section>"


def render_generic(content: Dict[str, Any]) -> str:
    paragraph = clamp_text(
        content.get("text")
        or content.get("content")
        or content.get("summary")
        or "Контент временно недоступен",
        220,
    )
    return f"<section class=\"bullet-section\"><div class=\"slide-note\">{escape(paragraph)}</div></section>"


def build_footer_block(badges: Iterable[str], note: str) -> str:
    badge_html = [f"<span class=\"badge\">{escape(badge)}</span>" for badge in list(badges)[:3] if badge]
    note_html = f"<span class=\"meta-note\">{escape(note)}</span>" if note else ""

    if not badge_html and not note_html:
        return ""

    return f"<footer class=\"slide-footer\">{''.join(badge_html)}{note_html}</footer>"


def normalize_badge_text(value: Any) -> str:
    text = clamp_text(value, 40)
    return text.upper() if text else ""


def clamp_text(value: Any, limit: int) -> str:
    text = sanitize_text(value)
    if not text:
        return ""
    if len(text) <= limit:
        return text
    try:
        return textwrap.shorten(text, width=limit, placeholder="…")
    except ValueError:
        return text[: max(0, limit - 1)] + "…"


def sanitize_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    text = re.sub(r"\s+", " ", text.strip())
    return text


def normalize_list(values: Any) -> List[str]:
    if isinstance(values, list):
        items = values
    elif isinstance(values, str):
        parts = re.split(r"[\n\r•\-–—]+", values)
        items = [part.strip() for part in parts if part.strip()]
    elif isinstance(values, dict):
        if "items" in values:
            return normalize_list(values["items"])
        return [sanitize_text(v) for v in values.values() if sanitize_text(v)]
    else:
        items = []

    normalized: List[str] = []
    for item in items:
        if isinstance(item, dict):
            candidate = (
                item.get("text")
                or item.get("label")
                or item.get("title")
                or item.get("description")
            )
        else:
            candidate = item
        candidate_text = clamp_text(candidate, 180)
        if candidate_text:
            normalized.append(candidate_text)
    return normalized


def try_parse_number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = sanitize_text(value)
    if not text:
        return None
    text = text.replace(" ", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None
