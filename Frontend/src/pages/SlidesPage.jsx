import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import useProjectStore from '../store/projectStore';
import ErrorBanner from '../components/ErrorBanner';
import SlideVisualization from '../components/SlideVisualization';
import './SlidesPage.css';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api-hak-3.ruka.me';

export default function SlidesPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { slides, slidesComplete, slidesTotal, getSlides, selectVariant, error, clearError, loading } = useProjectStore();
  const [selectedVariants, setSelectedVariants] = useState({});
  const [pollStartTime, setPollStartTime] = useState(null);

  useEffect(() => {
    if (projectId) {
      // Initial load
      getSlides(projectId);
    }
  }, [projectId, getSlides]);

  // Separate effect for polling with timeout
  useEffect(() => {
    if (!projectId || slidesComplete) return;
    
    // Start polling timer on first run
    if (!pollStartTime) {
      setPollStartTime(Date.now());
    }
    
    // Stop polling after 10 minutes (600,000 ms) to prevent infinite polling
    const POLL_TIMEOUT = 10 * 60 * 1000; // 10 minutes
    if (pollStartTime && (Date.now() - pollStartTime) > POLL_TIMEOUT) {
      console.warn('Slide generation polling timed out after 10 minutes');
      return;
    }
    
    // Poll only if slides are not complete
    const pollInterval = setInterval(() => {
      // Double-check timeout inside interval
      if (pollStartTime && (Date.now() - pollStartTime) > POLL_TIMEOUT) {
        console.warn('Slide generation polling timed out');
        clearInterval(pollInterval);
        return;
      }
      
      getSlides(projectId);
    }, 7000); // Poll every 7 seconds
    
    return () => {
      clearInterval(pollInterval);
    };
  }, [projectId, slidesComplete, pollStartTime]); // Removed getSlides from dependencies

  const handleSelectVariant = async (slideId, variantId) => {
    setSelectedVariants((prev) => ({ ...prev, [slideId]: variantId }));
    try {
      await selectVariant(projectId, slideId, variantId);
    } catch (err) {
      console.error('Failed to select variant:', err);
    }
  };

  const handleContinue = () => {
    navigate(`/project/${projectId}/export`);
  };

  const handleBack = () => {
    navigate(`/project/${projectId}`);
  };

  if (loading && slides.length === 0) {
    return (
      <div className="slides-page">
        <div className="empty-state">
          <div className="spinner" style={{ width: '48px', height: '48px', margin: '0 auto var(--spacing-lg)' }} />
          <p>Loading slides...</p>
        </div>
      </div>
    );
  }

  // Ensure slides is always an array
  const slidesArray = Array.isArray(slides) ? slides : [];
  
  // Show generation progress if slides are not complete
  if (slidesArray.length === 0 || (!slidesComplete && slidesArray.length < (slidesTotal || 0))) {
    // Check if generation is in progress
    const isGenerating = !slidesComplete && (slidesTotal || 0) > 0;
    
    return (
      <div className="slides-page">
        <div className="empty-state">
          {isGenerating ? (
            <>
              <div className="spinner" style={{ width: '48px', height: '48px', margin: '0 auto var(--spacing-lg)' }} />
              <h2>Generating Slides...</h2>
              <p>Generated {slidesArray.length} of {slidesTotal} slides</p>
              <div style={{ width: '300px', margin: 'var(--spacing-lg) auto' }}>
                <div style={{ 
                  width: '100%', 
                  height: '8px', 
                  backgroundColor: '#e0e0e0', 
                  borderRadius: '4px',
                  overflow: 'hidden'
                }}>
                  <div style={{ 
                    width: `${slidesTotal > 0 ? (slidesArray.length / slidesTotal) * 100 : 0}%`, 
                    height: '100%', 
                    backgroundColor: '#4CAF50',
                    transition: 'width 0.3s ease'
                  }} />
                </div>
              </div>
              <button className="btn btn-outline" onClick={handleBack} style={{ marginTop: 'var(--spacing-lg)' }}>
                Go Back
              </button>
            </>
          ) : (
            <>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              <h2>No Slides Generated</h2>
              <p>Generate slides first to see them here</p>
              <button className="btn btn-primary" onClick={handleBack} style={{ marginTop: 'var(--spacing-lg)' }}>
                Go Back
              </button>
            </>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="slides-page">
      <div className="slides-header">
        <h1 className="slides-title">Select Slide Variants</h1>
        <p className="slides-description">
          Choose your preferred layout for each slide
        </p>
      </div>

      {error && <ErrorBanner error={error} onClose={clearError} />}

      <div className="slides-grid">
        {slidesArray.map((slide, index) => (
          <div key={slide.slide_id} className="slide-section">
            <div className="slide-section-header">
              <h3 className="slide-section-title">
                Slide {slide.order || index + 1}: {slide.title || 'Untitled'}
              </h3>
            </div>

            {/* New format: HTML slides */}
            {slide.html ? (
              <div className="slide-preview-container">
                <div
                  className="slide-html-preview"
                  dangerouslySetInnerHTML={{ __html: slide.html }}
                />
                <SlideVisualization visualization={slide.visualization} />
                <div className="slide-meta">
                  <span className="slide-status">{slide.status || 'generated'}</span>
                  {slide.attachment_type && slide.attachment_type !== 'none' && (
                    <span className="slide-attachment">{slide.attachment_type}</span>
                  )}
                </div>
              </div>
            ) : slide.variants && slide.variants.length > 0 ? (
              /* Old format: PNG variants */
              <div className="variants-grid">
                {slide.variants.map((variant) => (
                  <div
                    key={variant.id}
                    className={`variant-card ${
                      selectedVariants[slide.slide_id] === variant.id ? 'selected' : ''
                    }`}
                    onClick={() => handleSelectVariant(slide.slide_id, variant.id)}
                  >
                    <div className="variant-preview">
                      {variant.image ? (
                        <img
                          src={`${API_BASE_URL}${variant.image}`}
                          alt={`Variant ${variant.id}`}
                          onError={(e) => {
                            e.target.style.display = 'none';
                            e.target.parentElement.innerHTML = '<span>Preview unavailable</span>';
                          }}
                        />
                      ) : (
                        <span>No preview</span>
                      )}
                      {selectedVariants[slide.slide_id] === variant.id && (
                        <div className="variant-selected-badge">
                          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M5 13l4 4L19 7" />
                          </svg>
                          Selected
                        </div>
                      )}
                    </div>
                    <div className="variant-info">
                      <div className="variant-label">Variant {variant.id}</div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="empty-state">
                <p>No content available for this slide</p>
              </div>
            )}
          </div>
        ))}
      </div>

      <div className="slides-actions">
        <button
          className="btn btn-primary"
          onClick={handleContinue}
          disabled={loading}
        >
          Continue to Export
        </button>
        <button
          className="btn btn-outline"
          onClick={handleBack}
          disabled={loading}
        >
          Back
        </button>
      </div>
    </div>
  );
}
