import { useEffect, useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import PropTypes from 'prop-types';
import useProjectStore from '../store/projectStore';
import { statusApi } from '../api/apiClient';
import ProgressBar from './ProgressBar';
import './SlideGenerationProgress.css';

/**
 * Component for displaying slide generation progress with real-time updates
 * Polls both task status and slides endpoint to show generated slides as they appear
 */
export default function SlideGenerationProgress({ projectId, taskId, onComplete }) {
  const navigate = useNavigate();
  const { 
    getSlides, 
    pollTaskStatus, 
    slides,
    slidesComplete,
    slidesTotal,
    slidesGenerated 
  } = useProjectStore();
  
  const [taskStatus, setTaskStatus] = useState(null);
  const [generatedSlides, setGeneratedSlides] = useState([]);
  const [isPolling, setIsPolling] = useState(true);
  const pollingIntervalRef = useRef(null);
  const slidesPollingIntervalRef = useRef(null);

  // Poll task status
  useEffect(() => {
    if (!taskId || !isPolling) return;

    const pollStatus = async () => {
      try {
        const status = await statusApi.getTask(taskId);
        setTaskStatus(status);

        // Stop polling if task is complete or failed
        if (['completed', 'finished', 'failed', 'error'].includes(status.status)) {
          setIsPolling(false);
          if (onComplete) {
            onComplete(status);
          }
        }
      } catch (error) {
        console.error('Error polling task status:', error);
      }
    };

    // Initial poll
    pollStatus();

    // Poll every 2 seconds
    pollingIntervalRef.current = setInterval(pollStatus, 2000);

    return () => {
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
      }
    };
  }, [taskId, isPolling, onComplete]);

  // Poll slides endpoint to get generated slides in real-time
  useEffect(() => {
    if (!projectId) return;

    const pollSlides = async () => {
      try {
        const slidesData = await getSlides(projectId);
        
        if (slidesData.slides) {
          setGeneratedSlides(slidesData.slides);
        }

        // Stop polling if all slides are generated
        if (slidesData.complete) {
          if (slidesPollingIntervalRef.current) {
            clearInterval(slidesPollingIntervalRef.current);
          }
        }
      } catch (error) {
        console.error('Error polling slides:', error);
      }
    };

    // Initial poll
    pollSlides();

    // Poll every 7 seconds
    slidesPollingIntervalRef.current = setInterval(pollSlides, 7000);

    return () => {
      if (slidesPollingIntervalRef.current) {
        clearInterval(slidesPollingIntervalRef.current);
      }
    };
  }, [projectId, getSlides]);

  const handleViewSlides = () => {
    navigate(`/project/${projectId}/slides`);
  };

  const progress = taskStatus?.progress || 0;
  const message = taskStatus?.message || 'Initializing generation...';
  const status = taskStatus?.status || 'queued';

  const isComplete = slidesComplete || status === 'completed' || status === 'finished';
  const isFailed = status === 'failed' || status === 'error';

  return (
    <div className="slide-generation-progress">
      {/* Task Status Card */}
      <div className="generation-status-card">
        <div className="status-header">
          {isFailed ? (
            <svg className="status-icon error" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          ) : isComplete ? (
            <svg className="status-icon success" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          ) : (
            <div className="spinner status-icon" />
          )}
          <div className="status-text">
            <h3 className="status-title">
              {isFailed 
                ? 'Generation Failed' 
                : isComplete 
                ? 'Generation Complete!' 
                : 'Generating Presentation...'}
            </h3>
            <p className="status-message">{message}</p>
          </div>
        </div>

        {!isFailed && !isComplete && (
          <div className="status-progress">
            <ProgressBar progress={progress * 100} />
            <div className="progress-stats">
              <span>{slidesGenerated} / {slidesTotal} slides generated</span>
              <span>{Math.round(progress * 100)}%</span>
            </div>
          </div>
        )}

        {isComplete && (
          <div className="completion-actions">
            <button className="btn btn-primary" onClick={handleViewSlides}>
              View Generated Slides
            </button>
          </div>
        )}
      </div>

      {/* Generated Slides Preview */}
      {generatedSlides.length > 0 && (
        <div className="generated-slides-preview">
          <h3 className="preview-title">
            Generated Slides ({generatedSlides.length})
          </h3>
          <div className="slides-grid">
            {generatedSlides.map((slide) => (
              <div
                key={slide.slide_id || `${slide.title}-${slide.order}`}
                className="slide-preview-card"
              >
                <div className="slide-preview-content">
                  {slide.html ? (
                    <div
                      className="slide-html-preview"
                      dangerouslySetInnerHTML={{ __html: slide.html }}
                    />
                  ) : (
                    <div className="slide-placeholder">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                      </svg>
                    </div>
                  )}
                </div>
                <div className="slide-info">
                  <h4 className="slide-title">{slide.title}</h4>
                  <span className="slide-layout">{slide.layout}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Empty state while waiting for first slide */}
      {generatedSlides.length === 0 && !isFailed && (
        <div className="waiting-state">
          <div className="spinner" style={{ width: '48px', height: '48px' }} />
          <p>Waiting for slides to generate...</p>
          <p className="text-muted">This may take a few moments</p>
        </div>
      )}
    </div>
  );
}

SlideGenerationProgress.propTypes = {
  projectId: PropTypes.string.isRequired,
  taskId: PropTypes.string.isRequired,
  onComplete: PropTypes.func,
};
