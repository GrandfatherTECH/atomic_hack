"""Worker для генерации презентационных слайдов на основе структуры."""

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


MAX_BULLETS = 6
MAX_BULLET_LENGTH = 160
MAX_TITLE_LENGTH = 90
MAX_SENTENCE_WORDS = 18

ROLE_PROFILES = {
    "professional": "Ты выступаешь как бизнес-консультант, который презентует выводы руководству. Подчеркивай выгоды, цифры и следующий шаг.",
    "educator": "Ты преподносишь материал как преподаватель. Объясняй термины последовательно и добавляй примеры для лучшего понимания.",
    "researcher": "Ты выступаешь как аналитик-исследователь. Делай акцент на методологии, данных и выводах.",
    "executive": "Ты — топ-менеджер, который убеждает совет директоров. Делай упор на стратегию, риски и влияние на бизнес.",
    "consultant": "Ты — внешний консультант. Сфокусируйся на проблемах клиента, решениях и измеримом эффекте.",
}

TONE_GUIDELINES = {
    "formal": "Используй деловой тон, избегай жаргона и эмоциональных оценок.",
    "casual": "Пиши дружелюбно и по-человечески, но сохраняй профессионализм.",
    "persuasive": "Убеждай, подчеркивай выгоды и призывы к действию в каждом пункте.",
    "educational": "Строй повествование как обучающий материал: ввод, пояснение, вывод.",
    "inspirational": "Добавляй вдохновляющие формулировки, подчеркивай достижения и потенциал.",
}

STYLE_GUIDELINES = {
    "formal": "Стиль: строгий и структурированный. Минимум художественных метафор.",
    "casual": "Стиль: дружелюбный и разговорный. Допускаются мягкие обращения к читателю.",
    "technical": "Стиль: технический. Используй точные термины, цифры и ссылки на процессы.",
    "storytelling": "Стиль: сторителлинг. Построй логику как мини-сюжет с началом, конфликтом и выводом.",
}

THEME_GUIDELINES = {
    "modern": "Визуальный стиль: современный. Предпочитай динамичные формулировки и актуальные тренды.",
    "minimal": "Визуальный стиль: минимализм. Используй лаконичные формулировки без лишних украшений.",
    "corporate": "Визуальный стиль: корпоративный. Подчеркни надежность, процессы и KPI.",
    "creative": "Визуальный стиль: креативный. Добавляй яркие, образные выражения, но без перегруза.",
    "default": "Используй универсальные формулировки, подходящие для широкой аудитории.",
}

ATTACHMENT_GUIDELINES = {
    "none": "",
    "image": "Опиши, какое изображение усилит слайд (сюжет, ключевые объекты, настроение).",
    "chart": "Добавь числовые ориентиры для графика и объясни главный вывод по данным.",
}

LAYOUT_HINTS = {
    "title_bullets": "Сделай емкое вступление и 3-5 маркеров, которые раскрывают основную мысль без повторов.",
    "two_column": "В левой колонке собери факты или проблемы, в правой — решения, выгоды или метрики.",
    "diagram": "Опиши ключевые узлы процесса и связи между ними. Каждый узел должен иметь понятную подпись.",
    "chart": "Выведи 3-5 категорий с конкретными цифрами, чтобы график можно было построить без догадок.",
}

LAYOUT_SCHEMAS = {
    "title_bullets": """{
  "title": "Короткий заголовок (до 60 символов)",
  "lead": "Одно предложение, вводящее в тему (до 18 слов)",
  "bullets": [
    "Первый тезис (до 18 слов)",
    "Второй тезис",
    "Третий тезис"
  ],
  "call_to_action": "Финальная мысль или вывод (до 16 слов)"
}""",
    "two_column": """{
  "title": "Заголовок (до 60 символов)",
  "left_column": {
    "header": "Тема левой колонки",
    "items": ["Факт 1", "Факт 2", "Факт 3"]
  },
  "right_column": {
    "header": "Тема правой колонки",
    "items": ["Решение 1", "Решение 2", "Решение 3"]
  },
  "summary": "Короткий вывод, объединяющий обе части"
}""",
    "diagram": """{
  "title": "Заголовок процесса",
  "diagram_type": "flowchart | timeline | cycle",
  "nodes": [
    {"id": "A", "label": "Начало", "description": "Что происходит"},
    {"id": "B", "label": "Шаг", "description": "Что меняется"},
    {"id": "C", "label": "Результат", "description": "Итог"}
  ],
  "connections": [
    {"from": "A", "to": "B", "label": "Связь"},
    {"from": "B", "to": "C", "label": "Связь"}
  ],
  "takeaway": "Главный вывод из схемы"
}""",
    "chart": """{
  "title": "Заголовок графика",
  "chart_type": "bar | line | pie",
  "data": [
    {"label": "Категория", "value": 42, "annotation": "Комментарий"},
    {"label": "Категория", "value": 27, "annotation": "Комментарий"}
  ],
  "unit": "процентов | млн ₽ | единиц",
  "insight": "Интерпретация данных (до 18 слов)"
}""",
}


