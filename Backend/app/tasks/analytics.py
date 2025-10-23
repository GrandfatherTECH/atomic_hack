"""
Analytics module for generating presentation charts and plots.
This module is called separately after slide generation.
"""

import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd
from pathlib import Path


def generate_plots_from_structure(structure_data, project_id, projects_dir_path):
    """
    Generate plots from chart datasets found in the presentation structure.
    
    Args:
        structure_data: The presentation structure containing chart datasets
        project_id: The project ID for creating output directory
        projects_dir_path: Path to the projects directory
        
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
    from os import makedirs
    plots_dir = Path(projects_dir_path) / project_id / "plots"
    makedirs(plots_dir, exist_ok=True)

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
                # Use scatterplot instead of displot to avoid possible import issues
                plt.figure(figsize=(10, 6))
                sns.scatterplot(data=df, x=x_col, y=y_col)
            elif len(df.columns) == 1:
                # If there's only one column, use it for a histogram
                col = df.columns[0]
                plt.figure(figsize=(10, 6))
                sns.histplot(data=df, x=col)
            else:
                continue
            
            # Save the plot
            plot_path = plots_dir / f"plot_{slide_id}_{i}.png"
            plt.savefig(plot_path, bbox_inches='tight', dpi=300)
            plt.close()  # Close the figure to free memory
            
            plot_paths.append(str(plot_path))
            
        except Exception as e:
            print(f"Error generating plot for slide {slide_id}: {str(e)}")
            continue
    
    return plot_paths

    
