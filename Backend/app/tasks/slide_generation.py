"""Worker для генерации презентационных слайдов на основе структуры."""

import json
import re
from collections import defaultdict, deque
from datetime import datetime
from html import escape
from typing import Any, Dict, List, Tuple, Set, Optional

from app.core.logger import setup_logger
from app.services.viberouter import call_viberouter_with_fallback
from app.core.task_queue import task_queue
from app.core.config import Config
from app.core.ai_models import DEFAULT_MODEL as DEFAULT_AI_MODEL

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


def extract_json_object(text: str) -> Optional[str]:
    """Extract the first balanced JSON object from arbitrary text."""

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


def load_json_with_recovery(payload: str, *, context: str = "") -> Dict[str, Any]:
    """Parse JSON string, attempting to recover from stray text when possible."""

    text = (payload or "").strip()
    if not text:
        raise json.JSONDecodeError("Empty JSON payload", text, 0)

    try:
        return json.loads(text)
    except json.JSONDecodeError as first_error:
        candidate = extract_json_object(text)
        if candidate and candidate != text:
            try:
                recovered = json.loads(candidate)
                context_info = f" for {context}" if context else ""
                logger.warning(
                    "Recovered JSON%s by trimming surrounding text (original length %d, trimmed length %d)",
                    context_info,
                    len(text),
                    len(candidate),
                )
                return recovered
            except json.JSONDecodeError:
                pass
        raise first_error

