export function getErrorMessage(error) {
  if (error?.message) {
    return error.message;
  }
  
  if (typeof error === 'string') {
    return error;
  }
  
  return 'An unexpected error occurred';
}

export function handleApiError(error, fallbackMessage = 'Operation failed') {
  console.error('API Error:', error);
  
  if (error?.status === 404) {
    return 'Resource not found';
  }
  
  if (error?.status === 401 || error?.status === 403) {
    return 'Access denied';
  }
  
  if (error?.status === 500) {
    return 'Server error. Please try again later';
  }
  
  if (error?.status === 0) {
    return 'Network error. Please check your connection';
  }
  
  return error?.message || fallbackMessage;
}