def _limit_words(text: str, max_words: int) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text

    trimmed = " ".join(words[:max_words]).rstrip(",.;:—-")
    return f"{trimmed}…"


def _clean_sentence(text: str, max_length: int, *, max_words: int = MAX_SENTENCE_WORDS) -> str:
    if not isinstance(text, str):
        text = str(text or "")
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""

    if max_words and len(text.split()) > max_words:
        text = _limit_words(text, max_words)

    if len(text) > max_length:
        truncated = text[:max_length].rsplit(" ", 1)[0]
        if not truncated:
            truncated = text[:max_length]
        text = truncated.rstrip(",.;:—-") + "…"

    if text and text[0].islower():
        text = text[0].upper() + text[1:]

    return text


def _normalize_list(values: Any, fallback: List[str]) -> List[str]:
    normalized: List[str] = []

    if isinstance(values, list):
        for item in values:
            cleaned = _clean_sentence(item, MAX_BULLET_LENGTH)
            if cleaned:
                normalized.append(cleaned)

    if not normalized:
        for item in fallback:
            cleaned = _clean_sentence(item, MAX_BULLET_LENGTH)
            if cleaned:
                normalized.append(cleaned)

    if len(normalized) > MAX_BULLETS:
        normalized = normalized[:MAX_BULLETS]

    deduped: List[str] = []
    seen: set[str] = set()
    for item in normalized:
        key = item.lower()
        if key in seen:
            continue
        deduped.append(item)
        seen.add(key)

    return deduped


def _split_plan_for_columns(content_plan: List[str]) -> tuple[List[str], List[str]]:
    cleaned = [
        _clean_sentence(item, MAX_BULLET_LENGTH)
        for item in content_plan
        if _clean_sentence(item, MAX_BULLET_LENGTH)
    ]

    if not cleaned:
        return [], []

    midpoint = (len(cleaned) + 1) // 2
    return cleaned[:midpoint], cleaned[midpoint:]


def _fallback_chart_data(content_plan: List[str]) -> List[Dict[str, Any]]:
    cleaned = [
        _clean_sentence(item, MAX_BULLET_LENGTH)
        for item in content_plan
        if _clean_sentence(item, MAX_BULLET_LENGTH)
    ]

    if not cleaned:
        return []

    step = max(1, int(100 / max(1, len(cleaned))))
    value = 70
    data = []
    for text in cleaned:
        data.append({
            "label": text[:50],
            "value": max(5, value),
            "annotation": text,
        })
        value = max(5, value - step)

    return data


def _fallback_diagram_nodes(content_plan: List[str]) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    cleaned = [
        _clean_sentence(item, MAX_BULLET_LENGTH)
        for item in content_plan
        if _clean_sentence(item, MAX_BULLET_LENGTH)
    ]

    if not cleaned:
        cleaned = ["Определите ключевые этапы", "Опишите действия", "Покажите результат"]

    nodes = []
    connections = []
    previous_id: Optional[str] = None

    for idx, text in enumerate(cleaned, start=1):
        node_id = chr(ord("A") + idx - 1)
        nodes.append({
            "id": node_id,
            "label": text.split(" ")[0][:18],
            "description": text,
        })
        if previous_id:
            connections.append({
                "from": previous_id,
                "to": node_id,
                "label": "",
            })
        previous_id = node_id

    return nodes, connections


def _detect_language(content_plan: List[str]) -> str:
    joined = " ".join(content_plan)
    cyrillic = sum("а" <= ch.lower() <= "я" for ch in joined)
    latin = sum("a" <= ch.lower() <= "z" for ch in joined)

    if cyrillic > latin:
        return "ru"
    if latin > cyrillic:
        return "en"
    return "auto"


def _language_instruction(language_code: str) -> str:
    if language_code == "ru":
        return "Пиши на русском языке, сохраняя исходные термины из контента."
    if language_code == "en":
        return "Write in English using the terminology from the context."
    return "Используй тот же язык, что и во входном контенте."


