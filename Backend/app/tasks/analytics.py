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
        # Add more robust error checking
        if not chart_dataset:
            logger.error("Empty chart dataset")
            return None
            
        if not isinstance(chart_dataset, dict):
            logger.error(f"Invalid chart dataset type: {type(chart_dataset)}")
            return None
            
        # Convert string values to numbers if needed
        for key, values in chart_dataset.items():
            if isinstance(values, list) and all(isinstance(v, (int, float, str)) for v in values):
                chart_dataset[key] = [float(v) if isinstance(v, (int, str)) else v for v in values]
        
        # Get the column names (should be exactly 2)
        columns = list(chart_dataset.keys())
        if len(columns) != 2:
            logger.error(f"Expected 2 columns, got {len(columns)}")
            return None
            
        # Create DataFrame
        df = pd.DataFrame(chart_dataset)
        
        # Create figure with specific size for slides
        plt.figure(figsize=(12, 8))
        
        # Create chart using seaborn
        sns.barplot(data=df, x=columns[0], y=columns[1])
        
        # Customize appearance
        plt.title(f"{columns[1]} by {columns[0]}")
        plt.xticks(rotation=45)
        plt.tight_layout()
        
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save chart
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        # Return HTML for embedding
        return f'<img src="{output_path.name}" alt="Data visualization" style="width:100%; height:auto;">'
    
    except Exception as e:
        logger.error(f"Error generating chart: {str(e)}")
        return None


