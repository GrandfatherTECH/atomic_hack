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
