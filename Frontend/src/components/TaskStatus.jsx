import { useEffect, useRef, useState } from 'react';
import { statusApi } from '../api/apiClient';
import ProgressBar from './ProgressBar';
import './TaskStatus.css';

export default function TaskStatus({ taskId, initialStatus = null, onComplete, onError }) {
  const [status, setStatus] = useState(initialStatus);
  const [polling, setPolling] = useState(true);
  const notifiedRef = useRef(false);

  useEffect(() => {
    notifiedRef.current = false;
  }, [taskId]);

  useEffect(() => {
    if (!initialStatus) {
      return;
    }

    if (initialStatus.task_id && taskId && initialStatus.task_id !== taskId) {
      return;
    }

    setStatus(initialStatus);

    if (['completed', 'finished', 'failed', 'error'].includes(initialStatus.status)) {
      setPolling(false);
    } else {
      setPolling(true);
    }
  }, [initialStatus, taskId]);

  useEffect(() => {
    if (!taskId || !polling) return;

    const pollStatus = async () => {
      try {
        const result = await statusApi.getTask(taskId);
        setStatus(result);

        if (
          result.status === 'completed' ||
          result.status === 'finished' ||
          result.status === 'failed' ||
          result.status === 'error' ||
          result.status === 'not_found'
        ) {
          setPolling(false);
        }
      } catch (error) {
        console.error('Error polling task status:', error);
        if (onError) onError(error);
        setPolling(false);
      }
    };

    pollStatus();
    const interval = setInterval(pollStatus, 2000); // Poll every 2 seconds

    return () => clearInterval(interval);
  }, [taskId, polling, onComplete, onError]);

  useEffect(() => {
    if (!status || notifiedRef.current) {
      return;
    }

    if (status.status === 'completed' || status.status === 'finished') {
      notifiedRef.current = true;
      if (onComplete) onComplete(status);
    } else if (
      status.status === 'failed' ||
      status.status === 'error' ||
      status.status === 'not_found'
    ) {
      notifiedRef.current = true;
      if (onError) onError(status);
    }
  }, [status, onComplete, onError]);

  if (!status) {
    return (
      <div className="task-status">
        <div className="status-header">
          <div className="spinner" style={{ width: '32px', height: '32px' }} />
          <div className="status-info">
            <h3>Loading task status...</h3>
          </div>
        </div>
      </div>
    );
  }

  const getStatusIcon = () => {
    switch (status.status) {
      case 'completed':
      case 'finished':
        return (
          <svg className="status-icon success" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        );
      case 'failed':
      case 'error':
        return (
          <svg className="status-icon error" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        );
      case 'queued':
      case 'started':
        return (
          <svg className="status-icon loading" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
        );
      default:
        return (
          <svg className="status-icon pending" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        );
    }
  };

  const getStatusTitle = () => {
    switch (status.status) {
      case 'completed':
      case 'finished':
        return 'Task Completed';
      case 'failed':
      case 'error':
        return 'Task Failed';
      case 'queued':
        return 'Task Queued';
      case 'started':
        return 'Task In Progress';
      default:
        return 'Task Status';
    }
  };

  return (
    <div className="task-status">
      <div className="status-header">
        {getStatusIcon()}
        <div className="status-info">
          <h3>{getStatusTitle()}</h3>
          <p className="status-text">{status.message || status.status}</p>
        </div>
      </div>

      {status.progress !== undefined && status.progress !== null && (
        <ProgressBar progress={status.progress * 100} />
      )}

      {status.status_details && (
        <div className="status-details">
          {Object.entries(status.status_details).map(([key, value]) => (
            <div key={key} className="status-detail-item">
              <span className="status-detail-label">{key}</span>
              <span className="status-detail-value">{String(value)}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
