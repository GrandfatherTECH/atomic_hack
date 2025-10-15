import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import {
  projectApi,
  filesApi,
  indexApi,
  structureApi,
  slidesApi,
  exportApi,
  statusApi,
} from '../api/apiClient';

const useProjectStore = create(
  persist(
    (set, get) => ({
      // State
    projects: [], // List of all projects persisted locally
      currentProject: null,
      currentProjectId: null,
      structure: null,
      slides: [],
      slidesComplete: false,
      slidesTotal: 0,
      slidesGenerated: 0,
      error: null,
      loading: false,
      taskStatus: null,

      // Actions
      setError: (error) => set({ error }),
      clearError: () => set({ error: null }),
      setLoading: (loading) => set({ loading }),

      // Create new project
      createProject: async (projectData) => {
        try {
          set({ loading: true, error: null });
          const project = await projectApi.create(projectData);
          
          set((state) => ({
            projects: [
              ...state.projects,
              { ...project, isMissing: false, missingReason: null },
            ],
            currentProject: { ...project, isMissing: false, missingReason: null },
            currentProjectId: project.id,
            taskStatus: null,
            loading: false,
          }));
          
          return project;
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      // Load existing project
      loadProject: async (projectId) => {
        try {
          set({ loading: true, error: null });
          const project = await projectApi.get(projectId);

          set((state) => {
            const enhancedProject = {
              ...project,
              isMissing: false,
              missingReason: null,
            };

            return {
              currentProject: enhancedProject,
              currentProjectId: projectId,
              projects: state.projects.some((p) => p.id === projectId)
                ? state.projects.map((p) => (p.id === projectId ? enhancedProject : p))
                : [...state.projects, enhancedProject],
              taskStatus: project.current_task_status || null,
              loading: false,
            };
          });

          return project;
        } catch (error) {
          set((state) => {
            if (error.status === 404) {
              return {
                error: error.message,
                loading: false,
                currentProject: null,
                currentProjectId: null,
                taskStatus: null,
                projects: state.projects.map((project) =>
                  project.id === projectId
                    ? {
                        ...project,
                        isMissing: true,
                        missingReason: 'Project removed or expired',
                      }
                    : project
                ),
              };
            }

            return { error: error.message, loading: false };
          });
          throw error;
        }
      },

      // Switch to a project from the list
      switchProject: (projectId) => {
        const project = get().projects.find((p) => p.id === projectId);
        if (project) {
          set({
            currentProject: project,
            currentProjectId: projectId,
            structure: null,
            slides: [],
            taskStatus: project.current_task_status || null,
          });
        }
      },

      // Delete project
      deleteProject: async (projectId) => {
        try {
          set({ loading: true, error: null });
          await projectApi.delete(projectId);
          
          set((state) => ({
            projects: state.projects.filter((p) => p.id !== projectId),
            currentProject:
              state.currentProjectId === projectId ? null : state.currentProject,
            currentProjectId:
              state.currentProjectId === projectId ? null : state.currentProjectId,
            taskStatus:
              state.currentProjectId === projectId ? null : state.taskStatus,
            loading: false,
          }));
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      // Update project settings
      updateSettings: async (projectId, settings) => {
        try {
          set({ loading: true, error: null });
          const updatedProject = await projectApi.updateSettings(projectId, settings);
          
          set((state) => {
            const enhanced = {
              ...updatedProject,
              isMissing: false,
              missingReason: null,
            };

            return {
              currentProject:
                state.currentProjectId === projectId
                  ? { ...state.currentProject, ...enhanced }
                  : state.currentProject,
              projects: state.projects.map((p) =>
                p.id === projectId ? { ...p, ...enhanced } : p
              ),
              loading: false,
            };
          });
          
          return updatedProject;
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      // Upload files
      uploadFiles: async (projectId, files) => {
        try {
          set({ loading: true, error: null });
          const result = await filesApi.upload(projectId, files);
          set({ loading: false });
          return result;
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      // Start indexing
      startIndexing: async (projectId) => {
        try {
          set({ loading: true, error: null });
          const result = await indexApi.start(projectId);
          set({ loading: false, taskStatus: result });
          set((state) => {
            const updater = (project) =>
              project.id === projectId
                ? {
                    ...project,
                    status: 'indexing',
                    current_task_id: result.task_id,
                    isMissing: false,
                    missingReason: null,
                  }
                : project;

            return {
              currentProject:
                state.currentProject && state.currentProject.id === projectId
                  ? updater(state.currentProject)
                  : state.currentProject,
              projects: state.projects.map(updater),
            };
          });
          return result;
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      // Poll task status
      pollTaskStatus: async (taskId) => {
        try {
          const status = await statusApi.getTask(taskId);

          set((state) => {
            const normalizeProject = (project) =>
              project.id === state.currentProjectId
                ? {
                    ...project,
                    status:
                      status.status === 'completed' || status.status === 'finished'
                        ? 'completed'
                        : status.status === 'failed' || status.status === 'error'
                        ? 'failed'
                        : project.status,
                    indexing_message: status.message || project.indexing_message,
                  }
                : project;

            return {
              taskStatus: status,
              currentProject: state.currentProject
                ? normalizeProject(state.currentProject)
                : null,
              projects: state.projects.map(normalizeProject),
            };
          });
          return status;
        } catch (error) {
          set({ error: error.message });
          throw error;
        }
      },

      // Generate structure
      generateStructure: async (projectId, preferences = null) => {
        try {
          set({ loading: true, error: null });
          
          // Get preferences from current project settings if not provided
          const prefs = preferences || get().currentProject?.settings?.presentation;
          
          const structure = await structureApi.generate(projectId, prefs);
          set({ structure, loading: false });
          return structure;
        } catch (error) {
          // Provide user-friendly error messages
          let errorMessage = error.message;
          
          if (error.status === 400 && errorMessage.includes('No indexed content')) {
            errorMessage = 'Please upload and index documents before generating structure.';
          } else if (errorMessage.includes('Empty choices') || errorMessage.includes('empty response')) {
            errorMessage = 'AI model is temporarily unavailable. Please try again in a moment.';
          }
          
          set({ error: errorMessage, loading: false });
          throw error;
        }
      },

      // Get structure
      getStructure: async (projectId) => {
        try {
          set({ loading: true, error: null });
          const structure = await structureApi.get(projectId);
          set({ structure, loading: false });
          return structure;
        } catch (error) {
          // Don't show error banner for 404 - structure might not exist yet
          if (error.status === 404) {
            set({ structure: null, loading: false });
          } else {
            set({ error: error.message, loading: false });
          }
          throw error;
        }
      },

      // Update structure
      updateStructure: async (projectId, structure) => {
        try {
          set({ loading: true, error: null });
          const updatedStructure = await structureApi.update(projectId, structure);
          set({ structure: updatedStructure, loading: false });
          return updatedStructure;
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      // Queue presentation generation (NEW API)
      queuePresentationGeneration: async (projectId) => {
        try {
          set({ loading: true, error: null });
          const result = await slidesApi.queueGeneration(projectId);
          
          // Update project status
          set((state) => {
            const updater = (project) =>
              project.id === projectId
                ? {
                    ...project,
                    status: 'generating_slides',
                    current_task_id: result.task_id,
                  }
                : project;

            return {
              currentProject:
                state.currentProject && state.currentProject.id === projectId
                  ? updater(state.currentProject)
                  : state.currentProject,
              projects: state.projects.map(updater),
              taskStatus: { task_id: result.task_id, status: 'queued' },
              loading: false,
            };
          });
          
          return result;
        } catch (error) {
          // Provide user-friendly error messages
          let errorMessage = error.message;
          
          if (error.status === 400 && errorMessage.includes('Structure not found')) {
            errorMessage = 'Please generate presentation structure first before generating slides.';
          } else if (errorMessage.includes('invalid or empty')) {
            errorMessage = 'Structure is invalid. Please regenerate structure.';
          }
          
          set({ error: errorMessage, loading: false });
          throw error;
        }
      },

      // DEPRECATED: Use queuePresentationGeneration instead
      // This method redirects to the new API
      generateSlides: async (projectId) => {
        console.warn('generateSlides is deprecated. Use queuePresentationGeneration instead.');
        return get().queuePresentationGeneration(projectId);
      },

      // Get all slides with variants (supports new format with complete field)
      getSlides: async (projectId) => {
        try {
          const slidesData = await slidesApi.getAll(projectId);
          
          // Handle new format: { slides: [...], complete: bool, total: num, generated: num }
          if (slidesData && typeof slidesData === 'object' && 'slides' in slidesData) {
            set({ 
              slides: slidesData.slides || [],
              slidesComplete: slidesData.complete || false,
              slidesTotal: slidesData.total || 0,
              slidesGenerated: slidesData.generated || 0,
              loading: false,
              error: null 
            });
            return slidesData;
          }
          
          // Handle old format: just an array of slides
          set({ 
            slides: slidesData || [], 
            slidesComplete: true,
            loading: false,
            error: null 
          });
          return { slides: slidesData, complete: true };
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      // Select slide variant
      selectVariant: async (projectId, slideId, variantId) => {
        try {
          set({ loading: true, error: null });
          const result = await slidesApi.selectVariant(projectId, slideId, variantId);
          set({ loading: false });
          return result;
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      // Export presentation
      exportPresentation: async (projectId) => {
        try {
          set({ loading: true, error: null });
          const result = await exportApi.export(projectId);
          
          // If the result includes a task_id, poll for completion
          if (result.task_id) {
            console.log('Export queued with task_id:', result.task_id);
            
            // Poll the task status until it's complete
            const pollInterval = 4000; // 2 seconds
            const maxAttempts = 150; // 5 minutes max (150 * 2s = 300s)
            let attempts = 0;
            
            while (attempts < maxAttempts) {
              try {
                const taskStatus = await statusApi.getTask(result.task_id);
                console.log('Task status:', taskStatus);
                
                if (taskStatus.status === 'finished') {
                  console.log('Export completed successfully');
                  set({ loading: false });
                  return { ...result, completed: true };
                } else if (taskStatus.status === 'failed') {
                  // Extract detailed error message if available
                  let errorMessage = 'Export task failed';
                  if (taskStatus.error) {
                    // If error is a string, use it directly
                    if (typeof taskStatus.error === 'string') {
                      errorMessage = taskStatus.error;
                    } else {
                      errorMessage = JSON.stringify(taskStatus.error);
                    }
                  }
                  console.error('Task failed with error:', errorMessage);
                  throw new Error(errorMessage);
                }
                
                // Task is still queued or started - wait and retry
                await new Promise(resolve => setTimeout(resolve, pollInterval));
                attempts++;
              } catch (pollError) {
                console.error('Error polling task status:', pollError);
                // If this is a task failure error, rethrow it
                if (pollError.message && pollError.message.includes('Export task failed')) {
                  throw pollError;
                }
                // Otherwise, wait and try again (network issues, etc.)
                await new Promise(resolve => setTimeout(resolve, pollInterval));
                attempts++;
              }
            }
            
            throw new Error('Export timeout - task took too long to complete');
          }
          
          set({ loading: false });
          return result;
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      // Download presentation
      downloadPresentation: async (projectId) => {
        try {
          set({ loading: true, error: null });
          const blob = await exportApi.download(projectId);
          set({ loading: false });
          
          // Trigger download
          const url = window.URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = `presentation_${projectId}.pptx`;
          document.body.appendChild(a);
          a.click();
          window.URL.revokeObjectURL(url);
          document.body.removeChild(a);
          
          return blob;
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      // Clear current project
      clearCurrentProject: () =>
        set({
          currentProject: null,
          currentProjectId: null,
          structure: null,
          slides: [],
          taskStatus: null,
        }),

      removeLocalProject: (projectId) =>
        set((state) => ({
          projects: state.projects.filter((project) => project.id !== projectId),
          currentProject:
            state.currentProjectId === projectId ? null : state.currentProject,
          currentProjectId:
            state.currentProjectId === projectId ? null : state.currentProjectId,
          taskStatus:
            state.currentProjectId === projectId ? null : state.taskStatus,
        })),
    }),
    {
      name: 'autopresentation-storage',
      partialize: (state) => ({
        projects: state.projects,
        currentProjectId: state.currentProjectId,
      }),
    }
  )
);

export default useProjectStore;
