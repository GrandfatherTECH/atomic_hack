import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import useProjectStore from '../store/projectStore';
import './Layout.css';

export default function Layout({ children }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [theme, setTheme] = useState(() => {
    return localStorage.getItem('theme') || import.meta.env.VITE_DEFAULT_THEME || 'dark';
  });

  const {
    projects,
    currentProjectId,
    switchProject,
    deleteProject,
    removeLocalProject,
  } = useProjectStore();

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  };

  const toggleSidebar = () => {
    setSidebarOpen((prev) => !prev);
  };

  const handleNewProject = () => {
    navigate('/');
    setSidebarOpen(false);
  };

  const handleProjectClick = (project) => {
    if (project.isMissing) {
      return;
    }

    switchProject(project.id);
    navigate(`/project/${project.id}`);
    setSidebarOpen(false);
  };

  const handleDeleteProject = async (e, projectId) => {
    e.stopPropagation();
    if (window.confirm('Are you sure you want to delete this project?')) {
      try {
        await deleteProject(projectId);
      } catch (error) {
        console.error('Failed to delete project:', error);
      }
    }
  };

  const getProjectStatus = (project) => {
    if (project.isMissing) {
      return 'missing';
    }
    return project.status || 'created';
  };

  return (
    <div className="layout">
      {/* Sidebar */}
      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-header">
          <button className="new-project-btn" onClick={handleNewProject}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M12 5v14M5 12h14" />
            </svg>
            New Project
          </button>
        </div>

        <div className="sidebar-content">
          {projects.length === 0 ? (
            <div className="empty-state">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M9 12h6M12 9v6M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              <p>No projects yet</p>
            </div>
          ) : (
            <ul className="project-list">
              {projects.map((project) => (
                <li
                  key={project.id}
                  className={`project-item ${currentProjectId === project.id ? 'active' : ''} ${project.isMissing ? 'missing' : ''}`}
                  onClick={() => handleProjectClick(project)}
                >
                  <div className="project-info">
                    <div className="project-name">{project.name}</div>
                    <div className={`project-status ${project.isMissing ? 'project-status-missing' : ''}`}>
                      {getProjectStatus(project)}
                    </div>
                  </div>
                  <div className="project-actions">
                    {project.isMissing ? (
                      <button
                        className="project-action-btn remove"
                        onClick={(e) => {
                          e.stopPropagation();
                          removeLocalProject(project.id);
                        }}
                        title="Remove from local history"
                      >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M18 12H6M12 18l-6-6 6-6" />
                        </svg>
                      </button>
                    ) : (
                      <button
                        className="project-action-btn"
                        onClick={(e) => handleDeleteProject(e, project.id)}
                        title="Delete project"
                      >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                        </svg>
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="sidebar-footer">
          <button className="theme-toggle" onClick={toggleTheme}>
            {theme === 'dark' ? (
              <>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z" />
                </svg>
                Light Mode
              </>
            ) : (
              <>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" />
                </svg>
                Dark Mode
              </>
            )}
          </button>
        </div>
      </aside>

      {/* Mobile overlay */}
      <div
        className={`overlay ${sidebarOpen ? 'open' : ''}`}
        onClick={toggleSidebar}
      />

      {/* Main content */}
      <main className="main-content">
        <div className="mobile-header">
          <button className="menu-toggle" onClick={toggleSidebar}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M4 6h16M4 12h16M4 18h16" />
            </svg>
          </button>
          <h1 className="app-title">{import.meta.env.VITE_APP_NAME || 'AutoPresentation'}</h1>
        </div>
        {children}
      </main>
    </div>
  );
}
