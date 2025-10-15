import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import useProjectStore from '../store/projectStore';
import ErrorBanner from '../components/ErrorBanner';
import './SettingsPage.css';

export default function SettingsPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { currentProject, loadProject, updateSettings, error, clearError, loading } = useProjectStore();

  const [settings, setSettings] = useState({
    theme: 'default',
    role: 'professional',
    tone: 'formal',
    model: 'gpt-4',
    font: 'Arial',
  });

  useEffect(() => {
    if (projectId && !currentProject) {
      loadProject(projectId);
    }
  }, [projectId, currentProject, loadProject]);

  useEffect(() => {
    if (currentProject?.settings) {
      setSettings((prev) => ({ ...prev, ...currentProject.settings }));
    }
  }, [currentProject]);

  const handleChange = (key, value) => {
    setSettings((prev) => ({ ...prev, [key]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      await updateSettings(projectId, settings);
      navigate(`/project/${projectId}`);
    } catch (err) {
      console.error('Failed to update settings:', err);
    }
  };

  const handleCancel = () => {
    navigate(`/project/${projectId}`);
  };

  return (
    <div className="settings-page">
      <div className="settings-header">
        <h1 className="settings-title">Presentation Settings</h1>
        <p className="settings-description">
          Customize the style and tone of your presentation
        </p>
      </div>

      {error && <ErrorBanner error={error} onClose={clearError} />}

      <form className="settings-form" onSubmit={handleSubmit}>
        <div className="settings-section">
          <h3 className="section-title">Theme</h3>
          <div className="form-group">
            <label className="form-label" htmlFor="theme">
              Presentation Theme
            </label>
            <select
              id="theme"
              value={settings.theme}
              onChange={(e) => handleChange('theme', e.target.value)}
            >
              <option value="default">Default</option>
              <option value="modern">Modern</option>
              <option value="minimal">Minimal</option>
              <option value="corporate">Corporate</option>
              <option value="creative">Creative</option>
            </select>
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="font">
              Font Family
            </label>
            <select
              id="font"
              value={settings.font}
              onChange={(e) => handleChange('font', e.target.value)}
            >
              <option value="Arial">Arial</option>
              <option value="Calibri">Calibri</option>
              <option value="Times New Roman">Times New Roman</option>
              <option value="Helvetica">Helvetica</option>
              <option value="Georgia">Georgia</option>
            </select>
          </div>
        </div>

        <div className="settings-section">
          <h3 className="section-title">Content Style</h3>
          <div className="form-group">
            <label className="form-label" htmlFor="role">
              Presenter Role
            </label>
            <select
              id="role"
              value={settings.role}
              onChange={(e) => handleChange('role', e.target.value)}
            >
              <option value="professional">Professional</option>
              <option value="educator">Educator</option>
              <option value="researcher">Researcher</option>
              <option value="executive">Executive</option>
              <option value="consultant">Consultant</option>
            </select>
            <span className="form-help">
              The role influences content structure and terminology
            </span>
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="tone">
              Presentation Tone
            </label>
            <select
              id="tone"
              value={settings.tone}
              onChange={(e) => handleChange('tone', e.target.value)}
            >
              <option value="formal">Formal</option>
              <option value="casual">Casual</option>
              <option value="persuasive">Persuasive</option>
              <option value="educational">Educational</option>
              <option value="inspirational">Inspirational</option>
            </select>
            <span className="form-help">
              The tone affects language style and delivery approach
            </span>
          </div>
        </div>

        <div className="settings-section">
          <h3 className="section-title">AI Model</h3>
          <div className="form-group">
            <label className="form-label" htmlFor="model">
              Language Model
            </label>
            <select
              id="model"
              value={settings.model}
              onChange={(e) => handleChange('model', e.target.value)}
            >
              <option value="gpt-4">GPT-4 (Recommended)</option>
              <option value="gpt-3.5-turbo">GPT-3.5 Turbo (Faster)</option>
              <option value="claude-3">Claude 3</option>
            </select>
            <span className="form-help">
              Select the AI model for content generation
            </span>
          </div>
        </div>

        <div className="settings-actions">
          <button
            type="submit"
            className="btn btn-primary"
            disabled={loading}
          >
            {loading ? <span className="spinner" /> : null}
            Save Settings
          </button>
          <button
            type="button"
            className="btn btn-outline"
            onClick={handleCancel}
            disabled={loading}
          >
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}
