import { useState } from 'react';
import './CreateProjectModal.css';

const CreateProjectModal = ({ isOpen, onClose, onCreate }) => {
  const [projectName, setProjectName] = useState('');
  const [ttlHours, setTtlHours] = useState(72); // Default 3 days
  const [isCreating, setIsCreating] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!projectName.trim()) return;

    setIsCreating(true);
    try {
      await onCreate({ name: projectName.trim(), ttl_hours: ttlHours });
      setProjectName('');
      setTtlHours(72);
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
              <label htmlFor="ttl-hours">Срок хранения проекта (в часах)</label>
              <input
                id="ttl-hours"
                type="number"
                min="1"
                max="720"
                value={ttlHours}
                onChange={(e) => setTtlHours(parseInt(e.target.value) || 72)}
                disabled={isCreating}
              />
              <span className="form-help">
                Время, в течение которого проект будет доступен на сервере. По истечении срока проект будет автоматически удален. 
                Рекомендуется: 72 часа (3 дня).
              </span>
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