BASE_SLIDE_STYLE = """
<style>
* {
    box-sizing: border-box;
}

body {
    margin: 0;
    font-family: 'Arial', 'Montserrat', 'Segoe UI', sans-serif;
    background: #a0a0a0;
    color: #0f172a;
}

.ai-slide {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
<<<<<<< ours
    gap: 32px;
    padding: 72px 88px;
    border-radius: 32px;
    box-shadow: 0 22px 48px rgba(15, 23, 42, 0.18);
=======
    gap: 28px;
    padding: 64px 72px;
    border-radius: 0;
    box-shadow: none;
>>>>>>> theirs
    overflow: hidden;
    position: relative;
    background-size: cover;
    background-position: center;
    background-repeat: no-repeat;
    isolation: isolate;
}

.ai-slide::before {
    content: "";
    position: absolute;
    inset: 0;
<<<<<<< ours
    background: rgba(255, 255, 255, 0.92);
=======
    background: rgba(255, 255, 255, 0.82);
>>>>>>> theirs
    backdrop-filter: blur(2px);
    z-index: 0;
}

.ai-slide[data-template="title"]::before {
<<<<<<< ours
    background: rgba(255, 255, 255, 0.9);
}

.ai-slide[data-template="chart"]::before {
    background: rgba(255, 255, 255, 0.95);
=======
    background: rgba(255, 255, 255, 0.78);
}

.ai-slide[data-template="chart"]::before {
    background: rgba(255, 255, 255, 0.85);
>>>>>>> theirs
}

.ai-slide > * {
    position: relative;
    z-index: 1;
}

<<<<<<< ours
.ai-slide-header h1 {
    margin: 0;
    font-size: 52px;
    line-height: 1.1;
=======
.ai-slide.layout-title {
    justify-content: center;
    align-items: flex-start;
    gap: 24px;
    padding: 72px 96px;
}

.ai-slide.layout-title .ai-slide-header {
    display: flex;
    flex-direction: column;
    gap: 12px;
}

.ai-slide.layout-title .ai-slide-header h1 {
    font-size: 62px;
    line-height: 1.05;
}

.ai-slide.layout-title .ai-slide-body {
    max-width: min(70%, 960px);
    overflow: visible;
    gap: 18px;
    padding-right: 0;
}

.ai-title-subtitle {
    font-size: 34px;
    line-height: 1.25;
    color: #1e293b;
    margin: 0;
}

.ai-title-tagline {
    font-size: 24px;
    line-height: 1.4;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: rgba(15, 23, 42, 0.78);
    margin: 0;
}

.ai-title-description {
    display: flex;
    flex-direction: column;
    gap: 12px;
}

.ai-title-description p {
    font-size: 24px;
    line-height: 1.45;
    color: #1f2937;
    margin: 0;
}

.ai-title-highlights {
    list-style: disc;
    padding-left: 26px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin: 0;
    font-size: 22px;
    line-height: 1.4;
    color: #1f2937;
}

.ai-slide-header h1 {
    margin: 0;
    font-size: 48px;
    line-height: 1.08;
>>>>>>> theirs
    font-weight: 700;
    letter-spacing: -0.01em;
    word-break: break-word;
    overflow-wrap: anywhere;
    max-width: 100%;
}

.ai-slide-body {
    flex: 1;
    display: flex;
    flex-direction: column;
<<<<<<< ours
    gap: 28px;
=======
    gap: 24px;
>>>>>>> theirs
    min-height: 0;
    min-width: 0;
    max-height: 100%;
    overflow-y: auto;
    overflow-x: hidden;
    scrollbar-gutter: stable both-edges;
    padding-right: 8px;
}

.ai-slide-body p {
    margin: 0;
<<<<<<< ours
    font-size: 28px;
    line-height: 1.5;
=======
    font-size: 26px;
    line-height: 1.45;
>>>>>>> theirs
    color: #1e293b;
    max-width: 100%;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.ai-slide-body::-webkit-scrollbar {
    width: 8px;
}

.ai-slide-body::-webkit-scrollbar-thumb {
    background: rgba(15, 23, 42, 0.25);
    border-radius: 999px;
}

.ai-slide-body::-webkit-scrollbar-track {
    background: transparent;
}

.ai-slide.density-dense {
<<<<<<< ours
    gap: 28px;
    padding: 64px 72px;
}

.ai-slide.density-compressed {
    gap: 24px;
    padding: 56px 64px;
}

.ai-slide.density-dense .ai-slide-body {
    gap: 22px;
}

.ai-slide.density-compressed .ai-slide-body {
    gap: 18px;
}

.ai-slide.density-dense .ai-slide-header h1 {
    font-size: 46px;
=======
    gap: 24px;
    padding: 56px 64px;
}

.ai-slide.density-compressed {
    gap: 20px;
    padding: 48px 56px;
}

.ai-slide.density-dense .ai-slide-body {
    gap: 20px;
}

.ai-slide.density-compressed .ai-slide-body {
    gap: 16px;
}

.ai-slide.density-dense .ai-slide-header h1 {
    font-size: 44px;
>>>>>>> theirs
}

.ai-slide.density-compressed .ai-slide-header h1 {
    font-size: 40px;
}

.ai-slide.density-dense .ai-slide-body p,
.ai-slide.density-dense .ai-bullets li,
.ai-slide.density-dense .ai-column li {
<<<<<<< ours
    font-size: 26px;
    line-height: 1.45;
=======
    font-size: 24px;
    line-height: 1.4;
>>>>>>> theirs
}

.ai-slide.density-compressed .ai-slide-body p,
.ai-slide.density-compressed .ai-bullets li,
.ai-slide.density-compressed .ai-column li {
<<<<<<< ours
    font-size: 24px;
    line-height: 1.38;
}

.ai-slide.density-compressed .ai-column h3 {
    font-size: 26px;
}

.ai-slide.density-dense .ai-column h3 {
    font-size: 28px;
}

.ai-slide.density-compressed .ai-diagram-card {
    font-size: 24px;
    line-height: 1.45;
}

.ai-slide.density-dense .ai-diagram-card {
    font-size: 25px;
}

.ai-slide.density-compressed .ai-chart-label {
    font-size: 26px;
}

.ai-slide.density-compressed .ai-chart-bar {
    min-height: 48px;
    font-size: 22px;
}

.ai-paragraphs {
    display: flex;
    flex-direction: column;
    gap: 18px;
    min-width: 0;
}

.ai-bullets {
    list-style: disc;
    padding-left: 28px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    margin: 0;
}

.ai-bullets li {
    font-size: 28px;
    line-height: 1.45;
    color: #1f2937;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.ai-two-column {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(0, 1fr));
    gap: 28px;
    align-items: stretch;
}

.ai-column {
    background: rgba(255, 255, 255, 0.82);
    border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 24px;
    padding: 28px 32px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    min-height: 0;
    min-width: 0;
    max-width: 100%;
}

.ai-column h3 {
    margin: 0;
    font-size: 30px;
    line-height: 1.3;
    color: #0f172a;
}

.ai-column ul {
    padding-left: 20px;
}

.ai-column li {
    font-size: 26px;
}

.ai-diagram {
    display: flex;
    flex-direction: column;
    gap: 16px;
}

.ai-diagram-step {
    display: flex;
    align-items: stretch;
    gap: 20px;
}

.ai-diagram-index {
    flex-shrink: 0;
    width: 48px;
    height: 48px;
    border-radius: 50%;
    background: #2563eb;
    color: #ffffff;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: 22px;
}

.ai-diagram-card {
    flex: 1;
    padding: 24px 28px;
    border-radius: 24px;
    background: rgba(255, 255, 255, 0.9);
    border: 1px solid rgba(37, 99, 235, 0.25);
    box-shadow: 0 16px 40px rgba(37, 99, 235, 0.18);
    font-size: 26px;
    line-height: 1.5;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.ai-diagram-connector {
    align-self: center;
    width: 2px;
    height: 28px;
    background: linear-gradient(180deg, rgba(37, 99, 235, 0.45), rgba(59, 130, 246, 0));
    margin-left: 24px;
}

.ai-chart {
    display: flex;
    flex-direction: column;
    gap: 22px;
}

.ai-chart-row {
    display: flex;
    gap: 24px;
    align-items: stretch;
}

.ai-chart-info {
    flex: 0 0 320px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-width: 0;
}

.ai-chart-label {
    font-size: 28px;
    font-weight: 600;
    color: #0f172a;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.ai-chart-comment {
    font-size: 24px;
    line-height: 1.4;
    color: #475569;
=======
    font-size: 22px;
    line-height: 1.35;
}

.ai-slide.density-compressed .ai-column h3 {
    font-size: 24px;
}

.ai-slide.density-dense .ai-column h3 {
    font-size: 26px;
}

.ai-slide.density-compressed .ai-diagram-card {
    font-size: 23px;
    line-height: 1.4;
}

.ai-slide.density-dense .ai-diagram-card {
    font-size: 24px;
}

.ai-slide.density-compressed .ai-chart-label {
    font-size: 24px;
}

.ai-slide.density-compressed .ai-chart-bar {
    min-height: 44px;
    font-size: 20px;
}

.ai-paragraphs {
    display: flex;
    flex-direction: column;
    gap: 18px;
    min-width: 0;
}

.ai-bullets {
    list-style: disc;
    padding-left: 28px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    margin: 0;
}

.ai-bullets li {
    font-size: 26px;
    line-height: 1.42;
    color: #1f2937;
>>>>>>> theirs
    overflow-wrap: anywhere;
    word-break: break-word;
}

<<<<<<< ours
.ai-chart-bar-wrap {
    flex: 1;
    background: rgba(15, 23, 42, 0.12);
    border-radius: 999px;
    padding: 10px;
    display: flex;
    align-items: center;
}

.ai-chart-bar {
    position: relative;
    min-height: 56px;
    border-radius: 999px;
    background: linear-gradient(90deg, #2563eb 0%, #38bdf8 100%);
    display: flex;
    align-items: center;
    justify-content: flex-end;
    padding-right: 24px;
    color: #ffffff;
    font-weight: 600;
    font-size: 24px;
    width: 8%;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.ai-chart-bar.negative {
    justify-content: flex-start;
    padding-left: 24px;
    padding-right: 16px;
    background: linear-gradient(90deg, #f97316 0%, #ef4444 100%);
}

.ai-chart-bar.zero {
    justify-content: center;
    padding: 0 20px;
    background: rgba(15, 23, 42, 0.16);
    color: #0f172a;
}

=======
.ai-two-column {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(0, 1fr));
    gap: 24px;
    align-items: stretch;
}

.ai-column {
    background: rgba(255, 255, 255, 0.78);
    border: 1px solid rgba(15, 23, 42, 0.16);
    border-radius: 0;
    padding: 24px 28px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-height: 0;
    min-width: 0;
    max-width: 100%;
}

.ai-column h3 {
    margin: 0;
    font-size: 30px;
    line-height: 1.3;
    color: #0f172a;
}

.ai-column ul {
    padding-left: 20px;
}

.ai-column li {
    font-size: 26px;
}

.ai-diagram {
    display: flex;
    flex-direction: column;
    gap: 16px;
}

.ai-diagram-step {
    display: flex;
    align-items: stretch;
    gap: 20px;
}

.ai-diagram-index {
    flex-shrink: 0;
    width: 48px;
    height: 48px;
    border-radius: 50%;
    background: #2563eb;
    color: #ffffff;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: 22px;
}

.ai-diagram-card {
    flex: 1;
    padding: 24px 28px;
    border-radius: 0;
    background: rgba(255, 255, 255, 0.82);
    border: 1px solid rgba(37, 99, 235, 0.25);
    box-shadow: none;
    font-size: 25px;
    line-height: 1.45;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.ai-diagram-connector {
    align-self: center;
    width: 2px;
    height: 28px;
    background: linear-gradient(180deg, rgba(37, 99, 235, 0.45), rgba(59, 130, 246, 0));
    margin-left: 24px;
}

.ai-chart {
    display: flex;
    flex-direction: column;
    gap: 22px;
}

.ai-chart-row {
    display: flex;
    gap: 24px;
    align-items: stretch;
}

.ai-chart-info {
    flex: 0 0 280px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-width: 0;
}

.ai-chart-label {
    font-size: 26px;
    font-weight: 600;
    color: #0f172a;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.ai-chart-comment {
    font-size: 22px;
    line-height: 1.38;
    color: #475569;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.ai-chart-bar-wrap {
    flex: 1;
    background: rgba(15, 23, 42, 0.12);
    border-radius: 0;
    padding: 8px;
    display: flex;
    align-items: center;
}

.ai-chart-bar {
    position: relative;
    min-height: 56px;
    border-radius: 0;
    background: linear-gradient(90deg, #2563eb 0%, #38bdf8 100%);
    display: flex;
    align-items: center;
    justify-content: flex-end;
    padding-right: 24px;
    color: #ffffff;
    font-weight: 600;
    font-size: 22px;
    width: 8%;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.ai-chart-bar.negative {
    justify-content: flex-start;
    padding-left: 24px;
    padding-right: 16px;
    background: linear-gradient(90deg, #f97316 0%, #ef4444 100%);
}

.ai-chart-bar.zero {
    justify-content: center;
    padding: 0 20px;
    background: rgba(15, 23, 42, 0.16);
    color: #0f172a;
}

>>>>>>> theirs
.ai-chart-value {
    font-variant-numeric: tabular-nums;
    width: 100%;
    text-align: right;
}

.ai-chart-bar.negative .ai-chart-value {
    text-align: left;
}

.ai-chart-bar.zero .ai-chart-value {
    text-align: center;
}

.ai-chart-unit {
    margin-left: 4px;
    font-size: 0.8em;
    opacity: 0.8;
}

.ai-chart-empty {
    font-size: 26px;
    color: #475569;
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

<<<<<<< ours

TEMPLATE_THEMES: Dict[str, Dict[str, str]] = {
    "title": {
        "background_url": "https://i.postimg.cc/qqf77WpM/image.png",
    },
    "default": {
        "background_url": "https://i.postimg.cc/43zLM9nq/image.png",
    },
    "title_bullets": {
        "background_url": "https://i.postimg.cc/43zLM9nq/image.png",
    },
    "two_column": {
        "background_url": "https://i.postimg.cc/43zLM9nq/image.png",
    },
    "chart": {
        "background_url": "https://i.postimg.cc/43zLM9nq/image.png",
    },
    "diagram": {
        "background_url": "https://i.postimg.cc/43zLM9nq/image.png",
    },
}


def resolve_template_theme(
    slide_number: int,
    layout: str,
    slide_data: Dict[str, Any],
) -> Tuple[str, Dict[str, str]]:
    """Determine which legacy background template to apply for the slide."""

    template_hint = (slide_data.get("template") or slide_data.get("template_id") or "").strip().lower()

    if slide_number == 1 and template_hint not in TEMPLATE_THEMES:
        return "title", TEMPLATE_THEMES["title"]

    if template_hint in TEMPLATE_THEMES:
        return template_hint, TEMPLATE_THEMES[template_hint]

    layout_key = (layout or "").strip().lower()
    if layout_key in TEMPLATE_THEMES:
        return layout_key, TEMPLATE_THEMES[layout_key]

=======
TEMPLATE_THEMES: Dict[str, Dict[str, str]] = {
    "title": {
        "background_url": "https://i.postimg.cc/qqf77WpM/image.png",
    },
    "default": {
        "background_url": "https://i.postimg.cc/43zLM9nq/image.png",
    },
    "title_bullets": {
        "background_url": "https://i.postimg.cc/43zLM9nq/image.png",
    },
    "two_column": {
        "background_url": "https://i.postimg.cc/43zLM9nq/image.png",
    },
    "chart": {
        "background_url": "https://i.postimg.cc/43zLM9nq/image.png",
    },
    "diagram": {
        "background_url": "https://i.postimg.cc/43zLM9nq/image.png",
    },
}


def resolve_template_theme(
    slide_number: int,
    layout: str,
    slide_data: Dict[str, Any],
) -> Tuple[str, Dict[str, str]]:
    """Determine which legacy background template to apply for the slide."""

    template_hint = (slide_data.get("template") or slide_data.get("template_id") or "").strip().lower()

    if slide_number == 1 and template_hint not in TEMPLATE_THEMES:
        return "title", TEMPLATE_THEMES["title"]

    if template_hint in TEMPLATE_THEMES:
        return template_hint, TEMPLATE_THEMES[template_hint]

    layout_key = (layout or "").strip().lower()
    if layout_key in TEMPLATE_THEMES:
        return layout_key, TEMPLATE_THEMES[layout_key]

>>>>>>> theirs
    return "default", TEMPLATE_THEMES["default"]


def format_number(value: Any) -> str:
    """Format numeric values with trimmed decimals for display."""

    try:
        if isinstance(value, bool):
            return "1" if value else "0"
        if isinstance(value, int):
            return str(value)
        if isinstance(value, float):
            if abs(value - round(value)) < 1e-6:
                return str(int(round(value)))
            return f"{value:.2f}".rstrip("0").rstrip(".")
    except Exception:
        pass

    return str(value)


def sanitize_text(value: Any) -> str:
    """Escape HTML characters and preserve intentional line breaks."""

    if value is None:
        return ""

    if isinstance(value, (int, float)):
        text = format_number(value)
    else:
        text = str(value)

    return escape(text).replace("\n", "<br/>").strip()


def ensure_list(value: Any) -> List[Any]:
    """Coerce value to list while preserving nested items."""

    if value is None:
        return []
    if isinstance(value, list):
        return list(value)
    if isinstance(value, tuple):
        return list(value)
    return [value]


def normalize_text_list(value: Any) -> List[str]:
    """Return a list of non-empty text fragments."""

    normalized: List[str] = []
    for item in ensure_list(value):
        if item is None:
            continue
        text = str(item).strip()
        if text:
            normalized.append(text)
    return normalized


def parse_numeric_value(value: Any):
    """Parse numeric values from strings, returning float or None."""

    if isinstance(value, (int, float)):
        return float(value)

    if isinstance(value, str):
        normalized = value.replace(",", ".")
        match = re.search(r"[-+]?\d*\.?\d+", normalized)
        if match:
            try:
                return float(match.group(0))
            except ValueError:
                return None

    return None


def order_diagram_nodes(nodes: List[Dict[str, Any]], connections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return nodes sorted according to connections, preserving originals as fallback."""

    if not nodes:
        return []

    id_map: Dict[str, Dict[str, Any]] = {}
    for idx, node in enumerate(nodes):
        node_id = node.get("id") or node.get("label") or idx
        node_id_str = str(node_id)
        enriched = dict(node)
        enriched["id"] = node_id_str
        id_map[node_id_str] = enriched

    adjacency: defaultdict[str, set[str]] = defaultdict(set)
    indegree: Dict[str, int] = {node_id: 0 for node_id in id_map}

    for connection in connections:
        src = connection.get("from") or connection.get("source") or connection.get("start")
        dst = connection.get("to") or connection.get("target") or connection.get("end")
        if src is None or dst is None:
            continue

        src_id = str(src)
        dst_id = str(dst)

        if src_id not in id_map or dst_id not in id_map:
            continue

        if dst_id not in adjacency[src_id]:
            adjacency[src_id].add(dst_id)
            indegree[dst_id] += 1

    queue: deque[str] = deque([node_id for node_id, deg in indegree.items() if deg == 0])
    ordered_ids: List[str] = []
    visited: set[str] = set()

    while queue:
        node_id = queue.popleft()
        if node_id in visited:
            continue
        visited.add(node_id)
        ordered_ids.append(node_id)

        for neighbor in adjacency.get(node_id, set()):
            indegree[neighbor] -= 1
            if indegree[neighbor] <= 0:
                queue.append(neighbor)
