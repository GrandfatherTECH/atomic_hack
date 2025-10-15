import './ProgressBar.css';

export default function ProgressBar({ progress = 0, label = '', showPercentage = true }) {
  const percentage = Math.round(Math.min(Math.max(progress, 0), 100));

  return (
    <div className="progress-bar">
      {(label || showPercentage) && (
        <div className="progress-label">
          <span>{label}</span>
          {showPercentage && <span>{percentage}%</span>}
        </div>
      )}
      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${percentage}%` }} />
      </div>
    </div>
  );
}
