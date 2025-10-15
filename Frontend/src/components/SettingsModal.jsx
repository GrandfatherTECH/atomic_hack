import { useState, useEffect } from 'react';
import { modelsApi } from '../api/apiClient';
import './SettingsModal.css';

const SettingsModal = ({ isOpen, onClose, currentSettings, onSave }) => {
  const [settings, setSettings] = useState({
    model: 'gpt-4o-mini',
  });
  const [models, setModels] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (currentSettings) {
      setSettings((prev) => ({ ...prev, ...currentSettings }));
    }
  }, [currentSettings]);

  useEffect(() => {
    if (isOpen) {
      loadModels();
    }
  }, [isOpen]);

  const loadModels = async () => {
    setLoading(true);
    try {
      const modelsData = await modelsApi.getAll();
      setModels(modelsData.models || []);
    } catch (error) {
      console.error('Failed to load models:', error);
      // Fallback to default models if API fails
      setModels([
        { id: 'gpt-4o-mini', name: 'GPT-4o Mini', provider: 'openai' },
        { id: 'gpt-4o', name: 'GPT-4o', provider: 'openai' },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleChange = (key, value) => {
    setSettings((prev) => ({ ...prev, [key]: value }));
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    onSave(settings);
  };

  const handleClose = () => {
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="modal-overlay" onClick={handleClose}>
      <div className="modal-content settings-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>Настройки презентации</h2>
          <button className="modal-close" onClick={handleClose}>
            ×
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-body">
            <div className="settings-section">
              <div className="form-group">
                <label htmlFor="model">Языковая модель</label>
                {loading ? (
                  <div className="loading-models">Загрузка моделей...</div>
                ) : (
                  <select
                    id="model"
                    value={settings.model}
                    onChange={(e) => handleChange('model', e.target.value)}
                  >
                    {models.map((model) => (
                      <option key={model.id} value={model.id}>
                        {model.name} ({model.provider})
                      </option>
                    ))}
                  </select>
                )}
                <span className="form-help">
                  Выберите AI модель для генерации контента
                </span>
              </div>
            </div>
          </div>

          <div className="modal-footer">
            <button type="button" className="btn-secondary" onClick={handleClose}>
              Отмена
            </button>
            <button type="submit" className="btn-primary">
              Сохранить
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default SettingsModal;
