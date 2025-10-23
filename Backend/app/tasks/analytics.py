import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd
import os
import json
from pathlib import Path
from ..core.config import Config


def generate_plots(project_id: str):
    """
    Generate plots from chart datasets in the project structure
    
    Args:
        project_id: ID of the project to generate plots for
        
    Returns:
        dict: Mapping of slide_id to plot path for each generated plot
    """
    # Load the project structure from drafts.json
    drafts_path = Config.PROJECTS_DIR / project_id / "slides" / "drafts.json"
    
    if not drafts_path.exists():
        print(f"Structure file not found at {drafts_path}")
        return {}
    
    with open(drafts_path, "r", encoding="utf-8") as f:
        structure = json.load(f)
    
    slides = structure.get("slides", [])
    
    # Looking for chart datasets in slides
    datasets = []
    for slide in slides:
        if 'chart_dataset' in slide:
            datasets.append({
                'slide_id': slide.get('id'),
                'dataset': slide['chart_dataset']
            })

    # Create directory for plots if it doesn't exist
    plots_dir = Config.PROJECTS_DIR / project_id / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)
    
    slide_plot_mapping = {}
    
    for idx, item in enumerate(datasets):
        slide_id = item['slide_id']
        dataset = item['dataset']
        
        # Converting the dataset into pandas DataFrame
        df = pd.DataFrame(dataset)
        
        # Create a plot - change to appropriate plot type based on data
        plt.figure(figsize=(10, 6))
        
        # Check if the dataframe has numeric values to plot
        numeric_cols = df.select_dtypes(include='number').columns
        if len(numeric_cols) >= 2:
            # Use the first two numeric columns for plotting
            x_col = df.columns[0]  # First column (often labels)
            y_col = numeric_cols[0]  # First numeric column
            
            # Create bar plot
            sns.barplot(data=df, x=x_col, y=y_col)
        elif len(df.columns) >= 2:
            # Fallback - use first two columns
            x_col = df.columns[0]
            y_col = df.columns[1]
            
            # If y is not numeric, use barplot of value counts
            if df[y_col].dtype in ['object', 'string']:
                sns.countplot(data=df, x=x_col)
            else:
                sns.barplot(data=df, x=x_col, y=y_col)
        else:
            # Minimal fallback if only one column
            if len(df.columns) > 0:
                col = df.columns[0]
                sns.countplot(data=df, x=col)
        
        plt.title(f"Chart for slide {slide_id}")
        plt.xticks(rotation=45)
        
        # Save the plot with a unique name
        plot_filename = f"plot_{slide_id}_{idx}.png"
        plot_path = plots_dir / plot_filename
        plt.savefig(plot_path, bbox_inches='tight', dpi=150)
        plt.close()  # Close the figure to free memory
        
        # Add to mapping
        slide_plot_mapping[slide_id] = str(plot_path)
    
    return slide_plot_mapping


def inject_plots_in_slides(project_id: str):
    """
    Inject generated plots into the HTML of appropriate slides
    
    Args:
        project_id: ID of the project to inject plots for
    """
    import json
    import re
    import base64
    from pathlib import Path
    from app.core.config import Config
    from app.core.logger import setup_logger
    
    logger = setup_logger(__name__)
    
    # Load the project structure to identify which slides have plots
    drafts_path = Config.PROJECTS_DIR / project_id / "slides" / "drafts.json"
    
    if not drafts_path.exists():
        logger.warning(f"Structure file not found at {drafts_path}")
        return
    
    with open(drafts_path, "r", encoding="utf-8") as f:
        structure = json.load(f)
    
    # Find slides that should have plots (those with chart_dataset)
    plot_slides = []
    for slide in structure.get("slides", []):
        if 'chart_dataset' in slide:
            plot_slides.append(slide.get('id'))
    
    if not plot_slides:
        logger.info(f"No slides with chart datasets found for project {project_id}")
        return
    
    # Find the plot files that were generated
    plots_dir = Config.PROJECTS_DIR / project_id / "plots"
    if not plots_dir.exists():
        logger.info(f"No plots directory found for project {project_id}")
        return
    
    # Create a mapping of slide_id to plot_path
    plot_mapping = {}
    for plot_file in plots_dir.iterdir():
        if plot_file.suffix.lower() == '.png':
            # Extract slide_id from filename like "plot_{slide_id}_{idx}.png"
            filename = plot_file.name
            if filename.startswith('plot_'):
                parts = filename[5:-4].split('_')  # Remove 'plot_' prefix and '.png' suffix
                if parts and len(parts) >= 1:
                    slide_id = parts[0]
                    plot_mapping[slide_id] = str(plot_file)

    # Inject plots into the appropriate slides
    slides_dir = Config.PROJECTS_DIR / project_id / "slides"
    
    for slide_id in plot_slides:
        if slide_id in plot_mapping:
            slide_dir = slides_dir / slide_id
            slide_file = slide_dir / "slide.json"
            
            if slide_file.exists():
                try:
                    # Load the slide JSON
                    with open(slide_file, "r", encoding="utf-8") as f:
                        slide_data = json.load(f)
                    
                    # Read the plot image and encode it as base64
                    plot_path = plot_mapping[slide_id]
                    with open(plot_path, "rb") as img_file:
                        img_data = img_file.read()
                        img_base64 = base64.b64encode(img_data).decode('utf-8')
                    
                    # Create the image HTML to inject
                    img_html = f'<img src="data:image/png;base64,{img_base64}" alt="Generated chart" style="max-width:100%; max-height:100%; object-fit:contain;">'
                    
                    # Look for the visual slot in the HTML to inject the image
                    html_content = slide_data["html"]
                    
                    # First, try to find the data-visual-slot div and replace its content
                    visual_slot_pattern = re.compile(
                        r"(<div\b[^>]*data-visual-slot[^>]*>)(.*?)(</div>)",
                        re.IGNORECASE | re.DOTALL,
                    )
                    
                    match = visual_slot_pattern.search(html_content)
                    if match:
                        # Replace content inside the visual slot
                        start, end = match.span(2)
                        updated_html = html_content[:start] + img_html + html_content[end:]
                        slide_data["html"] = updated_html
                    else:
                        # If no visual slot found, try to inject in the slide-visual div
                        slide_visual_pattern = re.compile(
                            r'(<div\s+[^>]*class\s*=\s*["\'][^"\']*slide-visual[^"\']*["\'][^>]*>)(.*?)(</div>)',
                            re.IGNORECASE | re.DOTALL,
                        )
                        
                        match = slide_visual_pattern.search(html_content)
                        if match:
                            start, end = match.span(2)
                            updated_html = html_content[:start] + img_html + html_content[end:]
                            slide_data["html"] = updated_html
                        else:
                            # If no appropriate slot found, append to the HTML
                            if "</body>" in html_content:
                                updated_html = html_content.replace("</body>", f"{img_html}</body>", 1)
                                slide_data["html"] = updated_html
                            elif "</html>" in html_content:
                                updated_html = html_content.replace("</html>", f"{img_html}</html>", 1)
                                slide_data["html"] = updated_html
                            else:
                                slide_data["html"] = html_content + img_html
                    
                    # Mark that this slide has a plot
                    slide_data["has_plot"] = True
                    slide_data["plot_path"] = plot_path
                    
                    # Save the updated slide data
                    with open(slide_file, "w", encoding="utf-8") as f:
                        json.dump(slide_data, f, ensure_ascii=False, indent=2)
                    
                    logger.info(f"Injected plot into slide {slide_id}")
                except Exception as e:
                    logger.error(f"Error injecting plot to slide {slide_id}: {str(e)}")
                    continue
