import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

from app.core.config import Config
from app.core.logger import setup_logger

logger = setup_logger(__name__)

FONT_SIZE_PATTERN = re.compile(r"(font-size\s*:\s*)(\d+(?:\.\d+)?)px", re.IGNORECASE)
LINE_HEIGHT_PATTERN = re.compile(r"(line-height\s*:\s*)(\d+(?:\.\d+)?)px", re.IGNORECASE)


def _format_px(value: float) -> str:
    """Return CSS px value trimmed of redundant decimals."""

    rounded = round(value)
    if abs(value - rounded) < 0.01:
        return f"{rounded}px"
    return f"{value:.2f}px"


def enhance_typography_for_pdf(html: str, min_font_px: float = 26.0, max_scale: float = 1.55) -> str:
    """Boost font sizes in slide HTML to keep text readable in PDF export.

    Many slide templates were authored for large 1920x1080 canvases with
    relatively small base font sizes (16-18px). When rendered to PDF those
    values become hard to read because the PDF viewer typically scales the
    page down to standard A4/Letter sizes. To compensate we analyse all
    explicit ``font-size`` declarations and scale them up so the smallest
    value reaches ``min_font_px`` while capping the overall multiplier via
    ``max_scale``.

    Args:
        html: Slide HTML snippet.
        min_font_px: Desired minimum font size in pixels after scaling.
        max_scale: Upper bound multiplier applied to any font size.

    Returns:
        Updated HTML string with enlarged ``font-size`` and ``line-height``
        declarations. If no sizes are detected the original HTML is
        returned.
    """

    font_sizes = [float(match.group(2)) for match in FONT_SIZE_PATTERN.finditer(html)]
    if not font_sizes:
        return html

    positive_sizes = [size for size in font_sizes if size > 0]
    if not positive_sizes:
        return html
    smallest = min(positive_sizes)

    scale = 1.0
    if smallest < min_font_px:
        scale = min(max_scale, max(min_font_px / smallest, 1.0))

    if scale <= 1.01:
        # Scaling would be imperceptible – keep original HTML
        return html

    def _scale_value(match, clamp: float | None = None) -> str:
        prefix, value = match.group(1), float(match.group(2))
        new_value = value * scale
        if clamp is not None:
            new_value = min(new_value, clamp)
        return f"{prefix}{_format_px(new_value)}"

    # Cap oversized headings to avoid extreme growth
    heading_cap = max(positive_sizes) * max_scale

    html = FONT_SIZE_PATTERN.sub(lambda m: _scale_value(m, heading_cap), html)
    html = LINE_HEIGHT_PATTERN.sub(lambda m: _scale_value(m, heading_cap), html)
    return html


def detect_slide_dimensions(slides_data: list) -> tuple[int, int]:
    """Infer slide dimensions from HTML content, falling back to 1280x720."""

    min_dimension = 400
    best_dimensions: tuple[int, int] | None = None
    max_area = 0

    # Patterns for style attributes like style="... width: 1440px; height: 810px; ..."
    style_size_patterns = [
        re.compile(
            r"style\s*=\s*['\"]([^'\"]*width\s*:\s*(\d{3,4})px[^'\"]*height\s*:\s*(\d{3,4})px[^'\"]*)['\"]",
            re.IGNORECASE,
        ),
        re.compile(
            r"style\s*=\s*['\"]([^'\"]*height\s*:\s*(\d{3,4})px[^'\"]*width\s*:\s*(\d{3,4})px[^'\"]*)['\"]",
            re.IGNORECASE,
        ),
    ]

    # Patterns for attributes like width="1440" height="810"
    attribute_size_patterns = [
        re.compile(
            r"width\s*=\s*['\"](\d{3,4})['\"][^>]*height\s*=\s*['\"](\d{3,4})['\"]",
            re.IGNORECASE,
        ),
        re.compile(
            r"height\s*=\s*['\"](\d{3,4})['\"][^>]*width\s*=\s*['\"](\d{3,4})['\"]",
            re.IGNORECASE,
        ),
    ]

    def consider_candidate(width: int, height: int):
        nonlocal best_dimensions, max_area
        if width < min_dimension or height < min_dimension:
            return

        area = width * height
        if area > max_area:
            max_area = area
            best_dimensions = (width, height)

    for slide in slides_data:
        html_content = slide.get("html", "") if isinstance(slide, dict) else ""
        if not html_content:
            continue

        for pattern in style_size_patterns:
            for match in pattern.finditer(html_content):
                # Pattern captures the entire style attribute in group 1; the numeric values are in group 2 and 3
                width = int(match.group(2))
                height = int(match.group(3))
                consider_candidate(width, height)
                if best_dimensions:
                    break
            if best_dimensions:
                break

        if best_dimensions:
            break

        for pattern in attribute_size_patterns:
            for match in pattern.finditer(html_content):
                width = int(match.group(1))
                height = int(match.group(2))
                consider_candidate(width, height)
                if best_dimensions:
                    break
            if best_dimensions:
                break

        if best_dimensions:
            break

    if best_dimensions:
        return best_dimensions

    return 1280, 720


