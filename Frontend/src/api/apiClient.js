const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api-hak-3.ruka.me';

class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

async function apiFetch(endpoint, options = {}) {
  const url = `${API_BASE_URL}${endpoint}`;
  
  const defaultHeaders = {
    'Content-Type': 'application/json',
  };

  const config = {
    ...options,
    headers: {
      ...defaultHeaders,
      ...options.headers,
    },
  };

  try {
    const response = await fetch(url, config);
    
    if (!response.ok) {
      let errorData;
      try {
        errorData = await response.json();
      } catch {
        errorData = { message: response.statusText };
      }
      
      // Handle array detail format from FastAPI validation errors
      let errorMessage = 'An error occurred';
      if (errorData.detail) {
        if (Array.isArray(errorData.detail)) {
          errorMessage = errorData.detail.map(err => err.msg || JSON.stringify(err)).join(', ');
        } else if (typeof errorData.detail === 'string') {
          errorMessage = errorData.detail;
        }
      } else if (errorData.message) {
        errorMessage = errorData.message;
      }
      
      throw new ApiError(
        errorMessage,
        response.status,
        errorData
      );
    }

    const contentType = response.headers.get('content-type');
    if (contentType && contentType.includes('application/json')) {
      return await response.json();
    }
    
    return response;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }
    throw new ApiError(error.message || 'Network error', 0, null);
  }
}

// Project APIs
export const projectApi = {
  create: async (data) => {
    return apiFetch('/api/projects/', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  get: async (projectId) => {
    return apiFetch(`/api/projects/${projectId}`);
  },

  delete: async (projectId) => {
    return apiFetch(`/api/projects/${projectId}`, {
      method: 'DELETE',
    });
  },

  updateSettings: async (projectId, settings) => {
    return apiFetch(`/api/projects/${projectId}/settings`, {
      method: 'PATCH',
      body: JSON.stringify({ settings }),
    });
  },
};

// Files APIs
export const filesApi = {
  list: async (projectId) => {
    return apiFetch(`/api/projects/${projectId}/files`);
  },

  upload: async (projectId, files) => {
    if (!files || files.length === 0) {
      throw new ApiError('No files selected', 400, null);
    }

    const formData = new FormData();
    
    // Append each file with the exact field name the backend expects
    files.forEach((file) => {
      console.log('Appending file:', file.name, file.type, file.size);
      formData.append('files', file, file.name);
    });

    // Don't set Content-Type header - let the browser set it with the boundary
    const url = `${API_BASE_URL}/api/projects/${projectId}/files`;
    
    console.log('Uploading', files.length, 'files to', url);
    
    try {
      const response = await fetch(url, {
        method: 'POST',
        body: formData,
        // No headers - browser will set multipart/form-data with boundary
      });
      
      if (!response.ok) {
        let errorData;
        try {
          errorData = await response.json();
        } catch {
          errorData = { message: response.statusText };
        }
        
        throw new ApiError(
          errorData.detail || errorData.message || 'Upload failed',
          response.status,
          errorData
        );
      }

      return await response.json();
    } catch (error) {
      if (error instanceof ApiError) {
        throw error;
      }
      throw new ApiError(error.message || 'Upload failed', 0, null);
    }
  },

  delete: async (projectId, fileId) => {
    return apiFetch(`/api/projects/${projectId}/files/${fileId}`, {
      method: 'DELETE',
    });
  },

  download: async (projectId, fileId) => {
    const response = await fetch(
      `${API_BASE_URL}/api/projects/${projectId}/download/${fileId}`
    );
    
    if (!response.ok) {
      throw new ApiError('Download failed', response.status);
    }
    
    return response.blob();
  },
};

// Indexing APIs
export const indexApi = {
  start: async (projectId) => {
    return apiFetch(`/api/projects/${projectId}/index`, {
      method: 'POST',
    });
  },
};

// Structure APIs
export const structureApi = {
  generate: async (projectId, preferences = {}) => {
    return apiFetch(`/api/projects/${projectId}/structure/generate`, {
      method: 'POST',
      body: JSON.stringify(preferences),
    });
  },

  get: async (projectId) => {
    return apiFetch(`/api/projects/${projectId}/structure`);
  },

  update: async (projectId, structure) => {
    return apiFetch(`/api/projects/${projectId}/structure`, {
      method: 'PUT',
      body: JSON.stringify(structure),
    });
  },
};

// Models API
export const modelsApi = {
  getAll: async () => {
    return apiFetch('/api/models');
  },
};

// Slides APIs
export const slidesApi = {
  // Queue presentation generation
  queueGeneration: async (projectId) => {
    return apiFetch(`/api/projects/${projectId}/generate`, {
      method: 'POST',
    });
  },

  getAll: async (projectId) => {
    return apiFetch(`/api/projects/${projectId}/slides`);
  },

  selectVariant: async (projectId, slideId, variantId) => {
    return apiFetch(`/api/projects/${projectId}/slides/${slideId}`, {
      method: 'PATCH',
      body: JSON.stringify({ selected_variant_id: variantId }),
    });
  },
};

// Export APIs
export const exportApi = {
  export: async (projectId, format = 'pptx') => {
    return apiFetch(`/api/projects/${projectId}/export?format=${format}`, {
      method: 'POST',
    });
  },

  download: async (projectId) => {
    const response = await fetch(
      `${API_BASE_URL}/api/projects/${projectId}/download/presentation`
    );
    
    if (!response.ok) {
      throw new ApiError('Download failed', response.status);
    }
    
    return response.blob();
  },
};

// Status APIs
export const statusApi = {
  getTask: async (taskId) => {
    return apiFetch(`/api/tasks/${taskId}`);
  },

  getSystem: async () => {
    return apiFetch('/api/system');
  },
};

export { ApiError };
