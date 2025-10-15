import json
import os
import subprocess
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

from app.core.config import Config
from app.core.logger import setup_logger

logger = setup_logger(__name__)


def create_pdf_from_slides(slides_data: list, output_path: Path) -> Path:
    """
    Render HTML slides to PDF using Playwright
    
    Args:
        slides_data: List of slide dictionaries with HTML content
        output_path: Path where to save the PDF file
        
    Returns:
        Path to the created PDF file
    """
    logger.info(f"Rendering {len(slides_data)} slides to PDF using Playwright...")
    
    # Create temporary HTML file
    html_template = """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Presentation</title>
    <style>
        @page {{
            size: 1280px 720px;
            margin: 0;
        }}
        
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            margin: 0;
            padding: 0;
        }}
        
        .slide {{
            width: 1280px;
            height: 720px;
            page-break-after: always;
            page-break-inside: avoid;
            position: relative;
            overflow: hidden;
        }}
        
        .slide:last-child {{
            page-break-after: auto;
        }}
    </style>
</head>
<body>
{slides_content}
</body>
</html>"""
    
    slides_html = []
    for slide_data in slides_data:
        html_content = slide_data.get("html", "")
        slides_html.append(f'<div class="slide">{html_content}</div>')
    
    full_html = html_template.format(slides_content="\n".join(slides_html))
    
    # Create temp HTML file
    temp_html = output_path.parent / "temp_presentation.html"
    with open(temp_html, "w", encoding="utf-8") as f:
        f.write(full_html)
    
    # Render to PDF with Playwright
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(f"file://{temp_html.absolute()}")
            
            # Wait for content to load
            page.wait_for_load_state("networkidle")
            
            # Generate PDF
            page.pdf(
                path=str(output_path),
                format="A4",
                landscape=True,
                print_background=True,
                prefer_css_page_size=True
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
    
    # Convert PDF to PPTX using LibreOffice
    pptx_path = export_dir / "presentation.pptx"
    
    # Remove old PPTX if exists
    if pptx_path.exists():
        pptx_path.unlink()
    
    try:
        logger.info("Converting PDF to PPTX using LibreOffice...")
        
        # Try different approaches: soffice, libreoffice, unoconv
        conversion_successful = False
        last_error = None
        
        # First try the standard LibreOffice approach
        for cmd in ["soffice", "libreoffice"]:
            try:
                result = subprocess.run(
                    [
                        cmd,
                        "--headless",
                        "--convert-to",
                        "pptx",
                        str(pdf_path),
                        "--outdir",
                        str(export_dir)
                    ],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=300,  # 5 minute timeout
                    text=True
                )
                
                logger.info(f"LibreOffice output: {result.stdout}")
                if result.stderr:
                    logger.warning(f"LibreOffice stderr: {result.stderr}")
                
                conversion_successful = True
                break
                
            except FileNotFoundError:
                last_error = f"{cmd} not found in PATH"
                logger.warning(last_error)
                continue
            except subprocess.CalledProcessError as e:
                last_error = f"Error with {cmd}: {e.stderr}"
                logger.error(last_error)
                continue
            except subprocess.TimeoutExpired:
                last_error = f"Conversion with {cmd} timed out"
                logger.error(last_error)
                continue
        
        # If the standard approach failed, try unoconv as a fallback
        if not conversion_successful:
            try:
                # unoconv approach
                result = subprocess.run(
                    [
                        "unoconv",
                        "-f", "pptx",
                        "-o", str(export_dir),
                        str(pdf_path)
                    ],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=300,
                    text=True
                )
                
                logger.info(f"Unoconv output: {result.stdout}")
                if result.stderr:
                    logger.warning(f"Unoconv stderr: {result.stderr}")
                
                conversion_successful = True
            except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
                last_error = f"Unoconv failed: {str(e)}"
                logger.error(last_error)
        
        if not conversion_successful:
            raise RuntimeError(f"Failed to convert HTML to PPTX. Last error: {last_error}")
        
        # Check if the PPTX file was created successfully
        if not pptx_path.exists():
            # Sometimes LibreOffice creates the file with a different name
            # Look for any .pptx file in the export directory
            pptx_files = list(export_dir.glob("*.pptx"))
            if pptx_files:
                # Use the most recently created one
                pptx_path = max(pptx_files, key=os.path.getctime)
                logger.info(f"Found PPTX file: {pptx_path}")
            else:
                raise RuntimeError("PPTX file was not created by LibreOffice")
        
        logger.info(f"Successfully exported presentation to {pptx_path}")
        return str(pptx_path)
        
    except Exception as e:
        logger.error(f"Export failed: {str(e)}", exc_info=True)
        raise


def export_presentation_with_worker(project_id: str) -> str:
    """
    Wrapper function to be used by RQ workers for presentation export.
    
    Args:
        project_id: ID of the project to export
        
    Returns:
        Path to the exported PPTX file
    """
    return export_presentation(project_id)