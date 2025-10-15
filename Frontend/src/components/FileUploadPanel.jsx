import { useState, useRef } from 'react';
import './FileUploadPanel.css';

const FileUploadPanel = ({ onUploadAndStart, onOpenSettings, disabled, isUploading }) => {
  const [files, setFiles] = useState([]);
  const fileInputRef = useRef(null);

  const handleFileSelect = (e) => {
    const selectedFiles = Array.from(e.target.files);
    setFiles((prev) => [...prev, ...selectedFiles]);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    if (disabled) return;
    
    const droppedFiles = Array.from(e.dataTransfer.files);
    setFiles((prev) => [...prev, ...droppedFiles]);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
  };

  const removeFile = (index) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleStart = async () => {
    if (files.length === 0 || disabled || isUploading) return;
    
    try {
      await onUploadAndStart(files);
      setFiles([]); // Clear files after successful upload
    } catch (error) {
      console.error('Upload failed:', error);
      // Don't clear files on error so user can retry
    }
  };

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + ' ' + sizes[i];
  };

  return (
    <div className="file-upload-panel">
      <div 
        className={`file-drop-zone ${files.length > 0 ? 'has-files' : ''} ${disabled ? 'disabled' : ''}`}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onClick={() => !disabled && fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          onChange={handleFileSelect}
          style={{ display: 'none' }}
          disabled={disabled}
        />
        
        {files.length === 0 ? (
          <div className="drop-zone-placeholder">
            <div className="drop-zone-icon">📁</div>
            <div className="drop-zone-text">
              Перетащите файлы сюда или нажмите для выбора
            </div>
          </div>
        ) : (
          <div className="files-list">
            {files.map((file, index) => (
              <div key={index} className="file-item">
                <div className="file-icon">📄</div>
                <div className="file-info">
                  <div className="file-name">{file.name}</div>
                  <div className="file-size">{formatFileSize(file.size)}</div>
                </div>
                {!disabled && !isUploading && (
                  <button
                    className="file-remove"
                    onClick={(e) => {
                      e.stopPropagation();
                      removeFile(index);
                    }}
                  >
                    ×
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="panel-actions">
        <button
          className="btn-more"
          onClick={onOpenSettings}
          disabled={disabled}
        >
          ⚙️ Больше
        </button>
        
        <button
          className={`btn-start ${files.length === 0 || disabled || isUploading ? 'disabled' : ''}`}
          onClick={handleStart}
          disabled={files.length === 0 || disabled || isUploading}
        >
          {isUploading ? (
            <>
              <div className="btn-spinner"></div>
              Загрузка...
            </>
          ) : (
            'Начать'
          )}
        </button>
      </div>
    </div>
  );
};

export default FileUploadPanel;
