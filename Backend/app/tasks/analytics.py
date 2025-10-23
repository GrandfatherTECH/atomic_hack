import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd
from pathlib import Path
from app.core.logger import setup_logger

logger = setup_logger(__name__)


def generate_plots(project_id: str, slides_data: list) -> list:
    """Generate plots from chart datasets in slides

    Args:
        project_id: ID of the project
        slides_data: List of slide data containing chart_datasets

    Returns:
        List of paths to generated plot images
    """
    plot_paths = []

    # Create plots directory if it doesn't exist
    plots_dir = Path("data") / "projects" / project_id / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    for idx, slide in enumerate(slides_data):
        if not isinstance(slide, dict):
            continue

        generated_content = slide.get("generated_content", {})
        dataset = None

        # Try to find chart_dataset in different possible locations
        if "chart_dataset" in generated_content:
            dataset = generated_content["chart_dataset"]
        elif "data" in generated_content:
            dataset = generated_content["data"]

        if dataset:
            try:
                # Convert dataset to pandas DataFrame
                df = pd.DataFrame(dataset)

                # Create the plot
                plt.figure(figsize=(12, 8))
                sns.displot(data=df, x=df.columns[0], y=df.columns[1])

                # Save plot
                plot_path = plots_dir / f"plot_{idx}.png"
                plt.savefig(plot_path)
                plt.close()

                plot_paths.append(plot_path)
                logger.info(f"Generated plot {plot_path}")

            except Exception as e:
                logger.error(f"Error generating plot for slide {idx}: {str(e)}")
                continue

    return plot_paths


