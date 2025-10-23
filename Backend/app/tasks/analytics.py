import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd
from pathlib import Path
from typing import Dict, Any, Optional
from ..core.logger import setup_logger

logger = setup_logger(__name__)

def generate_chart_for_slide(chart_dataset: Dict[str, Any], output_path: Path) -> Optional[str]:
    """Generate a chart from dataset and save it to the specified path"""
    try:
        if not chart_dataset:
            logger.error("Empty chart dataset")
            return None
            
        if not isinstance(chart_dataset, dict):
            logger.error(f"Invalid chart dataset type: {type(chart_dataset)}")
            return None

        # Ensure we have the correct data structure
        if len(chart_dataset) != 2:
            logger.error(f"Expected 2 columns in dataset, got {len(chart_dataset)}")
            return None

        # Create DataFrame safely
        try:
            df = pd.DataFrame(chart_dataset)
        except Exception as e:
            logger.error(f"Failed to create DataFrame: {str(e)}")
            return None

        # Create and save chart
        plt.figure(figsize=(12, 8))
        try:
            x_col, y_col = df.columns
            sns.barplot(data=df, x=x_col, y=y_col)
            plt.title(f"{y_col} by {x_col}")
            plt.xticks(rotation=45)
            plt.tight_layout()
            
            output_path.parent.mkdir(parents=True, exist_ok=True)
            plt.savefig(output_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            return f'<img src="{output_path.name}" alt="Data visualization" style="width:100%; height:auto;">'
        except Exception as e:
            logger.error(f"Failed to generate chart: {str(e)}")
            plt.close()
            return None
            
    except Exception as e:
        logger.error(f"Error in chart generation: {str(e)}")
        return None


