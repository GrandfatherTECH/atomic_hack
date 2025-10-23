import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import useProjectStore from '../store/projectStore';
import { filesApi } from '../api/apiClient';
import Sidebar from '../components/Sidebar';
import CreateProjectModal from '../components/CreateProjectModal';
import StatusBar from '../components/StatusBar';
import FileUpload from '../components/FileUpload';
import SettingsModal from '../components/SettingsModal';
import ErrorBanner from '../components/ErrorBanner';
import TaskStatus from '../components/TaskStatus';
import './MainPage.css';

export default function MainPage() {
  const navigate = useNavigate();
  const {
    currentProject,
    currentProjectId,
    createProject,
    switchProject,
    loadProject,
    uploadFiles,
    startIndexing,
    generateStructure,
    getStructure,
    structure,
    taskStatus,
    pollTaskStatus,
    error,
    clearError,
    updateSettings,
  } = useProjectStore();

  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isSettingsModalOpen, setIsSettingsModalOpen] = useState(false);
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [loadingFiles, setLoadingFiles] = useState(false);
  const [indexingTaskId, setIndexingTaskId] = useState(null);
  const [showIndexing, setShowIndexing] = useState(false);

  // Load project data when project changes
  useEffect(() => {
    if (currentProjectId) {
      loadProjectData();
    }
  }, [currentProjectId]);

  // Check if indexing is active
  useEffect(() => {
    if (currentProject?.status === 'indexing' && currentProject?.current_task_id) {
      setIndexingTaskId(currentProject.current_task_id);
      setShowIndexing(true);
    }
  }, [currentProject]);

  const loadProjectData = async () => {
    if (!currentProjectId) return;
    
    // Load files
    setLoadingFiles(true);
    try {
      const result = await filesApi.list(currentProjectId);
      setUploadedFiles(result.successful_files || []);
    } catch (err) {
      console.error('Failed to load files:', err);
    } finally {
      setLoadingFiles(false);
    }

    // Load structure
    try {
      await getStructure(currentProjectId);
    } catch (err) {
      // Ignore error if structure doesn't exist yet
    }
  };

  const handleCreateProject = async (projectData) => {
    try {
      const project = await createProject(projectData);
      switchProject(project.id);
    } catch (err) {
      console.error('Failed to create project:', err);
    }
  };

  const handleSelectProject = async (projectId) => {
    try {
      await loadProject(projectId);
      switchProject(projectId);
    } catch (err) {
      console.error('Failed to load project:', err);
    }
  };

  const handleFilesSelected = (files) => {
    setSelectedFiles(files);
  };

  const handleUploadAndStart = async () => {
    if (!currentProjectId || selectedFiles.length === 0) return;

    try {
      // Upload files
      const result = await uploadFiles(currentProjectId, selectedFiles);
      console.log('Upload result:', result);
      
      // Clear selected files
      setSelectedFiles([]);
      
      // Reload uploaded files list
      await loadProjectData();
      
      // Start polling for task_id
      if (result.uploaded_files?.some(f => f.status === 'success')) {
        setShowIndexing(true);
        
        // Poll for task_id
        const pollProject = async () => {
          for (let i = 0; i < 10; i++) {
            await new Promise(resolve => setTimeout(resolve, 1000));
            
            try {
              const updatedProject = await loadProject(currentProjectId);
              
              if (updatedProject?.status === 'completed') {
                setShowIndexing(false);
                break;
              }
              
              if (updatedProject?.current_task_id) {
                setIndexingTaskId(updatedProject.current_task_id);
                break;
              }
            } catch (err) {
              console.error('Error polling project:', err);
              break;
            }
          }
        };
        
        pollProject();
      }
    } catch (err) {
      console.error('Failed to upload and start:', err);
    }
  };

  const handleIndexingComplete = async () => {
    console.log('Indexing completed!');
    setShowIndexing(false);
    await loadProject(currentProjectId);
    
    // Auto-generate structure
    try {
      await generateStructure(currentProjectId);
    } catch (err) {
      console.error('Failed to generate structure:', err);
    }
  };

  const handleIndexingError = (err) => {
    console.error('Indexing failed:', err);
    setShowIndexing(false);
  };

  const handleSaveSettings = async (settings) => {
    if (!currentProjectId) return;

    try {
      await updateSettings(currentProjectId, settings);
      setIsSettingsModalOpen(false);
    } catch (err) {
      console.error('Failed to save settings:', err);
    }
  };

  const handleEditStructure = () => {
    if (currentProjectId && structure) {
      navigate(`/project/${currentProjectId}/structure`);
    }
  };

  const renderWorkspace = () => {
    if (!currentProject) {
      return (
        <div className="empty-workspace">
          <div className="empty-icon">💡</div>
          <h2>Сгенерируем презентацию, которая будет продавать, а не показывать?</h2>
        </div>
      );
    }

    if (structure && structure.slides && structure.slides.length > 0) {
      return (
        <div className="structure-view">
          <div className="structure-header">
            <h2>Структура презентации</h2>
            <button className="btn-edit" onClick={handleEditStructure}>
              ✏️ Редактировать
            </button>
          </div>
          <div className="slides-preview">
            {structure.slides.map((slide, index) => (
              <div key={slide.id || index} className="slide-preview-card">
                <div className="slide-preview-content">
                  <h3>{slide.title}</h3>
                  {slide.section && (
                    <p className="slide-preview-section">{slide.section}</p>
                  )}
                  {slide.content && Array.isArray(slide.content) && (
                    <ul>
                      {slide.content.slice(0, 3).map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                      {slide.content.length > 3 && (
                        <li className="more-items">
                          +{slide.content.length - 3} еще...
                        </li>
                      )}
                    </ul>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      );
    }

    return null;
  };

  return (
    <div className="main-page">
      <Sidebar
        onCreateProject={() => setIsCreateModalOpen(true)}
        onSelectProject={handleSelectProject}
        selectedProjectId={currentProjectId}
      />

      <div className="main-content">
        {error && <ErrorBanner error={error} onClose={clearError} />}

        <div className="workspace">
          {currentProject && showIndexing && indexingTaskId && (
            <div className="indexing-status">
              <TaskStatus
                taskId={indexingTaskId}
                onComplete={handleIndexingComplete}
                onError={handleIndexingError}
              />
            </div>
          )}
          
          {renderWorkspace()}
        </div>

        {currentProject && (
          <div className="upload-section">
            {uploadedFiles.length > 0 && (
              <div className="uploaded-files-compact">
                <div className="files-count">
                  📁 {uploadedFiles.length} файл{uploadedFiles.length > 1 ? 'ов' : ''} загружено
                </div>
              </div>
            )}
            
            <FileUpload 
              onFilesSelected={handleFilesSelected}
              accept=".pdf,.docx,.xlsx,.pptx,.txt,.csv"
            />
            
            <div className="upload-actions">
              <button
                className="btn-settings"
                onClick={() => setIsSettingsModalOpen(true)}
                disabled={showIndexing}
              >
                ⚙️ Настройки
              </button>
              
              <button
                className="btn-start"
                onClick={handleUploadAndStart}
                disabled={selectedFiles.length === 0 || showIndexing}
              >
                {showIndexing ? (
                  <>
                    <div className="btn-spinner"></div>
                    Обработка...
                  </>
                ) : (
                  'Начать генерацию'
                )}
              </button>
            </div>
          </div>
        )}
      </div>

      <CreateProjectModal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        onCreate={handleCreateProject}
      />

      <SettingsModal
        isOpen={isSettingsModalOpen}
        onClose={() => setIsSettingsModalOpen(false)}
        currentSettings={currentProject?.settings}
        onSave={handleSaveSettings}
      />
    </div>
  );
}
