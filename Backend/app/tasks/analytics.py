import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd
import json
from pathlib import Path
import io
import base64
from typing import Literal, Optional

ChartType = Literal['content_distribution', 'word_count', 'image_ratio']

def generate_chart(chart_type: ChartType, slides_data: list, **kwargs) -> dict:
    """Generate a specific chart type for the presentation"""
    
    plt.style.use('seaborn')
    plt.figure(figsize=(kwargs.get('width', 10), kwargs.get('height', 6)))
    
    if chart_type == 'content_distribution':
        data = {
            'total_slides': len(slides_data),
            'slides_with_images': sum(1 for slide in slides_data if 'img' in str(slide.get('html', ''))),
            'slides_with_text': sum(1 for slide in slides_data if len(str(slide.get('html', ''))) > 100)
        }
        sns.barplot(x=list(data.keys()), y=list(data.values()))
        plt.title('Slide Content Distribution')
        plt.xticks(rotation=45)
        
    elif chart_type == 'word_count':
        word_counts = [len(str(slide.get('html', '')).split()) for slide in slides_data]
        sns.histplot(word_counts, bins=20)
        plt.title('Words per Slide Distribution')
        plt.xlabel('Word Count')
        plt.ylabel('Number of Slides')
        
    elif chart_type == 'image_ratio':
        image_counts = [str(slide.get('html', '')).count('<img') for slide in slides_data]
        plt.pie([sum(count == 0 for count in image_counts),
                sum(count > 0 for count in image_counts)],
               labels=['Text Only', 'With Images'],
               autopct='%1.1f%%')
        plt.title('Slides with Images vs Text Only')

    # Convert plot to base64 image
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', bbox_inches='tight', dpi=300)
    plt.close()
    buffer.seek(0)
    
    return {
        'type': chart_type,
        'image': base64.b64encode(buffer.getvalue()).decode(),
        'metadata': {
            'title': plt.gca().get_title(),
            'timestamp': pd.Timestamp.now().isoformat()
        }
    }

def get_available_chart_types() -> list[dict]:
    """Return list of available chart types with their descriptions"""
    return [
        {
            'type': 'content_distribution',
            'title': 'Content Distribution',
            'description': 'Shows distribution of different content types across slides'
        },
        {
            'type': 'word_count',
            'title': 'Word Count Distribution',
            'description': 'Shows distribution of word counts per slide'
        },
        {
            'type': 'image_ratio',
            'title': 'Image vs Text Ratio',
            'description': 'Shows proportion of slides with images vs text-only slides'
        }
    ]

def create_chart_slide(chart_data: dict) -> dict:
    """Create a slide structure for a chart"""
    return {
        'type': 'chart',
        'title': chart_data['metadata']['title'],
        'html': f"""
        <div class="chart-slide" data-chart-type="{chart_data['type']}">
            <h2>{chart_data['metadata']['title']}</h2>
            <img src="data:image/png;base64,{chart_data['image']}" 
                 alt="{chart_data['metadata']['title']}"
                 style="max-width: 90%; max-height: 70%;">
            <div class="chart-metadata">
                Generated: {chart_data['metadata']['timestamp']}
            </div>
        </div>
        """
    }