def create_pdf_from_slides(slides_data: list, output_path: Path) -> Path:
    """Render HTML slides to PDF using Playwright"""
    logger.info(f"Rendering {len(slides_data)} slides to PDF using Playwright...")
    
    try:
        # Create temporary HTML file
        slide_width, slide_height = detect_slide_dimensions(slides_data)
        logger.info(f"Using slide dimensions {slide_width}x{slide_height} for PDF export")

        # Add safe image handling styles
        extra_styles = """
        .slide-visual {
            position: relative;
            max-width: 100%;
            max-height: 70vh;
            overflow: hidden;
        }
        .slide-visual img {
            max-width: 100%;
            height: auto;
            object-fit: contain;
        }
        """

        html_template = """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Presentation</title>
    <style>
        @page {{ size: {width}px {height}px; margin: 0; }}
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ margin: 0; padding: 0; background: #ffffff; }}
        {extra_styles}

        .slides-container {{
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 0;
        }}

        .slide {{
            width: {width}px;
            height: {height}px;
            page-break-after: always;
            page-break-inside: avoid;
            position: relative;
            overflow: visible;
            margin: 0 auto;
        }}

        .slide:last-child {{
            page-break-after: auto;
        }}
    </style>
</head>
<body>
<div class="slides-container">
{slides_content}
</div>
</body>
</html>"""
    
        slides_html = []
        style_pattern = re.compile(r"<style[^>]*>.*?</style>", re.IGNORECASE | re.DOTALL)

        for slide_data in slides_data:
            try:
                html_content = slide_data.get("html", "")
                if not html_content:
                    continue

                html_content = html_content.strip()

                # Extract style declarations so typography and layout rules are kept
                styles = style_pattern.findall(html_content)
                html_without_styles = style_pattern.sub("", html_content)

                body_match = re.search(r"<body[^>]*>(.*?)</body>", html_without_styles, re.IGNORECASE | re.DOTALL)
                if body_match:
                    body_content = body_match.group(1).strip()
                else:
                    # Use entire snippet when <body> tag is absent
                    body_content = html_without_styles.strip()

                combined_html = "\n".join(styles + [body_content]) if styles else body_content
                combined_html = enhance_typography_for_pdf(combined_html)

                slides_html.append(f'<div class="slide">{combined_html}</div>')
            except Exception as e:
                logger.error(f"Error processing slide HTML: {str(e)}")
                continue

        if not slides_html:
            raise ValueError("No slide HTML content available for export")

        full_html = html_template.format(
            width=slide_width,
            height=slide_height,
            slides_content="\n".join(slides_html)
        )
        
        # Create temp HTML file
        temp_html = output_path.parent / "temp_presentation.html"
        with open(temp_html, "w", encoding="utf-8") as f:
            f.write(full_html)
        
        # Render to PDF with Playwright
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                page = browser.new_page()
                page.set_viewport_size({"width": slide_width, "height": slide_height})
                page.goto(f"file://{temp_html.absolute()}")

                # Wait for content to load
                page.wait_for_load_state("networkidle")

                # Generate PDF
                page.pdf(
                    path=str(output_path),
                    width=f"{slide_width}px",
                    height=f"{slide_height}px",
                    margin={
                        "top": "0",
                        "bottom": "0",
                        "left": "0",
                        "right": "0",
                    },
                    print_background=True,
                    prefer_css_page_size=True,
                    scale=1,
                )
                
                browser.close()
                
            logger.info(f"Created PDF presentation at {output_path}")
            
            # Clean up temp HTML
            if temp_html.exists():
                temp_html.unlink()
                
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating PDF: {str(e)}")
            # Clean up temp HTML on error
            if temp_html.exists():
                temp_html.unlink()
            raise
    except Exception as e:
        logger.error(f"Error in create_pdf_from_slides: {str(e)}")
        raise