def _collect_preferences(meta: Dict[str, Any], settings: Dict[str, Any]) -> List[str]:
    preferences: List[str] = []

    role = settings.get("role")
    if role and role in ROLE_PROFILES:
        preferences.append(ROLE_PROFILES[role])

    tone = settings.get("tone")
    if tone and tone in TONE_GUIDELINES:
        preferences.append(TONE_GUIDELINES[tone])

    style = meta.get("style") or settings.get("style")
    if style and style in STYLE_GUIDELINES:
        preferences.append(STYLE_GUIDELINES[style])

    theme = settings.get("theme") or meta.get("theme") or meta.get("theme_id")
    if theme and theme in THEME_GUIDELINES:
        preferences.append(THEME_GUIDELINES[theme])

    return preferences


def _format_preferences(preferences: List[str]) -> str:
    if not preferences:
        return ""
    return "\n".join(f"- {pref}" for pref in preferences if pref)


def _format_source_refs(source_refs: Any) -> str:
    if not isinstance(source_refs, list):
        return ""

    formatted = []
    for ref in source_refs:
        if not isinstance(ref, dict):
            continue
        title = _clean_sentence(ref.get("title"), 120) if ref.get("title") else "Источник"
        details = ref.get("summary") or ref.get("excerpt") or ""
        url = ref.get("url") or ref.get("link")
        note_parts = [title]
        if details:
            note_parts.append(_clean_sentence(details, 160))
        if url:
            note_parts.append(str(url))
        formatted.append(" — ".join(filter(None, note_parts)))

    return "\n".join(f"- {item}" for item in formatted if item)


def _normalize_content(
    layout_type: str,
    content_json: Dict[str, Any],
    slide_title: str,
    content_plan: List[str],
) -> Dict[str, Any]:
    normalized: Dict[str, Any] = {}

    normalized_title = _clean_sentence(content_json.get("title"), MAX_TITLE_LENGTH)
    if not normalized_title:
        normalized_title = _clean_sentence(slide_title, MAX_TITLE_LENGTH)
    normalized["title"] = normalized_title

    layout_type = layout_type or "title_bullets"

    if layout_type == "title_bullets":
        normalized["lead"] = _clean_sentence(content_json.get("lead"), MAX_BULLET_LENGTH)
        normalized["bullets"] = _normalize_list(content_json.get("bullets"), content_plan)
        normalized["call_to_action"] = _clean_sentence(content_json.get("call_to_action"), MAX_BULLET_LENGTH)
    elif layout_type == "two_column":
        left_items, right_items = _split_plan_for_columns(content_plan)

        left_column = content_json.get("left_column", {}) if isinstance(content_json.get("left_column"), dict) else {}
        right_column = content_json.get("right_column", {}) if isinstance(content_json.get("right_column"), dict) else {}

        normalized["left_column"] = {
            "header": _clean_sentence(left_column.get("header"), MAX_TITLE_LENGTH) or "Ключевые факты",
            "items": _normalize_list(left_column.get("items"), left_items),
        }
        normalized["right_column"] = {
            "header": _clean_sentence(right_column.get("header"), MAX_TITLE_LENGTH) or "Решения",
            "items": _normalize_list(right_column.get("items"), right_items or left_items),
        }
        normalized["summary"] = _clean_sentence(content_json.get("summary"), MAX_BULLET_LENGTH)
    elif layout_type == "diagram":
        nodes = content_json.get("nodes") if isinstance(content_json.get("nodes"), list) else []
        connections = content_json.get("connections") if isinstance(content_json.get("connections"), list) else []

        if not nodes:
            nodes, connections = _fallback_diagram_nodes(content_plan)

        normalized["diagram_type"] = _clean_sentence(content_json.get("diagram_type") or "flowchart", 30)
        normalized["nodes"] = nodes
        normalized["connections"] = connections
        normalized["takeaway"] = _clean_sentence(content_json.get("takeaway"), MAX_BULLET_LENGTH)
    elif layout_type == "chart":
        data = content_json.get("data") if isinstance(content_json.get("data"), list) else []
        if not data:
            data = _fallback_chart_data(content_plan)

        cleaned_data = []
        for entry in data:
            if not isinstance(entry, dict):
                continue
            label = _clean_sentence(entry.get("label"), 60)
            value = entry.get("value")
            try:
                numeric_value = float(value)
            except (TypeError, ValueError):
                numeric_value = None
            annotation = _clean_sentence(entry.get("annotation"), MAX_BULLET_LENGTH)
            if label and numeric_value is not None:
                cleaned_data.append({
                    "label": label,
                    "value": numeric_value,
                    "annotation": annotation,
                })

        normalized["chart_type"] = _clean_sentence(content_json.get("chart_type") or "bar", 20)
        normalized["data"] = cleaned_data[:MAX_BULLETS]
        normalized["unit"] = _clean_sentence(content_json.get("unit") or "единиц", 30)
        normalized["insight"] = _clean_sentence(content_json.get("insight"), MAX_BULLET_LENGTH)
    else:
        normalized["content"] = _normalize_list(content_json.get("content"), content_plan)

    return normalized


