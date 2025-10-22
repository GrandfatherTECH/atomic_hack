import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import useProjectStore from '../store/projectStore';
import { modelsApi } from '../api/apiClient';
import ErrorBanner from '../components/ErrorBanner';
import './HomePage.css';

const TTL_OPTIONS = [
  { value: 24, label: '24h' },
  { value: 72, label: '3d' },
  { value: 168, label: '1w' },
  { value: 720, label: '30d' },
];

export default function HomePage() {
  const navigate = useNavigate();
  const {
    createProject,
    projects,
    error,
    clearError,
    loading,
    removeLocalProject,
  } = useProjectStore();
  const [projectName, setProjectName] = useState('');
  const [selectedTTL, setSelectedTTL] = useState(168); // Default 1 week
  const [prompt, setPrompt] = useState('');
  const [theme, setTheme] = useState('professional');
  const [style, setStyle] = useState('formal');
  const [model, setModel] = useState('llama-3.1-8b-instruct-fp8');
  const [availableOptions, setAvailableOptions] = useState(null);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [darkMode, setDarkMode] = useState(() => {
    return localStorage.getItem('theme') === 'light' ? false : true;
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', darkMode ? 'dark' : 'light');
    localStorage.setItem('theme', darkMode ? 'dark' : 'light');
  }, [darkMode]);

  useEffect(() => {
    // Load available models, themes, and styles
    const loadOptions = async () => {
      try {
        const options = await modelsApi.getAll();
        setAvailableOptions(options);
        if (options.models && options.models.length > 0) {
          setModel(options.default_model || options.models[0].id);
        }
      } catch (err) {
        console.error('Failed to load options:', err);
        // Set default fallback options
        setAvailableOptions({
          models: [
            { id: 'llama-3.1-8b-instruct-fp8', name: 'Llama 3.1 8B' },
          ],
          themes: [
            { id: 'professional', name: 'Professional' },
          ],
          styles: [
            { id: 'formal', name: 'Formal' },
          ],
        });
      }
    };
    loadOptions();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!projectName.trim()) {
      return;
    }

    try {
      const project = await createProject({
        name: projectName.trim(),
        ttl_hours: selectedTTL,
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

      navigate(`/project/${project.id}`);
    } catch (err) {
      console.error('Failed to create project:', err);
    }
  };

  const recentProjects = projects.slice(-3).reverse();

  return (
    <div className="home-page">
      <button 
        className="theme-toggle-home"
        onClick={() => setDarkMode(!darkMode)}
        title={darkMode ? 'Светлая тема' : 'Темная тема'}
      >
        {darkMode ? '☀️' : '🌙'}
      </button>
      
      <div className="home-container">
        <div className="home-header">
          <svg className="home-logo" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          <h1 className="home-title">BAutoPresentation</h1>
          <p className="home-subtitle">
            Create stunning presentations with AI in minutes
          </p>
        </div>

        <div className="home-card">
          {error && <ErrorBanner error={error} onClose={clearError} />}

          <form className="project-form" onSubmit={handleSubmit}>
            <div className="form-row">
              <div className="form-group form-group-flex">
                <label className="form-label" htmlFor="project-name">
                  Название проекта
                </label>
                <input
                  id="project-name"
                  type="text"
                  placeholder="Моя презентация"
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                  required
                  autoFocus
                />
              </div>

              <div className="form-group form-group-compact">
                <label className="form-label">Время жизни</label>
                <div className="compact-select-group">
                  {TTL_OPTIONS.map((option) => (
                    <button
                      key={option.value}
                      type="button"
                      className={`compact-option ${selectedTTL === option.value ? 'selected' : ''}`}
                      onClick={() => setSelectedTTL(option.value)}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="prompt">
                Что вы хотите создать?
              </label>
              <textarea
                id="prompt"
                placeholder="Например: Создай презентацию для инвесторов о нашем стартапе с акцентом на финансовые показатели..."
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                rows={3}
              />
            </div>

            <div className="form-row">
              <div className="form-group">
                <label className="form-label" htmlFor="theme">
                  Тема
                </label>
                <select
                  id="theme"
                  value={theme}
                  onChange={(e) => setTheme(e.target.value)}
                  className="form-select"
                >
                  {availableOptions?.themes?.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  )) || (
                    <>
                      <option value="professional">Professional</option>
                      <option value="creative">Creative</option>
                      <option value="minimal">Minimal</option>
                    </>
                  )}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="style">
                  Стиль
                </label>
                <select
                  id="style"
                  value={style}
                  onChange={(e) => setStyle(e.target.value)}
                  className="form-select"
                >
                  {availableOptions?.styles?.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  )) || (
                    <>
                      <option value="formal">Formal</option>
                      <option value="casual">Casual</option>
                      <option value="technical">Technical</option>
                    </>
                  )}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="model">
                  AI Модель
                </label>
                <select
                  id="model"
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  className="form-select"
                >
                  {availableOptions?.models?.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  )) || (
                    <option value="llama-3.1-8b-instruct-fp8">Llama 3.1 8B</option>
                  )}
                </select>
              </div>
            </div>

            <button
              type="submit"
              className="btn btn-primary submit-btn"
              disabled={loading || !projectName.trim()}
            >
              {loading ? (
                <>
                  <span className="spinner" />
                  Создание...
                </>
              ) : (
                <>
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" />
                  </svg>
                  Создать проект
                </>
              )}
            </button>
          </form>
        </div>

        {recentProjects.length > 0 && (
          <div className="recent-projects">
            <h3 className="recent-title">Недавние проекты</h3>
            <div className="recent-list">
              {recentProjects.map((project) => (
                <button
                  key={project.id}
                  className={`recent-item ${project.isMissing ? 'missing' : ''}`}
                  onClick={() => !project.isMissing && navigate(`/project/${project.id}`)}
                  disabled={project.isMissing}
                >
                  <svg className="recent-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                  <span className="recent-name">{project.name}</span>
                  {project.isMissing ? (
                    <span className="recent-badge missing">Удален</span>
                  ) : (
                    <svg className="recent-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M9 5l7 7-7 7" />
                    </svg>
                  )}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