<<<<<<< ours

    for node_id in id_map:
        if node_id not in visited:
            ordered_ids.append(node_id)

    return [id_map[node_id] for node_id in ordered_ids]


def split_label_description(text: str) -> Tuple[str, str]:
    """Split a diagram node string into label and description parts."""

    if not text:
        return "", ""

    normalized = str(text).strip()
    if not normalized:
        return "", ""

=======

    for node_id in id_map:
        if node_id not in visited:
            ordered_ids.append(node_id)

    return [id_map[node_id] for node_id in ordered_ids]


def split_label_description(text: str) -> Tuple[str, str]:
    """Split a diagram node string into label and description parts."""

    if not text:
        return "", ""

    normalized = str(text).strip()
    if not normalized:
        return "", ""

>>>>>>> theirs
    separators = [":", " – ", " — ", " - ", " —", " –", "—", "–"]
    for separator in separators:
        if separator in normalized:
            left, right = normalized.split(separator, 1)
            left = left.strip()
            right = right.strip()
            if left and right:
                return left, right

    return normalized, ""


def infer_diagram_from_source(content_items: List[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Derive diagram nodes and connections from linear content."""

    nodes: List[Dict[str, Any]] = []
    connections: List[Dict[str, Any]] = []
    seen: Dict[str, str] = {}
    link_keys: Set[str] = set()
    next_id = 1
    last_node_id: Optional[str] = None
    chain_pattern = re.compile(r"\s*(?:->|→|➝|➡|➔)\s*")

    def add_connection(src: Optional[str], dst: Optional[str]):
        if not src or not dst or src == dst:
            return
        key = f"{src}->{dst}"
        if key not in link_keys:
            link_keys.add(key)
            connections.append({"from": src, "to": dst})

    def register_node(label: str, description: str) -> str:
        nonlocal next_id
        clean_label = (label or "").strip()
        clean_description = (description or "").strip()
        if not clean_label:
            clean_label = f"Шаг {next_id}"
        key = f"{clean_label.lower()}|{clean_description.lower()}"
        if key in seen:
            return seen[key]
        node_id = str(next_id)
        next_id += 1
        entry: Dict[str, Any] = {"id": node_id, "label": clean_label}
        if clean_description:
            entry["description"] = clean_description
        nodes.append(entry)
        seen[key] = node_id
        return node_id

    for raw_item in content_items:
        if not raw_item:
            continue
        text = str(raw_item).strip()
        if not text:
            continue

        segments = [segment for segment in chain_pattern.split(text) if segment.strip()]
        if len(segments) > 1:
            first_node_id: Optional[str] = None
            previous_local: Optional[str] = None
            for segment in segments:
                label, description = split_label_description(segment)
                node_id = register_node(label, description)
                if first_node_id is None:
                    first_node_id = node_id
                if previous_local and previous_local != node_id:
                    add_connection(previous_local, node_id)
                previous_local = node_id
            if last_node_id and first_node_id and last_node_id != first_node_id:
                add_connection(last_node_id, first_node_id)
            last_node_id = previous_local or last_node_id
        else:
            label, description = split_label_description(text)
            node_id = register_node(label, description)
            if last_node_id and last_node_id != node_id:
                add_connection(last_node_id, node_id)
            last_node_id = node_id

        if next_id > 16:
            break

    return nodes, connections


def classify_density(layout: str, content: Dict[str, Any]) -> str:
    """Estimate content density to adjust typography automatically."""

    layout = layout or "title_bullets"
<<<<<<< ours
=======
    if layout == "title":
        return "comfortable"
>>>>>>> theirs
    char_count = 0
    block_count = 0

    def accumulate(value: Any):
        nonlocal char_count, block_count
        if value is None:
            return
        text = str(value).strip()
        if not text:
            return
        char_count += len(text)
        block_count += 1

    if layout == "title_bullets":
        for item in content.get("bullets", []):
            accumulate(item)
        for note in content.get("notes", []):
            accumulate(note)
    elif layout == "two_column":
        for column in content.get("columns", []):
            accumulate(column.get("header"))
            for item in column.get("items", []):
                accumulate(item)
        for note in content.get("notes", []):
            accumulate(note)
    elif layout == "chart":
        for row in content.get("rows", []):
            accumulate(row.get("label"))
            accumulate(row.get("display_value") or row.get("value"))
            accumulate(row.get("comment"))
        for note in content.get("notes", []):
            accumulate(note)
    elif layout == "diagram":
        for step in content.get("steps", []):
            accumulate(step.get("text"))
        for note in content.get("notes", []):
            accumulate(note)
    else:
        for paragraph in content.get("paragraphs", []):
            accumulate(paragraph)

    if char_count == 0:
        return "comfortable"

    avg_length = char_count / max(block_count, 1)

<<<<<<< ours
    if char_count > 1800 or avg_length > 220 or block_count > 16:
        return "compressed"
    if char_count > 1200 or avg_length > 170 or block_count > 10:
=======
    if char_count > 1500 or avg_length > 200 or block_count > 14:
        return "compressed"
    if char_count > 1000 or avg_length > 160 or block_count > 9:
>>>>>>> theirs
        return "dense"
    return "comfortable"


def convert_content_to_layout_model(
    layout: str,
    generated_content: Dict[str, Any],
    slide_data: Dict[str, Any],
) -> Dict[str, Any]:
    """Normalize generated content to a structured representation for rendering."""

    fallback_content = slide_data.get("content", [])
    layout = layout or "title_bullets"

<<<<<<< ours
=======
    if layout == "title":
        subtitle = str(
            generated_content.get("subtitle")
            or slide_data.get("subtitle")
            or ""
        ).strip()
        tagline = str(
            generated_content.get("tagline")
            or generated_content.get("call_to_action")
            or slide_data.get("tagline")
            or ""
        ).strip()

        description_items = normalize_text_list(
            generated_content.get("description")
            or generated_content.get("summary")
            or slide_data.get("description")
        )

        highlights = normalize_text_list(
            generated_content.get("highlights")
            or generated_content.get("bullets")
            or generated_content.get("key_points")
        )
        if not highlights:
            highlights = normalize_text_list(fallback_content)

        return {
            "subtitle": subtitle,
            "tagline": tagline,
            "description": description_items,
            "highlights": highlights,
        }

>>>>>>> theirs
    if layout == "title_bullets":
        bullets = normalize_text_list(
            generated_content.get("bullets") or generated_content.get("content")
        )
        if not bullets:
            bullets = normalize_text_list(fallback_content)

        notes = normalize_text_list(
            generated_content.get("notes")
            or generated_content.get("summary")
            or generated_content.get("insights")
        )

        return {
            "bullets": bullets,
            "notes": notes,
        }

    if layout == "two_column":
        left_src = generated_content.get("left_column") or {}
        right_src = generated_content.get("right_column") or {}

        left_items = normalize_text_list(left_src.get("items") or left_src.get("content"))
        right_items = normalize_text_list(right_src.get("items") or right_src.get("content"))

        if not left_items and not right_items:
            fallback_items = normalize_text_list(fallback_content)
            split_index = max(1, len(fallback_items) // 2) if fallback_items else 0
            left_items = fallback_items[:split_index]
            right_items = fallback_items[split_index:]

        return {
            "columns": [
                {
                    "header": left_src.get("header") or "Ключевые факты",
                    "items": left_items,
                },
                {
                    "header": right_src.get("header") or "Подробности",
                    "items": right_items,
                },
            ],
            "notes": normalize_text_list(
                generated_content.get("notes")
                or generated_content.get("summary")
                or generated_content.get("insights")
            ),
        }

    if layout == "chart":
        data_items = generated_content.get("data")
        if not isinstance(data_items, list) or not data_items:
            data_items = [
                {"label": item, "value": parse_numeric_value(item) or 0.0, "comment": ""}
                for item in normalize_text_list(fallback_content)
            ]

        rows = []
        max_magnitude = 0.0
        for idx, item in enumerate(data_items):
            if isinstance(item, dict):
                label = item.get("label") or item.get("title") or f"Показатель {idx + 1}"
                comment = item.get("comment") or item.get("description") or item.get("details") or ""
                value = parse_numeric_value(item.get("value"))
                if value is None:
                    value = parse_numeric_value(comment) or 0.0
            else:
                label = item
                comment = ""
                value = parse_numeric_value(item) or 0.0

            value = float(value or 0.0)
            magnitude = abs(value)
            max_magnitude = max(max_magnitude, magnitude)
            rows.append(
                {
                    "label": str(label),
                    "value": value,
                    "comment": str(comment),
                    "_magnitude": magnitude,
                    "direction": "negative" if value < 0 else "positive",
                }
            )

        if max_magnitude == 0:
            max_magnitude = 1.0

        for row in rows:
            magnitude = row.pop("_magnitude", 0.0)
            percent = (magnitude / max_magnitude) * 100 if max_magnitude else 0.0
            if magnitude > 0:
                percent = max(12.0, percent)
            row["percent"] = min(100.0, percent if magnitude > 0 else 0.0)
            row["display_value"] = format_number(row["value"])

        return {
            "chart_type": generated_content.get("chart_type", "bar"),
            "unit": (generated_content.get("unit") or "").strip(),
            "rows": rows,
            "notes": normalize_text_list(
                generated_content.get("insights")
                or generated_content.get("summary")
                or generated_content.get("notes")
            ),
        }

    if layout == "diagram":
        source_items = normalize_text_list(
            generated_content.get("content")
            or slide_data.get("diagram")
            or fallback_content
        )

        inferred_nodes, inferred_connections = infer_diagram_from_source(source_items)

        raw_nodes = generated_content.get("nodes") if isinstance(generated_content.get("nodes"), list) else []
        sanitized_nodes: List[Dict[str, Any]] = []
        if raw_nodes:
            for idx, node in enumerate(raw_nodes):
                label = node.get("label") or node.get("title") or node.get("text") or ""
                description = node.get("description") or node.get("details") or ""
                node_id = str(node.get("id") or node.get("key") or node.get("label") or idx + 1)
                entry: Dict[str, Any] = {"id": node_id, "label": str(label).strip() or f"Шаг {idx + 1}"}
                description_text = str(description).strip()
                if description_text:
                    entry["description"] = description_text
                sanitized_nodes.append(entry)

        if not sanitized_nodes:
            sanitized_nodes = inferred_nodes

        raw_connections = generated_content.get("connections") if isinstance(generated_content.get("connections"), list) else []
        sanitized_connections: List[Dict[str, Any]] = []
        if raw_connections:
            seen_links: Set[Tuple[str, str]] = set()
            for connection in raw_connections:
                src = connection.get("from") or connection.get("source") or connection.get("start")
                dst = connection.get("to") or connection.get("target") or connection.get("end")
                if src is None or dst is None:
                    continue
                link = (str(src), str(dst))
                if link[0] == link[1] or link in seen_links:
                    continue
                seen_links.add(link)
                sanitized_connections.append({"from": link[0], "to": link[1]})

        if not sanitized_connections:
            sanitized_connections = inferred_connections

        if sanitized_nodes and not sanitized_connections and len(sanitized_nodes) > 1:
            sanitized_connections = [
                {"from": sanitized_nodes[idx]["id"], "to": sanitized_nodes[idx + 1]["id"]}
                for idx in range(len(sanitized_nodes) - 1)
            ]

        ordered_nodes = order_diagram_nodes(sanitized_nodes, sanitized_connections)
        if not ordered_nodes and inferred_nodes:
            sanitized_nodes = inferred_nodes
            sanitized_connections = inferred_connections
            ordered_nodes = order_diagram_nodes(sanitized_nodes, sanitized_connections)

        steps: List[Dict[str, Any]] = []
        for idx, node in enumerate(ordered_nodes):
            label = node.get("label") or node.get("title") or node.get("text") or ""
            description = node.get("description") or node.get("details") or ""
            text = str(label).strip()
            description_text = str(description).strip()
            if description_text:
                if description_text not in text:
                    text = f"{text}. {description_text}" if text else description_text
            steps.append({"index": idx + 1, "text": text or f"Шаг {idx + 1}"})

        if not steps:
            steps = [
                {"index": idx + 1, "text": text}
                for idx, text in enumerate(source_items)
            ]

        flow_nodes: List[Dict[str, Any]] = []
        for idx, node in enumerate(sanitized_nodes):
            label = str(node.get("label") or node.get("title") or node.get("text") or "").strip()
            if not label:
                continue
            node_id = str(node.get("id") or node.get("key") or idx + 1)
            entry: Dict[str, Any] = {"id": node_id, "label": label}
            description = str(node.get("description") or node.get("details") or "").strip()
            if description:
                entry["description"] = description
            flow_nodes.append(entry)

        flow_connections: List[Dict[str, Any]] = []
        seen_links: Set[Tuple[str, str]] = set()
        for connection in sanitized_connections:
            src = connection.get("from") or connection.get("source") or connection.get("start")
            dst = connection.get("to") or connection.get("target") or connection.get("end")
            if src is None or dst is None:
                continue
            link = (str(src), str(dst))
            if link[0] == link[1] or link in seen_links:
                continue
            seen_links.add(link)
            flow_connections.append({"from": link[0], "to": link[1]})

        if flow_nodes and not flow_connections and len(flow_nodes) > 1:
            for idx in range(len(flow_nodes) - 1):
                flow_connections.append({
                    "from": flow_nodes[idx]["id"],
                    "to": flow_nodes[idx + 1]["id"],
                })

        return {
            "diagram_type": generated_content.get("diagram_type", "flowchart"),
            "steps": steps,
            "flow": {
                "nodes": flow_nodes,
                "connections": flow_connections,
            },
            "notes": normalize_text_list(
                generated_content.get("notes") or generated_content.get("insights")
            ),
        }

    return {
        "paragraphs": normalize_text_list(
            generated_content.get("content") or fallback_content
<<<<<<< ours
=======
        )
    }


def render_paragraphs(items: List[str]) -> str:
    """Render paragraphs as HTML blocks."""

    if not items:
        return ""

    paragraphs = [f"<p>{sanitize_text(item)}</p>" for item in items if item]
    if not paragraphs:
        return ""

    return f"<div class=\"ai-paragraphs\">{''.join(paragraphs)}</div>"


def render_title_slide_block(data: Dict[str, Any]) -> str:
    """Render the title slide content block."""

    parts: List[str] = []

    subtitle = str(data.get("subtitle") or "").strip()
    if subtitle:
        parts.append(f"<p class=\"ai-title-subtitle\">{sanitize_text(subtitle)}</p>")

    tagline = str(data.get("tagline") or "").strip()
    if tagline:
        parts.append(f"<p class=\"ai-title-tagline\">{sanitize_text(tagline)}</p>")

    description_items = data.get("description")
    if isinstance(description_items, str):
        description_items = [description_items]
    if isinstance(description_items, list):
        description_html = [
            f"<p>{sanitize_text(item)}</p>"
            for item in description_items
            if isinstance(item, str) and item.strip()
        ]
        if description_html:
            parts.append("<div class=\"ai-title-description\">" + "".join(description_html) + "</div>")

    highlight_items = data.get("highlights")
    if isinstance(highlight_items, str):
        highlight_items = [highlight_items]
    if isinstance(highlight_items, list):
        highlight_html = [
            f"<li>{sanitize_text(item)}</li>"
            for item in highlight_items
            if isinstance(item, str) and item.strip()
        ]
        if highlight_html:
            parts.append("<ul class=\"ai-title-highlights\">" + "".join(highlight_html) + "</ul>")

    if not parts:
        parts.append("<p class=\"ai-chart-empty\">Добавьте описание для титульного слайда</p>")

    return "".join(parts)


def render_title_bullets_block(data: Dict[str, Any]) -> str:
    bullets = data.get("bullets") or []
    notes = data.get("notes") or []

    parts: List[str] = []

    if bullets:
        parts.append(
            "<ul class=\"ai-bullets\">"
            + "".join(f"<li>{sanitize_text(item)}</li>" for item in bullets)
            + "</ul>"
>>>>>>> theirs
        )
    }


def render_paragraphs(items: List[str]) -> str:
    """Render paragraphs as HTML blocks."""

    if not items:
        return ""

    paragraphs = [f"<p>{sanitize_text(item)}</p>" for item in items if item]
    if not paragraphs:
        return ""

    return f"<div class=\"ai-paragraphs\">{''.join(paragraphs)}</div>"


def render_title_bullets_block(data: Dict[str, Any]) -> str:
    bullets = data.get("bullets") or []
    notes = data.get("notes") or []

    parts: List[str] = []

    if bullets:
        parts.append(
            "<ul class=\"ai-bullets\">"
            + "".join(f"<li>{sanitize_text(item)}</li>" for item in bullets)
            + "</ul>"
        )

    if notes:
        parts.append(render_paragraphs(notes))

    if not parts:
        parts.append("<p class=\"ai-chart-empty\">Нет данных для отображения</p>")

    return "".join(parts)


def render_two_column_block(data: Dict[str, Any]) -> str:
    columns_html: List[str] = []

<<<<<<< ours
=======
    if notes:
        parts.append(render_paragraphs(notes))

    if not parts:
        parts.append("<p class=\"ai-chart-empty\">Нет данных для отображения</p>")

    return "".join(parts)


def render_two_column_block(data: Dict[str, Any]) -> str:
    columns_html: List[str] = []

>>>>>>> theirs
    for column in data.get("columns", []):
        column_parts: List[str] = []
        header = column.get("header")
        if header:
            column_parts.append(f"<h3>{sanitize_text(header)}</h3>")

        items = column.get("items") or []
        if items:
            column_parts.append(
                "<ul class=\"ai-bullets\">"
                + "".join(f"<li>{sanitize_text(item)}</li>" for item in items)
                + "</ul>"
            )
        else:
            column_parts.append("<p class=\"ai-chart-empty\">Нет элементов</p>")

        columns_html.append(f"<div class=\"ai-column\">{''.join(column_parts)}</div>")

    body_html = (
        f"<div class=\"ai-two-column\">{''.join(columns_html)}</div>"
        if columns_html
        else "<p class=\"ai-chart-empty\">Нет данных для отображения</p>"
    )
<<<<<<< ours

    notes_html = render_paragraphs(data.get("notes") or [])
    return body_html + notes_html


def render_chart_block(data: Dict[str, Any]) -> str:
    rows = data.get("rows") or []
    if not rows:
        return (
            "<div class=\"ai-chart\">"
            "<p class=\"ai-chart-empty\">Нет данных для построения диаграммы</p>"
            "</div>"
        )

    unit = data.get("unit") or ""
    rows_html: List[str] = []

    for row in rows:
        percent = row.get("percent", 0.0) or 0.0
        width = max(0.0, min(100.0, percent))
        direction = row.get("direction", "positive")
        bar_classes = ["ai-chart-bar"]
        if direction == "negative":
            bar_classes.append("negative")
        extra_style = ""
        if 0 < width < 12.0:
            extra_style = " min-width: 96px;"
        if width <= 0:
            bar_classes.append("zero")
            extra_style = " min-width: 96px;"
        bar_style = f"width: {width:.2f}%;{extra_style}"
        bar_class_attr = " ".join(bar_classes)
        value_text = sanitize_text(row.get("display_value") or row.get("value"))
        if unit:
            value_text = (
                f"{value_text}<span class=\"ai-chart-unit\">{sanitize_text(unit)}</span>"
            )

        comment_html = (
            f"<div class=\"ai-chart-comment\">{sanitize_text(row.get('comment'))}</div>"
            if row.get("comment")
            else ""
        )

        rows_html.append(
            (
                "<div class=\"ai-chart-row\">"
                f"<div class=\"ai-chart-info\"><div class=\"ai-chart-label\">{sanitize_text(row.get('label'))}</div>"
                f"{comment_html}</div>"
                f"<div class=\"ai-chart-bar-wrap\"><div class=\"{bar_class_attr}\" style=\"{bar_style}\"><span class=\"ai-chart-value\">{value_text}</span></div></div>"
                "</div>"
            )
        )

    notes_html = render_paragraphs(data.get("notes") or [])
    return f"<div class=\"ai-chart\">{''.join(rows_html)}{notes_html}</div>"

=======

    notes_html = render_paragraphs(data.get("notes") or [])
    return body_html + notes_html
>>>>>>> theirs

def render_diagram_block(data: Dict[str, Any]) -> str:
    steps = data.get("steps") or []
    if not steps:
        return (
            "<div class=\"ai-diagram\">"
            "<p class=\"ai-chart-empty\">Нет данных для диаграммы</p>"
            "</div>"
        )

    parts: List[str] = []
    total = len(steps)
    for idx, step in enumerate(steps):
        parts.append(
            "<div class=\"ai-diagram-step\">"
            f"<div class=\"ai-diagram-index\">{sanitize_text(step.get('index') or idx + 1)}</div>"
            f"<div class=\"ai-diagram-card\">{sanitize_text(step.get('text'))}</div>"
            "</div>"
        )
        if idx < total - 1:
            parts.append("<div class=\"ai-diagram-connector\"></div>")

<<<<<<< ours
=======
def render_chart_block(data: Dict[str, Any]) -> str:
    rows = data.get("rows") or []
    if not rows:
        return (
            "<div class=\"ai-chart\">"
            "<p class=\"ai-chart-empty\">Нет данных для построения диаграммы</p>"
            "</div>"
        )

    unit = data.get("unit") or ""
    rows_html: List[str] = []

    for row in rows:
        percent = row.get("percent", 0.0) or 0.0
        width = max(0.0, min(100.0, percent))
        direction = row.get("direction", "positive")
        bar_classes = ["ai-chart-bar"]
        if direction == "negative":
            bar_classes.append("negative")
        extra_style = ""
        if 0 < width < 12.0:
            extra_style = " min-width: 96px;"
        if width <= 0:
            bar_classes.append("zero")
            extra_style = " min-width: 96px;"
        bar_style = f"width: {width:.2f}%;{extra_style}"
        bar_class_attr = " ".join(bar_classes)
        value_text = sanitize_text(row.get("display_value") or row.get("value"))
        if unit:
            value_text = (
                f"{value_text}<span class=\"ai-chart-unit\">{sanitize_text(unit)}</span>"
            )

        comment_html = (
            f"<div class=\"ai-chart-comment\">{sanitize_text(row.get('comment'))}</div>"
            if row.get("comment")
            else ""
        )

        rows_html.append(
            (
                "<div class=\"ai-chart-row\">"
                f"<div class=\"ai-chart-info\"><div class=\"ai-chart-label\">{sanitize_text(row.get('label'))}</div>"
                f"{comment_html}</div>"
                f"<div class=\"ai-chart-bar-wrap\"><div class=\"{bar_class_attr}\" style=\"{bar_style}\"><span class=\"ai-chart-value\">{value_text}</span></div></div>"
                "</div>"
            )
        )

    notes_html = render_paragraphs(data.get("notes") or [])
    return f"<div class=\"ai-chart\">{''.join(rows_html)}{notes_html}</div>"


def render_diagram_block(data: Dict[str, Any]) -> str:
    steps = data.get("steps") or []
    if not steps:
        return (
            "<div class=\"ai-diagram\">"
            "<p class=\"ai-chart-empty\">Нет данных для диаграммы</p>"
            "</div>"
        )

    parts: List[str] = []
    total = len(steps)
    for idx, step in enumerate(steps):
        parts.append(
            "<div class=\"ai-diagram-step\">"
            f"<div class=\"ai-diagram-index\">{sanitize_text(step.get('index') or idx + 1)}</div>"
            f"<div class=\"ai-diagram-card\">{sanitize_text(step.get('text'))}</div>"
            "</div>"
        )
        if idx < total - 1:
            parts.append("<div class=\"ai-diagram-connector\"></div>")

>>>>>>> theirs
    notes_html = render_paragraphs(data.get("notes") or [])
    return f"<div class=\"ai-diagram\">{''.join(parts)}</div>{notes_html}"


def render_generic_block(data: Dict[str, Any]) -> str:
    paragraphs_html = render_paragraphs(data.get("paragraphs") or [])
    if not paragraphs_html:
        return "<p class=\"ai-chart-empty\">Контент не найден</p>"
    return paragraphs_html


def render_slide_html(
    slide_data: Dict[str, Any],
    normalized_content: Dict[str, Any],
    slide_number: int,
    density: str,
) -> str:
    """Render slide HTML using the normalized layout description."""

    layout = slide_data.get("layout", "title_bullets")
    title_text = str(slide_data.get("title") or normalized_content.get("title") or "").strip()
    title_display = sanitize_text(title_text) or "&nbsp;"
    title_plain = escape(title_text) if title_text else "Slide"

    density = (density or "comfortable").strip().lower()
    allowed_density = {"comfortable", "dense", "compressed"}
    density_class = density if density in allowed_density else "comfortable"
    section_classes = ["ai-slide", f"layout-{escape(layout)}", f"density-{density_class}"]
    template_key, template_theme = resolve_template_theme(slide_number, layout, slide_data)
    section_attributes = [
        f"class=\"{' '.join(section_classes)}\"",
        f"data-density=\"{density_class}\"",
        f"data-template=\"{template_key}\"",
    ]

    background_url = template_theme.get("background_url")
    if background_url:
        safe_background = escape(background_url, quote=True)
        section_attributes.append(
            f"style=\"background-image: url('{safe_background}')\""
        )

    section_open = "<section {}>".format(' '.join(section_attributes))

<<<<<<< ours
    if layout == "title_bullets":
=======
    if layout == "title":
        body_html = render_title_slide_block(normalized_content)
    elif layout == "title_bullets":
>>>>>>> theirs
        body_html = render_title_bullets_block(normalized_content)
    elif layout == "two_column":
        body_html = render_two_column_block(normalized_content)
    elif layout == "chart":
        body_html = render_chart_block(normalized_content)
    elif layout == "diagram":
        body_html = render_diagram_block(normalized_content)
    else:
        body_html = render_generic_block(normalized_content)

    return "".join(
        [
            "<!DOCTYPE html>",
            "<html>",
            "<head>",
            "<meta charset=\"utf-8\"/>",
            f"<title>{title_plain}</title>",
            BASE_SLIDE_STYLE,
            "</head>",
            "<body>",
            section_open,
            "<header class=\"ai-slide-header\">",
            f"<h1>{title_display}</h1>",
            "</header>",
            "<div class=\"ai-slide-body\">",
            body_html,
            "</div>",
            "</section>",
            "</body>",
            "</html>",
        ]
    )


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
    if layout_type == "title":
        system_prompt += """{
  "title": "Заголовок презентации",
  "subtitle": "Раскрой ключевой контекст и выгоды (минимум 2 предложения, 220-300 символов)",
  "tagline": "Краткий слоган или ключевой посыл (до 140 символов)",
  "description": [
    "Первый абзац с ситуацией, целями и основными цифрами (3 предложения, обязательно конкретные данные)",
    "Второй абзац с ожидаемыми эффектами, командами и следующими шагами (минимум 3 предложения)"
  ],
  "highlights": [
    "Первый ключевой результат или метрика (2 предложения)",
    "Второй ключевой вывод с указанием влияния (2 предложения)",
    "Третий пункт с рекомендацией или CTA (2 предложения)"
  ]
}
```"""
    elif layout_type == "title_bullets":
        system_prompt += """{
  "title": "Заголовок слайда",
  "bullets": [
    "Развернутый тезис с ключевой мыслью и уточняющим фактом (2-3 предложения, 220-320 символов, обязательно конкретные цифры)",
    "Второй тезис с дополнительными деталями, примерами и сравнениями (минимум 2 предложения)",
    "Третий тезис с конкретным выводом и указанием воздействия на показатели (2 предложения, не менее 220 символов)"
  ],
  "notes": [
    "Минимум 3 предложения с выводом, рекомендациями и указанием следующих шагов"
  ]
}
```"""
    elif layout_type == "two_column":
        system_prompt += """{
  "title": "Заголовок слайда",
  "left_column": {
    "header": "Заголовок левой колонки",
    "items": [
      "Детальный тезис с фактами, метриками и контекстом (минимум 2 предложения, 200-280 символов)",
      "Еще один насыщенный пункт с выводами и сравнением (2-3 предложения)",
      "Итоговый тезис с конкретикой и рекомендацией (не менее 220 символов)"
    ]
  },
  "right_column": {
    "header": "Заголовок правой колонки",
    "items": [
      "Детальный тезис с фактами, метриками и контекстом (минимум 2 предложения, 200-280 символов)",
      "Еще один насыщенный пункт с выводами и сравнением (2-3 предложения)",
      "Итоговый тезис с конкретикой и рекомендацией (не менее 220 символов)"
    ]
  },
  "notes": [
    "Расширенный вывод или рекомендации (минимум 3 предложения)"
  ]
}
```"""
    elif layout_type == "diagram":
        system_prompt += """{
  "title": "Заголовок диаграммы",
  "diagram_type": "flowchart",
  "nodes": [
    {"id": "1", "label": "Начало процесса", "description": "Подробное описание шага (2 предложения, укажи входы и метрики)"},
    {"id": "2", "label": "Второй этап", "description": "Ключевые действия и ответственные (минимум 2 предложения, с цифрами)"},
    {"id": "3", "label": "Результат", "description": "Измеримый эффект и влияние на показатели (2-3 предложения)"}
  ],
  "connections": [
    {"from": "1", "to": "2"},
    {"from": "2", "to": "3"}
  ],
  "notes": [
    "Главный вывод из диаграммы с рекомендациями и следующими шагами (не менее 3 предложений)"
  ]
}
```"""
    elif layout_type == "chart":
        system_prompt += """{
  "title": "Заголовок графика",
  "chart_type": "bar",
  "unit": "процентов",
  "data": [
    {"label": "Категория 1", "value": 45, "comment": "Пояснение с фактором роста и ссылкой на источник (минимум 2 предложения)"},
    {"label": "Категория 2", "value": 30, "comment": "Причина изменения показателя с детализированными метриками (2 предложения)"},
    {"label": "Категория 3", "value": 25, "comment": "Ожидаемый результат и влияние на стратегию (2-3 предложения)"}
  ],
  "insights": [
    "Основная тенденция, риски и рекомендации по данным (минимум 3 предложения)"
  ]
}
```"""
    else:
        # Дефолтный формат
        system_prompt += """{
  "title": "Заголовок слайда",
  "content": [
    "Развернутый абзац с ключевыми фактами (минимум 3 предложения, 220-320 символов, обязательны числа и источники)",
    "Дополнительная деталь с цифрами или примерами (2-3 предложения, объясни последствия и дальнейшие шаги)"
  ]
}
```"""

    system_prompt += """

ПРАВИЛА:
- Извлекай информацию ТОЛЬКО из предоставленного контекста
- Каждый пункт пиши развернуто: минимум 2-3 предложения (180-320 символов) и обязательно указывай конкретные числа или факты
- В списках держи 3-4 пункта, каждый уникальный по смыслу и без повторяющихся формулировок
- Поля "notes" или "insights" делай насыщенными: минимум 3 предложения с выводами, рисками и рекомендациями
- Для диаграмм подробно расписывай причинно-следственные связи и ответственных в каждом описании
- Для графиков указывай value ЧИСЛОМ без единиц, единицы выноси в поле "unit", комментарии привязывай к цифрам
- Используй профессиональный язык и сохраняй язык исходного контента
- Делай формулировки конкретными, избегай общих слов вроде "важно" без пояснений
- Сохраняй порядок идей из контента структуры и раскрывай каждую мысль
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
        content_json = load_json_with_recovery(
            content_str,
            context=slide_title or layout_type,
        )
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
            model = DEFAULT_AI_MODEL

        logger.info(f"Generating presentation for project {project_id} using model {model}")

        # 3. Создаем директорию для слайдов
        slides_dir = Config.PROJECTS_DIR / project_id / "slides"
        slides_dir.mkdir(parents=True, exist_ok=True)

        # 4. Генерируем каждый слайд по очереди
        total_slides = len(slides)
        manifest_slides: List[Dict[str, Any]] = []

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
            
            effective_layout = slide_data.get("layout", "title_bullets")
            if idx == 0:
                effective_layout = "title"

            effective_slide_data = {**slide_data, "layout": effective_layout}

            # Генерируем контент слайда напрямую из данных структуры
            # Контекст уже включен в структуру при её генерации
            generated_content = generate_slide_content(
<<<<<<< ours
                slide_data,
=======
                effective_slide_data,
>>>>>>> theirs
                model
            )

            if isinstance(generated_content, dict) and not generated_content.get("title"):
                generated_content["title"] = slide_title

<<<<<<< ours
            layout = slide_data.get("layout", "title_bullets")
            layout_model = convert_content_to_layout_model(layout, generated_content, slide_data)
=======
            layout = effective_slide_data.get("layout", "title_bullets")
            layout_model = convert_content_to_layout_model(layout, generated_content, effective_slide_data)
>>>>>>> theirs
            density_class = classify_density(layout, layout_model)

            final_html = render_slide_html(
                {
<<<<<<< ours
                    **slide_data,
=======
                    **effective_slide_data,
>>>>>>> theirs
                    "title": generated_content.get("title", slide_title),
                    "layout": layout,
                },
                {**layout_model, "title": generated_content.get("title", slide_title)},
                idx + 1,
                density_class,
            )

            # Сохраняем слайд
            slide_file = slide_dir / "slide.json"
            slide_content = {
                "slide_id": slide_id,
                "order": idx + 1,
                "title": generated_content.get("title", slide_title),
                "layout": layout,
                "density": density_class,
                "attachment_type": slide_data.get("attachment_type", "none"),
                "content": layout_model,
                "html": final_html,
                "status": "generated",
                "generated_at": datetime.utcnow().isoformat(),
                "source": {
                    "plan": slide_data.get("content", []),
                    "model_output": generated_content,
                },
                "render": {
                    "engine": "flex-layout-v2",
                    "density": density_class,
                },
            }

            with open(slide_file, "w", encoding="utf-8") as f:
                json.dump(slide_content, f, ensure_ascii=False, indent=2)

            logger.info(f"Generated slide {slide_id} ({idx+1}/{total_slides})")

            manifest_slides.append(
                {
                    "slide_id": slide_content["slide_id"],
                    "order": slide_content["order"],
                    "title": slide_content["title"],
                    "layout": slide_content["layout"],
                    "density": slide_content["density"],
                    "attachment_type": slide_content["attachment_type"],
                    "content": slide_content["content"],
                    "status": slide_content["status"],
                }
            )

        manifest_path = slides_dir / "manifest.json"
        manifest_payload = {
            "project_id": project_id,
            "generated_at": datetime.utcnow().isoformat(),
            "slides": manifest_slides,
        }

        with open(manifest_path, "w", encoding="utf-8") as manifest_file:
            json.dump(manifest_payload, manifest_file, ensure_ascii=False, indent=2)
        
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

