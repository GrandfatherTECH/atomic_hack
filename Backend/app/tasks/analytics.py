import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd
import os
from pathlib import Path
from ..core.config import Config


def generate_plots_from_structure(structure_data, project_id):
    """
    Generate plots from chart datasets found in the presentation structure.
    
    Args:
        structure_data: The presentation structure containing chart datasets
        project_id: The project ID for creating output directory
        
    Returns:
        List of paths to generated plot files
    """
    datasets = []

    # Looking for chart datasets in slides
    slides = structure_data.get("slides", [])
    for slide in slides:
        if 'chart_dataset' in slide:
            datasets.append({
                'data': slide['chart_dataset'],
                'slide_id': slide.get('id', 'unknown'),
                'title': slide.get('title', 'Chart')
            })

    if not datasets:
        return []

    # Create directory for plots
    plots_dir = Config.PROJECTS_DIR / project_id / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    plot_paths = []
    
    for i, dataset_info in enumerate(datasets):
        chart_data = dataset_info['data']
        slide_id = dataset_info['slide_id']
        
        try:
            # Convert the chart dataset to pandas DataFrame
            # The chart_dataset should be a dict like {'x': [...], 'y': [...]} or list of dicts
            if isinstance(chart_data, dict):
                df = pd.DataFrame(chart_data)
            elif isinstance(chart_data, list):
                df = pd.DataFrame(chart_data)
            else:
                continue
            
            # Create the plot - using displot as per original intention
            if len(df.columns) >= 2:
                # Use the first two columns for x and y
                x_col = df.columns[0]
                y_col = df.columns[1]
                plt.figure(figsize=(10, 6))
                sns.displot(data=df, x=x_col, y=y_col)
            else:
                plt.figure(figsize=(10, 6))
                # If there's only one column, use it for a histogram
                col = df.columns[0] if len(df.columns) > 0 else df.index
                if col in df.columns:
                    sns.histplot(data=df, x=col)
                else:
                    # If there's no named column, just use the dataframe itself
                    sns.histplot(data=df)
            
            # Save the plot
            plot_path = plots_dir / f"plot_{slide_id}_{i}.png"
            plt.savefig(plot_path, bbox_inches='tight', dpi=300)
            plt.close()  # Close the figure to free memory
            
            plot_paths.append(str(plot_path))
            
        except Exception as e:
            print(f"Error generating plot for slide {slide_id}: {str(e)}")
            continue
    
    return plot_paths

    