def _parse_json_response(content_str: str) -> Dict[str, Any]:
    try:
        return json.loads(content_str)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content_str, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def _build_fallback_content(
    layout_type: str,
    slide_title: str,
    content_plan: List[str],
) -> Dict[str, Any]:
    layout_type = layout_type or "title_bullets"

    if layout_type == "title_bullets":
        return {
            "title": slide_title,
            "lead": content_plan[0] if content_plan else "",
            "bullets": content_plan[:MAX_BULLETS] or [slide_title],
            "call_to_action": content_plan[-1] if len(content_plan) > 1 else "",
        }

    if layout_type == "two_column":
        left_items, right_items = _split_plan_for_columns(content_plan)
        if not right_items:
            right_items = left_items

        return {
            "title": slide_title,
            "left_column": {
                "header": "Ключевые факты",
                "items": left_items or content_plan[:MAX_BULLETS] or [slide_title],
            },
            "right_column": {
                "header": "Решения",
                "items": right_items or left_items or content_plan[:MAX_BULLETS],
            },
            "summary": content_plan[-1] if content_plan else "",
        }

    if layout_type == "diagram":
        nodes, connections = _fallback_diagram_nodes(content_plan)
        return {
            "title": slide_title,
            "diagram_type": "flowchart",
            "nodes": nodes,
            "connections": connections,
            "takeaway": content_plan[-1] if content_plan else "",
        }

    if layout_type == "chart":
        return {
            "title": slide_title,
            "chart_type": "bar",
            "data": _fallback_chart_data(content_plan) or [
                {"label": "Показатель", "value": 50, "annotation": "Уточните данные"}
            ],
            "unit": "единиц",
            "insight": content_plan[-1] if content_plan else "",
        }

    return {
        "title": slide_title,
        "content": content_plan or [slide_title],
    }


def extract_html_from_response(response: str) -> str:
    """Return cleaned HTML from LLM response, removing code blocks if present."""

    if not response:
        return ""

    match = CODE_BLOCK_PATTERN.search(response)
    if match:
        return match.group(1).strip()

    return response.strip()


