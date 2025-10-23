import './SlideVisualization.css';

function ChartVisualization({ chart }) {
  if (!chart?.data?.length) {
    return null;
  }

  const dataWithNumbers = chart.data.map((item) => {
    const numericValue = typeof item.value === 'number' ? item.value : null;
    const displayValue = item.displayValue || (numericValue !== null ? `${numericValue}` : '');
    return {
      label: item.label,
      numericValue,
      displayValue,
      comment: item.comment,
    };
  });

  const maxValue = dataWithNumbers.reduce((max, item) => {
    if (item.numericValue === null) return max;
    return Math.max(max, Math.abs(item.numericValue));
  }, 0);

  const safeMax = maxValue > 0 ? maxValue : 1;

  return (
    <div className="slide-visualization-card" data-type="chart">
      {chart.chartType && (
        <div className="slide-visualization-caption">{chart.chartType}</div>
      )}
      <div className="slide-chart-list">
        {dataWithNumbers.map((item, index) => {
          const width = item.numericValue !== null
            ? Math.max(6, Math.min(100, (Math.abs(item.numericValue) / safeMax) * 100))
            : 55;

          const valueLabel = chart.unit && !item.displayValue?.includes(chart.unit)
            ? `${item.displayValue} ${chart.unit}`.trim()
            : item.displayValue;

          return (
            <div key={`${item.label}-${index}`} className="slide-chart-row">
              <div className="slide-chart-header">
                <div className="slide-chart-label">{item.label}</div>
                {valueLabel && (
                  <div className="slide-chart-value">{valueLabel}</div>
                )}
              </div>
              <div className="slide-chart-bar-track">
                <div
                  className="slide-chart-bar"
                  style={{ width: `${width}%` }}
                />
              </div>
              {item.comment && (
                <div className="slide-chart-comment">{item.comment}</div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function DiagramVisualization({ diagram }) {
  if (!diagram?.nodes?.length) {
    return null;
  }

  return (
    <div className="slide-visualization-card" data-type="diagram">
      {diagram.diagramType && (
        <div className="slide-visualization-caption">{diagram.diagramType}</div>
      )}
      <div className="slide-diagram-flow">
        {diagram.nodes.map((node, index) => (
          <div key={`${node.id || index}-${node.label}`} className="slide-diagram-step">
            <div className="slide-diagram-index">{index + 1}</div>
            <div className="slide-diagram-text">{node.label}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function SlideVisualization({ visualization }) {
  if (!visualization || !visualization.kind) {
    return null;
  }

  if (visualization.kind === 'chart') {
    return <ChartVisualization chart={visualization} />;
  }

  if (visualization.kind === 'diagram') {
    return <DiagramVisualization diagram={visualization} />;
  }

  return null;
}
