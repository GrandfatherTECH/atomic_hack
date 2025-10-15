import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import useProjectStore from '../store/projectStore';
import { filesApi } from '../api/apiClient';
import ErrorBanner from '../components/ErrorBanner';
import FileUpload from '../components/FileUpload';
import TaskStatus from '../components/TaskStatus';
import ProgressBar from '../components/ProgressBar';
import SlideGenerationProgress from '../components/SlideGenerationProgress';
import './ProjectPage.css';

export default function ProjectPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const {
    currentProject,
    loadProject,
    uploadFiles,
    startIndexing,
    generateStructure,
    queuePresentationGeneration,
    error,
    clearError,
    loading,
    taskStatus,
    removeLocalProject,
    structure,
    getStructure,
    getSlides,
    slides,
    slidesComplete,
  } = useProjectStore();

  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [loadingFiles, setLoadingFiles] = useState(false);
  const [currentStep, setCurrentStep] = useState(1);
  const [indexingTaskId, setIndexingTaskId] = useState(null);
  const [structureGenerated, setStructureGenerated] = useState(false);
  const [slidesGenerated, setSlidesGenerated] = useState(false);
  const [generationTaskId, setGenerationTaskId] = useState(null);
  const [autoIndexingStarted, setAutoIndexingStarted] = useState(false);

  useEffect(() => {
    if (projectId) {
      loadProject(projectId);
      loadUploadedFiles();
      checkExistingStructure();
    }
  }, [projectId, loadProject]);

  // Check existing slides after project is loaded
  useEffect(() => {
    if (projectId && currentProject) {
      checkExistingSlides();
    }
  }, [projectId, currentProject]);

  const checkExistingStructure = async () => {
    if (!projectId) return;
    
    try {
      await getStructure(projectId);
      // If structure exists, it will be set in the store
      setStructureGenerated(true);
      setCurrentStep((prev) => Math.max(prev, 4));
    } catch (err) {
      // Structure doesn't exist yet, that's expected for new projects
      console.log('No existing structure found - this is normal for new projects');
      // Clear any error that might have been set
      clearError();
    }
  };

  const checkExistingSlides = async () => {
    if (!projectId) return;
    
    try {
      const slidesData = await getSlides(projectId);
      if (slidesData && slidesData.slides && slidesData.slides.length > 0) {
        console.log('Found existing slides:', slidesData.slides.length);
        
        // If slides exist, set appropriate state
        if (slidesData.complete) {
          setSlidesGenerated(true);
          setCurrentStep((prev) => Math.max(prev, 6));
        } else {
          // Slides are being generated, check if there's an active task
          if (currentProject?.current_task_id && currentProject?.status === 'generating_slides') {
            setGenerationTaskId(currentProject.current_task_id);
            setCurrentStep((prev) => Math.max(prev, 5));
          } else {
            // Partial slides but no active task - move to step 5 anyway to show progress
            setCurrentStep((prev) => Math.max(prev, 5));
          }
        }
      }
    } catch (err) {
      console.log('No existing slides found - this is normal for new projects');
      clearError();
    }
  };

  // Watch for structure changes from the store
  useEffect(() => {
    if (structure && structure.slides && structure.slides.length > 0) {
      setStructureGenerated(true);
      setCurrentStep((prev) => Math.max(prev, 4));
    }
  }, [structure]);

  const loadUploadedFiles = async () => {
    if (!projectId) return;
    
    setLoadingFiles(true);
    try {
      const result = await filesApi.list(projectId);
      const files = result.successful_files || [];
      setUploadedFiles(files);
      console.log('Loaded files:', result);
      
      // If files exist and project is completed, move to structure step
      if (files.length > 0 && currentProject?.status === 'completed') {
        setCurrentStep((prev) => Math.max(prev, 3));
      } else if (files.length > 0) {
        setCurrentStep((prev) => Math.max(prev, 2));
      }
    } catch (err) {
      console.error('Failed to load files:', err);
    } finally {
      setLoadingFiles(false);
    }
  };

  useEffect(() => {
    if (!currentProject) {
      setIndexingTaskId(null);
      setCurrentStep(1);
      return;
    }

    if (!currentProject.current_task_id) {
      setIndexingTaskId(null);
    }

    if (currentProject.status === 'indexing' && currentProject.current_task_id) {
      setIndexingTaskId(currentProject.current_task_id);
      setCurrentStep((prev) => (prev < 2 ? 2 : prev));
      return;
    }

    if (
      (taskStatus && ['completed', 'finished'].includes(taskStatus.status)) ||
      currentProject.status === 'completed'
    ) {
      setCurrentStep((prev) => Math.max(prev, 3));
    } else if (
      taskStatus && ['failed', 'error', 'not_found'].includes(taskStatus.status)
    ) {
        setCurrentStep(2);
    }
  }, [currentProject, taskStatus]);

  // This effect is no longer needed - we handle indexing start in handleFileUpload
  // Removed auto-indexing effect to prevent unnecessary polling

  const handleFileUpload = async () => {
    if (selectedFiles.length === 0) {
      console.warn('No files selected');
      return;
    }

    console.log('Uploading files:', selectedFiles.length, 'files');
    console.log('Files:', selectedFiles.map(f => ({ name: f.name, size: f.size, type: f.type })));

    try {
      const result = await uploadFiles(projectId, selectedFiles);
      console.log('Upload result:', result);
      setSelectedFiles([]);
      
      // Reload the files list
      await loadUploadedFiles();
      
      // Move to step 2 immediately
      if (result.uploaded_files?.some(f => f.status === 'success')) {
        setCurrentStep(2);
        
        // Start polling for project updates to catch the task_id
        // But stop if status is already 'completed' 
        const pollProject = async () => {
          for (let i = 0; i < 10; i++) {
            await new Promise(resolve => setTimeout(resolve, 1000)); // Wait 1s between polls
            
            try {
              const updatedProject = await loadProject(projectId);
              
              // If indexing completed before we could catch the task_id, stop polling
              if (updatedProject?.status === 'completed') {
                setAutoIndexingStarted(true);
                break;
              }
              
              if (updatedProject?.current_task_id) {
                setIndexingTaskId(updatedProject.current_task_id);
                setAutoIndexingStarted(true);
                break;
              }
            } catch (err) {
              console.error('Error polling project:', err);
              break; // Stop polling on error
            }
          }
        };
        
        pollProject();
      }
    } catch (err) {
      console.error('Failed to upload files:', err);
      // Error will be shown in ErrorBanner through store
    }
  };

  const handleDeleteFile = async (fileId) => {
    try {
      await filesApi.delete(projectId, fileId);
      await loadUploadedFiles();
    } catch (err) {
      console.error('Failed to delete file:', err);
    }
  };

  const handleStartIndexing = async () => {
    try {
      const result = await startIndexing(projectId);
      setIndexingTaskId(result.task_id);
      setCurrentStep(3);
    } catch (err) {
      console.error('Failed to start indexing:', err);
    }
  };

  const handleIndexingComplete = async () => {
    try {
      await loadProject(projectId);
    } catch (err) {
      console.error('Failed to refresh project after indexing:', err);
    } finally {
      setCurrentStep(3);
    }
  };

  const handleIndexingError = async (err) => {
    console.error('Indexing failed:', err);
    try {
      await loadProject(projectId);
    } catch (refreshError) {
      console.error('Failed to refresh project after indexing error:', refreshError);
    }
    setCurrentStep(2);
  };

  const handleGenerateStructure = async () => {
    try {
      await generateStructure(projectId);
      setStructureGenerated(true);
      setCurrentStep(4);
    } catch (err) {
      console.error('Failed to generate structure:', err);
    }
  };

  const handleEditStructure = () => {
    navigate(`/project/${projectId}/structure`);
  };

  const handleQueuePresentationGeneration = async () => {
    try {
      const result = await queuePresentationGeneration(projectId);
      setGenerationTaskId(result.task_id);
      setCurrentStep(5); // Move to generation progress step
    } catch (err) {
      console.error('Failed to queue presentation generation:', err);
    }
  };

  const handleGenerationComplete = (status) => {
    console.log('Generation completed:', status);
    setSlidesGenerated(true);
    setCurrentStep(6); // Move to final step
  };

  const handleViewSlides = () => {
    navigate(`/project/${projectId}/slides`);
  };

  const handleExport = () => {
    navigate(`/project/${projectId}/export`);
  };

  const activeTaskStatus = (() => {
    if (!indexingTaskId) {
      return null;
    }

    if (taskStatus && taskStatus.task_id === indexingTaskId) {
      return taskStatus;
    }

    if (
      currentProject &&
      currentProject.current_task_status &&
      currentProject.current_task_status.task_id === indexingTaskId
    ) {
      return currentProject.current_task_status;
    }

    return null;
  })();

  if (loading && !currentProject) {
    return (
      <div className="project-page">
        <div className="loading-state">
          <div className="spinner" />
          <p>Loading project...</p>
        </div>
      </div>
    );
  }

  if (!currentProject) {
    return (
      <div className="project-page">
        <div className="card">
          <h2>Project not found</h2>
          <p>The project you're looking for doesn't exist or has been deleted.</p>
          <div className="missing-actions">
            <button
              className="btn btn-outline"
              onClick={() => removeLocalProject(projectId)}
            >
              Remove from local history
            </button>
          </div>
          <button className="btn btn-primary" onClick={() => navigate('/')}>
            Go Home
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="project-page">
      <div className="project-header">
        <div className="project-breadcrumb">
          <span>Projects</span>
          <span>/</span>
          <span>{currentProject.name}</span>
        </div>
        <div className="project-title-row">
          <div>
            <h1 className="project-title">{currentProject.name}</h1>
            <p className="project-meta">
              Status: {currentProject.status} • Created: {new Date(currentProject.created_at).toLocaleDateString()}
            </p>
          </div>
          <div className="project-actions">
            <button
              className="btn btn-outline"
              onClick={() => navigate(`/project/${projectId}/settings`)}
            >
              Settings
            </button>
          </div>
        </div>
      </div>

      {error && <ErrorBanner error={error} onClose={clearError} />}

      {/* Overall Status Bar */}
      {(currentProject?.status === 'indexing' || (indexingTaskId && activeTaskStatus)) && (
        <div className="project-status-bar">
          <div className="status-bar-content">
            <div className="status-bar-info">
              {activeTaskStatus?.status === 'completed' ? (
                <svg className="status-bar-icon success" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              ) : activeTaskStatus?.status === 'failed' ? (
                <svg className="status-bar-icon error" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              ) : (
                <svg className="status-bar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
              )}
              <div className="status-bar-text">
                <h3 className="status-bar-title">
                  {activeTaskStatus?.status === 'completed' 
                    ? '✓ Processing Complete' 
                    : activeTaskStatus?.status === 'failed'
                    ? '✗ Processing Failed'
                    : 'Processing Documents...'}
                </h3>
                <p className="status-bar-message">
                  {activeTaskStatus?.message || 'Indexing your documents for AI analysis'}
                </p>
              </div>
            </div>
            {activeTaskStatus && activeTaskStatus.status === 'running' && (
              <div className="status-bar-progress">
                <ProgressBar progress={activeTaskStatus.progress * 100} />
              </div>
            )}
          </div>
        </div>
      )}

      <div className="workflow-steps">
        {/* Step 1: Upload Files */}
        <div className={`workflow-step ${currentStep === 1 ? 'active' : ''} ${currentStep > 1 ? 'completed' : ''}`}>
          <div className="step-header">
            <div className="step-number">1</div>
            <div className="step-info">
              <h2 className="step-title">Upload Documents</h2>
              <p className="step-description">
                Upload your source documents (PDF, DOCX, XLSX, PPTX)
              </p>
            </div>
          </div>
          <div className="step-content">
            {/* Show uploaded files */}
            {loadingFiles ? (
              <div className="files-loading">
                <span className="spinner" />
                <span>Loading files...</span>
              </div>
            ) : uploadedFiles.length > 0 ? (
              <div className="uploaded-files-list">
                <h4 className="files-list-title">Uploaded Files ({uploadedFiles.length}):</h4>
                <ul className="files-list">
                  {uploadedFiles.map((file) => (
                    <li key={file.id} className="file-item">
                      <div className="file-info">
                        <svg className="file-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                        </svg>
                        <div className="file-details">
                          <span className="file-name">{file.filename}</span>
                          <span className="file-size">{(file.size / 1024).toFixed(2)} KB</span>
                        </div>
                      </div>
                      <button
                        className="file-delete-btn"
                        onClick={() => handleDeleteFile(file.id)}
                        title="Delete file"
                      >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M6 18L18 6M6 6l12 12" />
                        </svg>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="no-files-message">No files uploaded yet</p>
            )}
            
            {/* File upload form */}
            {currentStep === 1 && (
              <>
                <FileUpload onFilesSelected={setSelectedFiles} />
                <div className="step-actions">
                  <button
                    className="btn btn-primary"
                    onClick={handleFileUpload}
                    disabled={selectedFiles.length === 0 || loading}
                  >
                    {loading ? <span className="spinner" /> : null}
                    Upload Files
                  </button>
                  {uploadedFiles.length > 0 && (
                    <button
                      className="btn btn-outline"
                      onClick={() => setCurrentStep(2)}
                    >
                      Continue with {uploadedFiles.length} file{uploadedFiles.length !== 1 ? 's' : ''}
                    </button>
                  )}
                </div>
              </>
            )}
          </div>
        </div>

        {/* Step 2: Indexing Progress */}
        {currentStep >= 2 && (
          <div className={`workflow-step ${currentStep === 2 ? 'active' : ''} ${currentStep > 2 ? 'completed' : ''}`}>
            <div className="step-header">
              <div className="step-number">2</div>
              <div className="step-info">
                <h2 className="step-title">Processing Documents</h2>
                <p className="step-description">
                  Analyzing and indexing {uploadedFiles.length} document{uploadedFiles.length !== 1 ? 's' : ''} for AI analysis
                </p>
              </div>
            </div>
            {currentStep === 2 && (
              <div className="step-content">
                {indexingTaskId || currentProject?.current_task_id ? (
                  <TaskStatus
                    taskId={indexingTaskId || currentProject?.current_task_id}
                    initialStatus={activeTaskStatus}
                    onComplete={handleIndexingComplete}
                    onError={handleIndexingError}
                  />
                ) : (
                  <div className="step-info-box">
                    <div className="spinner" />
                    <p>Starting indexing process...</p>
                    <p className="text-muted">This may take a few moments</p>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* Step 3: Generate Structure */}
        {currentStep >= 3 && (
          <div className={`workflow-step ${currentStep === 3 ? 'active' : ''} ${currentStep > 3 ? 'completed' : ''}`}>
            <div className="step-header">
              <div className="step-number">3</div>
              <div className="step-info">
                <h2 className="step-title">Generate Structure</h2>
                <p className="step-description">
                  {structureGenerated 
                    ? 'Structure is ready - review or regenerate' 
                    : 'AI will create a logical presentation structure'}
                </p>
              </div>
            </div>
            {currentStep === 3 && (
              <div className="step-content">
                {structureGenerated && structure ? (
                  <div className="structure-preview">
                    <div className="structure-info">
                      <svg className="success-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                      </svg>
                      <div>
                        <h4>Structure Generated</h4>
                        <p>{structure.slides?.length || 0} slides ready</p>
                      </div>
                    </div>
                    <div className="step-actions">
                      <button className="btn btn-primary" onClick={handleEditStructure}>
                        Review Structure
                      </button>
                      <button
                        className="btn btn-outline"
                        onClick={handleGenerateStructure}
                        disabled={loading}
                      >
                        {loading ? <span className="spinner" /> : null}
                        Regenerate
                      </button>
                      <button 
                        className="btn btn-outline" 
                        onClick={() => setCurrentStep(4)}
                      >
                        Continue →
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="step-actions">
                    <button
                      className="btn btn-primary"
                      onClick={handleGenerateStructure}
                      disabled={loading}
                    >
                      {loading ? <span className="spinner" /> : null}
                      Generate Structure
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* Step 4: Edit Structure */}
        {currentStep >= 4 && structureGenerated && (
          <div className={`workflow-step ${currentStep === 4 ? 'active' : ''} ${currentStep > 4 ? 'completed' : ''}`}>
            <div className="step-header">
              <div className="step-number">4</div>
              <div className="step-info">
                <h2 className="step-title">Review & Edit Structure</h2>
                <p className="step-description">
                  Review and customize your presentation structure
                </p>
              </div>
            </div>
            {currentStep === 4 && (
              <div className="step-content">
                <div className="step-actions">
                  <button className="btn btn-primary" onClick={handleEditStructure}>
                    Edit Structure
                  </button>
                  {slidesGenerated || (slides && slides.length > 0) ? (
                    <button 
                      className="btn btn-primary" 
                      onClick={handleViewSlides}
                    >
                      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <path d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                        <path d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                      </svg>
                      View Generated Slides
                    </button>
                  ) : (
                    <button 
                      className="btn btn-primary" 
                      onClick={handleQueuePresentationGeneration}
                      disabled={loading}
                    >
                      {loading && <span className="spinner" />}
                      Generate Presentation
                    </button>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Step 5: Generate Slides */}
        {currentStep >= 5 && generationTaskId && (
          <div className={`workflow-step ${currentStep === 5 ? 'active' : ''} ${currentStep > 5 ? 'completed' : ''}`}>
            <div className="step-header">
              <div className="step-number">5</div>
              <div className="step-info">
                <h2 className="step-title">Generating Slides</h2>
                <p className="step-description">
                  AI is creating your presentation slides
                </p>
              </div>
            </div>
            {currentStep === 5 && (
              <div className="step-content">
                <SlideGenerationProgress
                  projectId={projectId}
                  taskId={generationTaskId}
                  onComplete={handleGenerationComplete}
                />
              </div>
            )}
          </div>
        )}

        {/* Step 6: View & Export */}
        {currentStep >= 6 && slidesGenerated && (
          <div className={`workflow-step ${currentStep === 6 ? 'active' : ''}`}>
            <div className="step-header">
              <div className="step-number">6</div>
              <div className="step-info">
                <h2 className="step-title">View & Export</h2>
                <p className="step-description">
                  Review your presentation and export to PowerPoint
                </p>
              </div>
            </div>
            <div className="step-content">
              <div className="step-actions">
                <button className="btn btn-primary" onClick={handleViewSlides}>
                  View Slides
                </button>
                <button className="btn btn-primary" onClick={handleExport}>
                  Export Presentation
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
