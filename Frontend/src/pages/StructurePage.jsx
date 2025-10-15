import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  DndContext,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
} from '@dnd-kit/core';
import {
  arrayMove,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import useProjectStore from '../store/projectStore';
import ErrorBanner from '../components/ErrorBanner';
import './StructurePage.css';

function SortableSlide({ slide, onUpdate, onDelete }) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: slide.id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };

  const handleTitleChange = (e) => {
    onUpdate(slide.id, { ...slide, title: e.target.value });
  };

  const handleTemplateChange = (e) => {
    onUpdate(slide.id, { ...slide, template: parseInt(e.target.value) });
  };

  const handleAttachmentTypeChange = (e) => {
    onUpdate(slide.id, { ...slide, attachment_type: e.target.value });
  };

  const handleBulletChange = (index, value) => {
    const newBullets = [...(slide.content || [])];
    newBullets[index] = value;
    onUpdate(slide.id, { ...slide, content: newBullets });
  };

  const handleAddBullet = () => {
    const newBullets = [...(slide.content || []), ''];
    onUpdate(slide.id, { ...slide, content: newBullets });
  };

  const handleRemoveBullet = (index) => {
    const newBullets = (slide.content || []).filter((_, i) => i !== index);
    onUpdate(slide.id, { ...slide, content: newBullets });
  };

  return (
    <li
      ref={setNodeRef}
      style={style}
      className={`slide-item ${isDragging ? 'dragging' : ''}`}
    >
      <div className="slide-header">
        <div className="slide-drag-handle" {...attributes} {...listeners}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M4 8h16M4 16h16" />
          </svg>
        </div>
        <div className="slide-content">
          <input
            type="text"
            className="slide-title-input"
            value={slide.title || ''}
            onChange={handleTitleChange}
            placeholder="Slide title"
          />
          <div className="slide-meta">
            <div className="slide-layout">Layout: {slide.layout || 'default'}</div>
            <div className="slide-selectors">
              <div className="slide-selector-group">
                <label htmlFor={`template-${slide.id}`}>Шаблон:</label>
                <select
                  id={`template-${slide.id}`}
                  className="slide-select"
                  value={slide.template || 3}
                  onChange={handleTemplateChange}
                >
                  <option value={1}>Шаблон 1 (Титульная)</option>
                  <option value={3}>Шаблон 3 (Текст + Графика)</option>
                  <option value={5}>Шаблон 5 (Структурированный)</option>
                </select>
              </div>
              <div className="slide-selector-group">
                <label htmlFor={`attachment-${slide.id}`}>Приложение:</label>
                <select
                  id={`attachment-${slide.id}`}
                  className="slide-select"
                  value={slide.attachment_type || 'none'}
                  onChange={handleAttachmentTypeChange}
                >
                  <option value="none">Не выбрано</option>
                  <option value="image">Картинка</option>
                  <option value="chart">График</option>
                </select>
              </div>
            </div>
          </div>
        </div>
      </div>

      <ul className="slide-bullets">
        {(slide.content || []).map((bullet, index) => (
          <li key={index} className="bullet-item">
            <span>•</span>
            <input
              type="text"
              className="bullet-input"
              value={bullet}
              onChange={(e) => handleBulletChange(index, e.target.value)}
              placeholder="Bullet point"
            />
            <button
              className="bullet-remove"
              onClick={() => handleRemoveBullet(index)}
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </li>
        ))}
      </ul>

      <div className="slide-actions">
        <button className="slide-action-btn" onClick={handleAddBullet}>
          + Add Bullet
        </button>
        <button className="slide-action-btn" onClick={() => onDelete(slide.id)}>
          Delete Slide
        </button>
      </div>
    </li>
  );
}

export default function StructurePage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { structure, getStructure, updateStructure, error, clearError, loading } = useProjectStore();
  const [slides, setSlides] = useState([]);

  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  );

  useEffect(() => {
    if (projectId) {
      getStructure(projectId);
    }
  }, [projectId, getStructure]);

  useEffect(() => {
    if (structure?.slides) {
      setSlides(
        structure.slides.map((slide, index) => ({
          ...slide,
          id: slide.id || `slide-${index}`,
          template: slide.template || 3,  // Default to template 3 if not set
          attachment_type: slide.attachment_type || 'none',  // Default to 'none' if not set
        }))
      );
    }
  }, [structure]);

  const handleDragEnd = (event) => {
    const { active, over } = event;

    if (active.id !== over.id) {
      setSlides((items) => {
        const oldIndex = items.findIndex((item) => item.id === active.id);
        const newIndex = items.findIndex((item) => item.id === over.id);
        return arrayMove(items, oldIndex, newIndex);
      });
    }
  };

  const handleSlideUpdate = (slideId, updatedSlide) => {
    setSlides((items) =>
      items.map((item) => (item.id === slideId ? updatedSlide : item))
    );
  };

  const handleSlideDelete = (slideId) => {
    setSlides((items) => items.filter((item) => item.id !== slideId));
  };

  const handleAddSlide = () => {
    const newSlide = {
      id: `slide-${Date.now()}`,
      title: 'New Slide',
      layout: 'default',
      content: [],
      template: 3,
      attachment_type: 'none',
    };
    setSlides((items) => [...items, newSlide]);
  };

  const handleSave = async () => {
    try {
      // Preserve existing metadata if it exists
      const updatedStructure = {
        ...structure,
        slides,
        metadata: {
          ...structure?.metadata,
          total_slides: slides.length,
        }
      };
      await updateStructure(projectId, updatedStructure);
      navigate(`/project/${projectId}`);
    } catch (err) {
      console.error('Failed to update structure:', err);
    }
  };

  const handleCancel = () => {
    navigate(`/project/${projectId}`);
  };

  return (
    <div className="structure-page">
      <div className="structure-header">
        <h1 className="structure-title">Edit Presentation Structure</h1>
        <p className="structure-description">
          Drag to reorder slides, edit titles and content
        </p>
      </div>

      {error && <ErrorBanner error={error} onClose={clearError} />}

      <DndContext
        sensors={sensors}
        collisionDetection={closestCenter}
        onDragEnd={handleDragEnd}
      >
        <SortableContext
          items={slides.map((s) => s.id)}
          strategy={verticalListSortingStrategy}
        >
          <ul className="slide-list">
            {slides.map((slide) => (
              <SortableSlide
                key={slide.id}
                slide={slide}
                onUpdate={handleSlideUpdate}
                onDelete={handleSlideDelete}
              />
            ))}
          </ul>
        </SortableContext>
      </DndContext>

      <button className="add-slide-btn" onClick={handleAddSlide}>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M12 4v16m8-8H4" />
        </svg>
        Add New Slide
      </button>

      <div className="structure-actions">
        <button
          className="btn btn-primary"
          onClick={handleSave}
          disabled={loading}
        >
          {loading ? <span className="spinner" /> : null}
          Save Structure
        </button>
        <button
          className="btn btn-outline"
          onClick={handleCancel}
          disabled={loading}
        >
          Cancel
        </button>
      </div>
    </div>
  );
}