def export_presentation(project_id: str) -> str:
    """
    Export presentation from project HTML slides to PPTX format using LibreOffice.
    
    Args:
        project_id: ID of the project to export
        
    Returns:
        Path to the exported PPTX file
    """
    logger.info(f"Starting presentation export for project {project_id}")
    
    # Define project paths using absolute paths from config
    project_dir = Config.PROJECTS_DIR / project_id
    slides_dir = project_dir / "slides"
    export_dir = project_dir / "export"
    
    # Ensure the data directory structure exists
    Config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    Config.PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    project_dir.mkdir(parents=True, exist_ok=True)
    export_dir.mkdir(parents=True, exist_ok=True)
    
    logger.info(f"Using project directory: {project_dir}")
    logger.info(f"Using export directory: {export_dir}")
    
    # Load the project slides
    if not slides_dir.exists():
        raise FileNotFoundError(f"Slides directory not found for project {project_id}")
    
    # Load drafts.json to get the slide order
    drafts_path = slides_dir / "drafts.json"
    if not drafts_path.exists():
        raise FileNotFoundError(f"Structure (drafts.json) not found for project {project_id}")
    
    with open(drafts_path, "r", encoding="utf-8") as f:
        structure = json.load(f)
    
    slides_info = structure.get("slides", [])
    if not slides_info:
        raise ValueError("No slides found in structure")
    
    logger.info(f"Found {len(slides_info)} slides in structure")
    
    # Load all slide HTML content
    slides_data = []
    for idx, slide_info in enumerate(slides_info):
        slide_id = slide_info.get("id", f"slide-{idx+1}")
        slide_dir = slides_dir / slide_id
        
        if not slide_dir.exists():
            logger.warning(f"Slide directory not found: {slide_dir}")
            continue
        
        # Load slide data
        slide_file = slide_dir / "slide.json"
        if not slide_file.exists():
            logger.warning(f"Slide file not found: {slide_file}")
            continue
        
        with open(slide_file, "r", encoding="utf-8") as f:
            slide_data = json.load(f)
        
        slides_data.append(slide_data)
        logger.info(f"Loaded slide {idx+1}/{len(slides_info)}: {slide_data.get('title', 'Untitled')}")
    
    if not slides_data:
        raise ValueError("No slide data could be loaded")
    
    # Create PDF from HTML slides
    pdf_path = export_dir / "presentation.pdf"
    create_pdf_from_slides(slides_data, pdf_path)
    
    logger.info(f"Successfully exported presentation to {pdf_path}")
    return str(pdf_path)


def export_presentation_with_worker(project_id: str) -> str:
    """
    Wrapper function to be used by RQ workers for presentation export.
    
    Args:
        project_id: ID of the project to export
        
    Returns:
        Path to the exported PPTX file
    """
    return export_presentation(project_id)