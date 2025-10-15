from playwright.sync_api import sync_playwright
import os
from pathlib import Path


def render_slide_to_png(html_path, output_path):
    """
    Render an HTML slide to PNG using Playwright
    
    Args:
        html_path: Path to the HTML file to render
        output_path: Path where the PNG should be saved
    """
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.goto(f"file://{html_path}")
        page.screenshot(path=output_path)
        browser.close()


def render_slide_variants(template_path, context_data, slide_id, output_dir):
    """
    Render 2-3 variants of a slide with different themes
    
    Args:
        template_path: Path to the Jinja2 template
        context_data: Base context data for the template
        slide_id: ID of the slide being rendered
        output_dir: Directory to save the rendered images
    
    Returns:
        List of paths to the rendered variant images
    """
    from jinja2 import Template
    import os
    from pathlib import Path
    
    # Ensure output directory exists
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    # Define different theme variants
    themes = [
        # Light theme
        {
            "bg_color": "#ffffff",
            "text_color": "#000000",
            "title_color": "#1f4e79",
            "font_family": "Arial, sans-serif",
            "bullet_style": "disc"
        },
        # Dark theme
        {
            "bg_color": "#2c2c2c",
            "text_color": "#ffffff",
            "title_color": "#4CAF50",
            "font_family": "Arial, sans-serif",
            "bullet_style": "circle"
        },
        # Blue theme
        {
            "bg_color": "#e3f2fd",
            "text_color": "#0d47a1",
            "title_color": "#0d47a1",
            "font_family": "Arial, sans-serif",
            "bullet_style": "square"
        }
    ]
    
    rendered_paths = []
    
    # Render each theme variant
    for i, theme in enumerate(themes):
        # Update context with the current theme
        context = context_data.copy()
        context["theme"] = theme
        
        # Load and render the template
        with open(template_path, 'r', encoding='utf-8') as f:
            template_content = f.read()
        
        template = Template(template_content)
        html_content = template.render(**context)
        
        # Create temporary HTML file
        temp_html_path = os.path.join(output_dir, f"temp_slide_{slide_id}_variant_{i}.html")
        with open(temp_html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        # Define output PNG path
        output_png_path = os.path.join(output_dir, f"slide_{slide_id}_variant_{i}.png")
        
        # Render the HTML to PNG
        render_slide_to_png(temp_html_path, output_png_path)
        
        # Add to results
        rendered_paths.append(output_png_path)
        
        # Clean up temporary HTML file
        os.remove(temp_html_path)
    
    return rendered_paths