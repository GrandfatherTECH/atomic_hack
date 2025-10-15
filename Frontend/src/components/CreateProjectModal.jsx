import { useState } from 'react';
import './CreateProjectModal.css';

const TTL_OPTIONS = [
  { value: 1, label: '1ч' },
  { value: 3, label: '3ч' },
  { value: 12, label: '12ч' },
  { value: 24, label: '24ч' },
  { value: 72, label: '3д' },
  { value: 168, label: '7д' },
];

const CreateProjectModal = ({ isOpen, onClose, onCreate }) => {
  const [projectName, setProjectName] = useState('');
  const [ttlHours, setTtlHours] = useState(72); // Default 3 days
  const [prompt, setPrompt] = useState('');
  const [theme, setTheme] = useState('professional');
  const [style, setStyle] = useState('formal');
  const [model, setModel] = useState('llama-3.1-8b-instruct-fp8');
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [isCreating, setIsCreating] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!projectName.trim()) return;

    setIsCreating(true);
    try {
      await onCreate({
        name: projectName.trim(),
        ttl_hours: ttlHours,
        settings: {
          presentation: {
            prompt: prompt.trim() || 'Создай презентацию на основе загруженных документов',
            theme,
            style,
            model,
          }
        },
        status: 'created',
      });
      // Reset form after successful creation
      setProjectName('');
      setTtlHours(72);
      setPrompt('');
      setTheme('professional');
      setStyle('formal');
      setModel('llama-3.1-8b-instruct-fp8');
      setShowAdvanced(false);
      onClose();
    } catch (error) {
      console.error('Failed to create project:', error);
    } finally {
      setIsCreating(false);
    }
  };

  const handleClose = () => {
    if (!isCreating) {
      setProjectName('');
      setTtlHours(72);
      setPrompt('');
      setTheme('professional');
      setStyle('formal');
      setModel('llama-3.1-8b-instruct-fp8');
      setShowAdvanced(false);
      onClose();
    }
  };

  if (!isOpen) return null;

  return (
    <div className="modal-overlay" onClick={handleClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>Создать проект</h2>
          <button 
            className="modal-close" 
            onClick={handleClose}
            disabled={isCreating}
          >
            ×
          </button>
        </div>
        <form onSubmit={handleSubmit}>
          <div className="modal-body">
            <div className="form-group">
              <label htmlFor="project-name">Название проекта</label>
              <input
                id="project-name"
                type="text"
                value={projectName}
                onChange={(e) => setProjectName(e.target.value)}
                placeholder="Введите название проекта"
                autoFocus
                disabled={isCreating}
              />
            </div>
            
            <div className="form-group">
              <label>Срок хранения проекта</label>
              <div className="compact-select-group">
                {TTL_OPTIONS.map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    className={`compact-option ${ttlHours === option.value ? 'selected' : ''}`}
                    onClick={() => setTtlHours(option.value)}
                    disabled={isCreating}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
              <span className="form-help">
                Время, в течение которого проект будет доступен на сервере. По истечении срока проект будет автоматически удален. 
                Рекомендуется: 72 часа (3 дня).
              </span>
            </div>

            <div className="advanced-settings">
              <button 
                type="button" 
                className="advanced-toggle"
                onClick={() => setShowAdvanced(!showAdvanced)}
              >
                <span className={`toggle-icon ${showAdvanced ? 'expanded' : ''}`}>▼</span>
                Тонкая настройка
              </button>
              
              {showAdvanced && (
                <div className="advanced-content">
                  <div className="form-row">
                    <div className="form-group">
                      <label htmlFor="theme">Тема</label>
                      <select
                        id="theme"
                        value={theme}
                        onChange={(e) => setTheme(e.target.value)}
                        disabled={isCreating}
                        className="form-select"
                      >
                        <option value="professional">Professional</option>
                        <option value="creative">Creative</option>
                        <option value="minimal">Minimal</option>
                      </select>
                    </div>

                    <div className="form-group">
                      <label htmlFor="style">Стиль</label>
                      <select
                        id="style"
                        value={style}
                        onChange={(e) => setStyle(e.target.value)}
                        disabled={isCreating}
                        className="form-select"
                      >
                        <option value="formal">Formal</option>
                        <option value="casual">Casual</option>
                        <option value="technical">Technical</option>
                      </select>
                    </div>
                  </div>

                  <div className="form-group">
                    <label htmlFor="model">AI Модель</label>
                    <select
                      id="model"
                      value={model}
                      onChange={(e) => setModel(e.target.value)}
                      disabled={isCreating}
                      className="form-select"
                    >
                      <option value="llama-3.1-8b-instruct-fp8">Llama 3.1 8B</option>
                      <option value="gpt-4o-mini">GPT-4o Mini</option>
                      <option value="gpt-4o">GPT-4o</option>
                    </select>
                  </div>

                  <div className="form-group">
                    <label htmlFor="prompt">Промпт</label>
                    <textarea
                      id="prompt"
                      placeholder="Например: Создай презентацию для инвесторов о нашем стартапе с акцентом на финансовые показатели..."
                      value={prompt}
                      onChange={(e) => setPrompt(e.target.value)}
                      rows={3}
                      disabled={isCreating}
                      className="form-textarea"
                    />
                  </div>
                </div>
              )}
            </div>
          </div>
          <div className="modal-footer">
            <button
              type="button"
              className="btn-secondary"
              onClick={handleClose}
              disabled={isCreating}
            >
              Отмена
            </button>
            <button
              type="submit"
              className="btn-primary"
              disabled={!projectName.trim() || isCreating}
            >
              {isCreating ? 'Создание...' : 'Создать'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default CreateProjectModal;
