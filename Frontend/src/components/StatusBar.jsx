import './StatusBar.css';

const StatusBar = ({ taskStatus, currentProject }) => {
  const getStageInfo = () => {
    if (!currentProject) {
      return { stage: 'idle', text: 'Выберите проект', progress: 0 };
    }

    const status = currentProject.status;
    
    if (status === 'indexing' || (taskStatus && taskStatus.status === 'processing' && taskStatus.task_type === 'indexing')) {
      return { 
        stage: 'indexing', 
        text: 'Индексация файлов...', 
        progress: taskStatus?.progress || 30,
        animated: true
      };
    }
    
    if (status === 'indexed') {
      return { stage: 'indexed', text: 'Файлы проиндексированы', progress: 100 };
    }
    
    if (status === 'generating_structure' || (taskStatus && taskStatus.task_type === 'structure_generation')) {
      return { 
        stage: 'generating_structure', 
        text: 'Генерация структуры презентации...', 
        progress: taskStatus?.progress || 50,
        animated: true
      };
    }
    
    if (status === 'structure_ready') {
      return { stage: 'structure_ready', text: 'Структура готова', progress: 100 };
    }
    
    if (status === 'generating_slides' || (taskStatus && taskStatus.task_type === 'slide_generation')) {
      const total = taskStatus?.total || 0;
      const current = taskStatus?.current || 0;
      const progress = total > 0 ? (current / total) * 100 : 0;
      
      return { 
        stage: 'generating_slides', 
        text: `Генерация слайдов... (${current}/${total})`, 
        progress: Math.round(progress),
        animated: true
      };
    }
    
    if (status === 'completed') {
      return { stage: 'completed', text: 'Презентация готова', progress: 100 };
    }
    
    if (status === 'failed' || (taskStatus && taskStatus.status === 'failed')) {
      return { 
        stage: 'failed', 
        text: taskStatus?.message || 'Произошла ошибка', 
        progress: 0,
        error: true
      };
    }
    
    return { stage: 'idle', text: 'Готов к работе', progress: 0 };
  };

  const stageInfo = getStageInfo();

  return (
    <div className={`status-bar ${stageInfo.error ? 'error' : ''}`}>
      <div className="status-bar-content">
        <div className="status-icon">
          {stageInfo.animated ? (
            <div className="spinner"></div>
          ) : stageInfo.error ? (
            '⚠️'
          ) : stageInfo.progress === 100 ? (
            '✓'
          ) : (
            '○'
          )}
        </div>
        <div className="status-text">{stageInfo.text}</div>
        {stageInfo.progress > 0 && (
          <div className="status-progress-text">{stageInfo.progress}%</div>
        )}
      </div>
      {stageInfo.progress > 0 && !stageInfo.error && (
        <div className="status-progress-bar">
          <div 
            className={`status-progress-fill ${stageInfo.animated ? 'animated' : ''}`}
            style={{ width: `${stageInfo.progress}%` }}
          ></div>
        </div>
      )}
    </div>
  );
};

export default StatusBar;
