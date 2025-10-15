import { useState, useEffect } from 'react';
import useProjectStore from '../store/projectStore';
import './Sidebar.css';

const Sidebar = ({ onCreateProject, onSelectProject, selectedProjectId }) => {
  const [theme, setTheme] = useState(() => {
    return localStorage.getItem('theme') || 'dark';
  });

  const projects = useProjectStore((state) => state.projects);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  };

  return (
    <div className="sidebar">
      <div className="sidebar-header">
        <div className="sidebar-logo">РОСАТОМ</div>
        <button 
          className="theme-toggle" 
          onClick={toggleTheme}
          title={theme === 'dark' ? 'Светлая тема' : 'Темная тема'}
        >
          {theme === 'dark' ? '☀️' : '🌙'}
        </button>
      </div>

      <div className="sidebar-content">
        <button className="create-project-btn" onClick={onCreateProject}>
          <span className="plus-icon">+</span>
          Создать проект
        </button>

        <div className="projects-list">
          <div className="projects-label">Проекты</div>
          {projects.length === 0 ? (
            <div className="no-projects">Нет проектов</div>
          ) : (
            projects.map((project) => (
              <div
                key={project.id}
                className={`project-item ${
                  selectedProjectId === project.id ? 'active' : ''
                } ${project.isMissing ? 'missing' : ''}`}
                onClick={() => !project.isMissing && onSelectProject(project.id)}
              >
                <div className="project-icon">📊</div>
                <div className="project-info">
                  <div className="project-name">{project.name}</div>
                  {project.isMissing && (
                    <div className="project-status missing">Недоступен</div>
                  )}
                  {project.status && !project.isMissing && (
                    <div className="project-status">{getStatusText(project.status)}</div>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};

function getStatusText(status) {
  const statusMap = {
    new: 'Новый',
    indexing: 'Индексация...',
    indexed: 'Проиндексирован',
    generating_structure: 'Генерация структуры...',
    structure_ready: 'Структура готова',
    generating_slides: 'Генерация слайдов...',
    completed: 'Готов',
    failed: 'Ошибка',
  };
  return statusMap[status] || status;
}

export default Sidebar;
