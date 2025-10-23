import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd
import os
from pathlib import Path
from ..api.routes.structure import export_json_structure
from ..core.config import Config


def generate_plots(project_id: str, slides_data: list):
    """Generate plots for slides that have chart_dataset specified"""

    for slide in slides_data:
        if 'chart_dataset' in slide:
            try:
                # Create DataFrame from the dataset
                df = pd.DataFrame(slide['chart_dataset'])

                # Generate plot
                plt.figure(figsize=(10, 6))
                sns.barplot(data=df, x=df.columns[0], y=df.columns[1])
                plt.title(slide.get('title', 'Chart'))

                # Save to project's slides directory
                slide_id = slide.get('id', 'unknown')
                output_dir = Path("data") / "projects" / project_id / "slides" / slide_id
                output_dir.mkdir(parents=True, exist_ok=True)

                plt.savefig(output_dir / "chart.png", bbox_inches='tight', dpi=300)
                plt.close()

            except Exception as e:
                print(f"Error generating plot for slide {slide.get('id')}: {str(e)}")
                continue