def inject_slide_number(html: str, slide_number: int) -> str:
    """Append a styled footer with slide number if it is missing."""

    if not html:
        return html

    if "ai-slide-footer" not in html.lower():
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
    presentation_brief: str = "",
) -> str:
    """Generate final HTML for a slide by asking the LLM to fill the template."""

    layout = slide_data.get("layout", "title_bullets")
    attachment = slide_data.get("attachment_type", "none")
    slide_title = generated_content.get("title") or slide_data.get("title", "")

    system_prompt = """Ты — арт-директор по презентациям. Тебе передан готовый HTML-шаблон с позиционированием и стилями. Заполни его аккуратным текстом из структуры проекта.

КРИТИЧЕСКИ ВАЖНО:
1. Верни ТОЛЬКО HTML код в блоке ```html
2. Сохрани все существующие теги, атрибуты, CSS классы и inline-стили
3. Не меняй размеры и позиционирование элементов, не добавляй новые абсолютные блоки
4. Замени плейсхолдеры на содержательные тексты, используйте язык исходных данных
5. Списки <li> дублируй по количеству пунктов, не добавляй пустые элементы
6. Используй lead/summary/call_to_action/insight, если они есть в JSON, и следи за тем, чтобы текст помещался в заданные контейнеры

Дополнительно:
- Пиши короткие, емкие предложения (до 14 слов) в деловом стиле
- Текст должен полностью помещаться в текущие блоки без визуального переполнения
- Избегай повторов и общих фраз, добавляй конкретные факты из данных
- Если требуется вложить изображение или диаграмму, добавь placeholder div с data-type
"""

    layout_hint = LAYOUT_HINTS.get(layout, "")
    attachment_hint = ATTACHMENT_GUIDELINES.get(attachment, "")

    hints: List[str] = []
    if layout_hint:
        hints.append(f"Макет ({layout}): {layout_hint}")
    if attachment_hint:
        hints.append(f"Приложение ({attachment}): {attachment_hint}")

    hints_text = "\n".join(f"- {hint}" for hint in hints if hint)
    preferences_text = presentation_brief.strip()

    user_prompt_parts = [
        "ШАБЛОН:\n```html\n",
        f"{template_html}\n```\n\n",
        "ДАННЫЕ:\n",
        f"Название слайда: {slide_title}\n",
        f"Тип компоновки: {layout}\n",
        f"Тип вложения: {attachment}\n",
    ]

    if preferences_text:
        user_prompt_parts.append("\nПРЕДПОЧТЕНИЯ:\n")
        user_prompt_parts.append(f"{preferences_text}\n")

    if hints_text:
        user_prompt_parts.append("\nСПЕЦИФИКА СЛАЙДА:\n")
        user_prompt_parts.append(f"{hints_text}\n")

    user_prompt_parts.append("\nКОНТЕНТ ДЛЯ ВСТАВКИ:\n")
    user_prompt_parts.append(f"{json.dumps(generated_content, ensure_ascii=False, indent=2)}\n\n")
    user_prompt_parts.append("Верни единственный ```html блок с готовой разметкой без комментариев.")

    user_prompt = "".join(user_prompt_parts)

    try:
        logger.info(f"Generating HTML for slide using model {model}")
        response = call_viberouter_with_fallback(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temp=0.2,
            max_tokens=6000,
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
    model: str,
    presentation_meta: Optional[Dict[str, Any]] = None,
    project_settings: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Сформировать структурированный контент для слайда с учетом пользовательских настроек."""

    presentation_meta = presentation_meta or {}
    project_settings = project_settings or {}

    layout_type = slide_data.get("layout", "title_bullets")
    slide_title = slide_data.get("title", "")
    attachment_type = slide_data.get("attachment_type", "none")

    raw_content = slide_data.get("content")
    content_plan: List[str] = []

    if isinstance(raw_content, list):
        for item in raw_content:
            cleaned = _clean_sentence(item, MAX_BULLET_LENGTH)
            if cleaned:
                content_plan.append(cleaned)
    elif isinstance(raw_content, str):
        cleaned = _clean_sentence(raw_content, MAX_BULLET_LENGTH)
        if cleaned:
            content_plan.append(cleaned)

    additional_note = slide_data.get("notes") or slide_data.get("description")
    if additional_note:
        cleaned_note = _clean_sentence(additional_note, MAX_BULLET_LENGTH)
        if cleaned_note:
            content_plan.append(cleaned_note)

    if not content_plan:
        fallback_text = _clean_sentence(slide_title, MAX_BULLET_LENGTH)
        if fallback_text:
            content_plan.append(fallback_text)

    language_code = _detect_language(content_plan)
    language_rule = _language_instruction(language_code)

    preferences = _collect_preferences(presentation_meta, project_settings)
    preferences_text = _format_preferences(preferences)

    layout_hint = LAYOUT_HINTS.get(layout_type, "")
    attachment_hint = ATTACHMENT_GUIDELINES.get(attachment_type, "")
    source_refs_text = _format_source_refs(slide_data.get("source_refs"))

    rules: List[str] = [
        language_rule,
        "Не придумывай факты — используй только приведенные тезисы и источники.",
        "Сохраняй порядок и логику исходных пунктов.",
        "Каждая мысль до 18 слов, без воды и повторов.",
    ]
    if layout_hint:
        rules.append(layout_hint)
    if attachment_hint:
        rules.append(attachment_hint)

    rules_text = "\n".join(f"- {rule}" for rule in rules if rule)
    schema = LAYOUT_SCHEMAS.get(layout_type, LAYOUT_SCHEMAS["title_bullets"])

    system_prompt = (
        "Ты — эксперт по созданию контента для презентационных слайдов. "
        "Используй предоставленные тезисы, чтобы заполнить структуру выбранного макета.\n\n"
        "ОСНОВНЫЕ ПРАВИЛА:\n"
        f"{rules_text}\n\n"
        "ФОРМАТ ОТВЕТА:\n"
        f"{schema}\n\n"
        "Верни строго валидный JSON без комментариев и markdown."
    )

    context_lines = "\n".join(f"- {line}" for line in content_plan if line)
    if not context_lines:
        context_lines = "- Нет подробного контекста: опирайся на заголовок и раздел."

    user_prompt_parts = [
        f"Заголовок слайда: {slide_title}\n",
        f"Тип макета: {layout_type}\n",
        f"Тип вложения: {attachment_type}\n",
    ]

    section = slide_data.get("section")
    if section:
        user_prompt_parts.append(f"Раздел презентации: {section}\n")

    if preferences_text:
        user_prompt_parts.append("\nПредпочтения презентации:\n")
        user_prompt_parts.append(f"{preferences_text}\n")

    user_prompt_parts.append("\nКонтекст:\n")
    user_prompt_parts.append(f"{context_lines}\n")

    if source_refs_text:
        user_prompt_parts.append("\nИсточники:\n")
        user_prompt_parts.append(f"{source_refs_text}\n")

    user_prompt_parts.append("\nВерни JSON по указанной схеме.")

    user_prompt = "".join(user_prompt_parts)

    logger.info(
        "Generating content for slide '%s' (layout=%s, attachment=%s, language=%s) using model %s",
        slide_title,
        layout_type,
        attachment_type,
        language_code,
        model,
    )

    content_str = ""
    try:
        content_str = call_viberouter_with_fallback(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temp=0.25,
            max_tokens=3200,
            use_fallback=True,
        )

        if not content_str or not content_str.strip():
            raise ValueError("Empty response from model")

        content_str = content_str.strip()
        logger.debug(f"Raw content response (first 200 chars): {content_str[:200]}")

        content_json = _parse_json_response(content_str)
        normalized = _normalize_content(layout_type, content_json, slide_title, content_plan)
        logger.info("Successfully generated content JSON for slide '%s'", slide_title)
        return normalized

    except Exception as e:
        logger.error(f"Failed to generate structured content for slide '{slide_title}': {str(e)}")
        if content_str:
            logger.debug(f"Response preview for fallback (first 400 chars): {content_str[:400]}")
        fallback_content = _build_fallback_content(layout_type, slide_title, content_plan)
        return _normalize_content(layout_type, fallback_content, slide_title, content_plan)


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

        presentation_meta = structure.get("metadata", {}) or {}

        # 2. Получаем модель из metadata структуры (приоритет) или настроек проекта
        model = presentation_meta.get("model")

        # Define project_meta_path - will be needed later for status updates
        project_meta_path = Config.PROJECTS_DIR / project_id / "meta.json"
        project_meta: Dict[str, Any] = {}
        project_settings: Dict[str, Any] = {}

        if project_meta_path.exists():
            with open(project_meta_path, "r", encoding="utf-8") as f:
                project_meta = json.load(f)
            project_settings = project_meta.get("settings", {}) or {}
            if not model:
                model = project_settings.get("model")

        presentation_preferences = _format_preferences(
            _collect_preferences(presentation_meta, project_settings)
        )

        # Если модель все еще не найдена, используем дефолтную
        if not model:
            model = "qwen2.5-coder-32b-instruct"
        
        logger.info(f"Generating presentation for project {project_id} using model {model}")
        
        # 3. Создаем директорию для слайдов
        slides_dir = Config.PROJECTS_DIR / project_id / "slides"
        slides_dir.mkdir(parents=True, exist_ok=True)
        
        base_brief_lines: List[str] = []
        if presentation_preferences:
            base_brief_lines.extend(
                line for line in presentation_preferences.splitlines() if line
            )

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
                model,
                presentation_meta=presentation_meta,
                project_settings=project_settings,
            )

            # Загружаем шаблон
            template_id = slide_data.get("template", 3)
            template_html = load_template(template_id)

            # Генерируем финальный HTML
            slide_brief_lines = list(base_brief_lines)
            section_name = slide_data.get("section")
            if section_name:
                slide_brief_lines.append(
                    f"- Раздел: {_clean_sentence(section_name, MAX_BULLET_LENGTH)}"
                )

            focus_hint = slide_data.get("focus") or slide_data.get("objective")
            if focus_hint:
                slide_brief_lines.append(
                    f"- Ключевой акцент: {_clean_sentence(focus_hint, MAX_BULLET_LENGTH)}"
                )

            slide_brief = "\n".join(slide_brief_lines)

            final_html = generate_slide_html(
                template_html,
                slide_data,
                generated_content,
                model,
                presentation_brief=slide_brief,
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
            if not project_meta:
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
