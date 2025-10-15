import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import useProjectStore from '../store/projectStore';
import ErrorBanner from '../components/ErrorBanner';
import './ExportPage.css';

export default function ExportPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const {
    exportPresentation,
    downloadPresentation,
    error,
    clearError,
    loading,
  } = useProjectStore();

  const [exportStatus, setExportStatus] = useState('idle'); // idle, exporting, ready, downloaded, error
  const [isExporting, setIsExporting] = useState(false);
  const [exportProgress, setExportProgress] = useState('Queuing export task...');

  const handleExport = async () => {
    setIsExporting(true);
    setExportStatus('exporting');
    setExportProgress('Starting export...');

    try {
      // Show progress updates
      const progressInterval = setInterval(() => {
        setExportProgress(prev => {
          if (prev === 'Starting export...') return 'Converting slides to PowerPoint...';
          if (prev === 'Converting slides to PowerPoint...') return 'Processing content...';
          if (prev === 'Processing content...') return 'Finalizing presentation...';
          return 'Almost done...';
        });
      }, 3000);

      await exportPresentation(projectId);
      
      clearInterval(progressInterval);
      setExportProgress('Export complete!');
      setExportStatus('ready');
    } catch (err) {
      console.error('Failed to export presentation:', err);
      setExportStatus('error');
      setExportProgress('Export failed');
    } finally {
      setIsExporting(false);
    }
  };

  const handleDownload = async () => {
    try {
      await downloadPresentation(projectId);
      setExportStatus('downloaded');
    } catch (err) {
      console.error('Failed to download presentation:', err);
      setExportStatus('error');
    }
  };

  const handleBack = () => {
    navigate(`/project/${projectId}`);
  };

  const getStatusIcon = () => {
    switch (exportStatus) {
      case 'exporting':
        return (
          <div className="spinner" style={{ width: '80px', height: '80px' }} />
        );
      case 'ready':
      case 'downloaded':
        return (
          <svg className="export-icon success-animation" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        );
      default:
        return (
          <svg className="export-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M9 19l3 3m0 0l3-3m-3 3V10" />
          </svg>
        );
    }
  };

  const getStatusTitle = () => {
    switch (exportStatus) {
      case 'exporting':
        return 'Generating Presentation...';
      case 'ready':
        return 'Presentation Ready!';
      case 'downloaded':
        return 'Downloaded Successfully!';
      default:
        return 'Export Presentation';
    }
  };

  const getStatusText = () => {
    switch (exportStatus) {
      case 'exporting':
        return exportProgress;
      case 'ready':
        return 'Your presentation is ready to download';
      case 'downloaded':
        return 'Your presentation has been downloaded';
      case 'error':
        return 'Export failed. Please try again or check the logs.';
      default:
        return 'Generate and download your final PowerPoint presentation';
    }
  };

  return (
    <div className="export-page">
      <div className="export-header">
        <h1 className="export-title">Export & Download</h1>
        <p className="export-description">
          Your presentation is ready to be exported
        </p>
      </div>

      {error && <ErrorBanner error={error} onClose={clearError} />}

      <div className="export-card">
        {getStatusIcon()}

        <div className="export-status">
          <h2 className="export-status-title">{getStatusTitle()}</h2>
          <p className="export-status-text">{getStatusText()}</p>
        </div>

        <div className="export-actions">
          {(exportStatus === 'idle' || exportStatus === 'error') && (
            <>
              <button
                className="btn btn-primary btn-lg"
                onClick={handleExport}
                disabled={isExporting}
              >
                {isExporting ? (
                  <>
                    <span className="spinner" />
                    Generating...
                  </>
                ) : (
                  <>
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                    </svg>
                    {exportStatus === 'error' ? 'Try Again' : 'Generate Presentation'}
                  </>
                )}
              </button>
              <button className="btn btn-outline" onClick={handleBack}>
                Back to Project
              </button>
            </>
          )}

          {exportStatus === 'ready' && (
            <>
              <button
                className="btn btn-primary btn-lg"
                onClick={handleDownload}
                disabled={loading}
              >
                {loading ? (
                  <>
                    <span className="spinner" />
                    Downloading...
                  </>
                ) : (
                  <>
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                    </svg>
                    Download PDF
                  </>
                )}
              </button>
              <button className="btn btn-outline" onClick={handleBack}>
                Back to Project
              </button>
            </>
          )}

          {exportStatus === 'downloaded' && (
            <>
              <button className="btn btn-primary btn-lg" onClick={handleDownload}>
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                </svg>
                Download Again
              </button>
              <button className="btn btn-outline" onClick={handleBack}>
                Back to Project
              </button>
            </>
          )}
        </div>

        <div className="export-info">
          <div className="export-info-title">What's included:</div>
          <ul className="export-info-list">
            <li className="export-info-item">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M5 13l4 4L19 7" />
              </svg>
              All slides with selected variants
            </li>
            <li className="export-info-item">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M5 13l4 4L19 7" />
              </svg>
              Custom theme and styling
            </li>
            <li className="export-info-item">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M5 13l4 4L19 7" />
              </svg>
              Charts and diagrams
            </li>
            <li className="export-info-item">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M5 13l4 4L19 7" />
              </svg>
              High-quality PDF format
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
}
