import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd
import os
from pathlib import Path
from ..core.config import Config


def generate_plots(structure_data, project_id):
    """Generate plots from chart datasets in presentation structure"""

    datasets = []
    slide_ids = []

    # Only generate plots for slides that explicitly request charts
    for slide in structure_data.get('slides', []):
        if (slide.get('layout') == 'chart' or slide.get('attachment_type') == 'chart') and 'chart_dataset' in slide:
            datasets.append(slide['chart_dataset'])
            slide_ids.append(slide['id'])

    if not datasets:
        return []

    # Create plots directory
    plots_dir = Path(Config.PROJECTS_DIR) / project_id / "slides" / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    generated_files = []

    # Generate plot for each dataset
    for i, (dataset, slide_id) in enumerate(zip(datasets, slide_ids)):
        df = pd.DataFrame(dataset)

        plt.figure(figsize=(10, 6))
        sns.set_style("whitegrid")

        # Create plot based on first two columns
        cols = df.columns.tolist()
        if len(cols) >= 2:
            sns.barplot(x=cols[0], y=cols[1], data=df)
            plt.xticks(rotation=45)

            # Save plot with unique name
            plot_path = plots_dir / f"chart_{slide_id}.png"
            plt.savefig(plot_path, bbox_inches='tight', dpi=300)
            plt.close()

            generated_files.append((slide_id, plot_path))

    return generated_files


