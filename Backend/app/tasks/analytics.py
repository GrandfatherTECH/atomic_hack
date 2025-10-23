import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd
import os
from ..api.routes.structure import export_json_structure
from ..core.config import Config


def generate_plots():

    datasets = []

    #looking for chart datasets
    for slides in export_json_structure:
        if 'chart_dataset' in slides:
            datasets.append(slides['chart_dataset'])

    #converting the datasets into pandas
    dfs = []
    for i in datasets:
        dfs.append(pd.DataFrame(i))

    for i in range(len(dfs)):
        plt.figure(figsize=(8, 6))
        sns.displot(data=dfs[i], x=dfs[i][0], y=dfs[i][1])
        plt.savefig(f"../static/plots")

    
