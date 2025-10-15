// Test utility to verify file upload functionality
export async function testFileUpload(projectId, files) {
  console.group('File Upload Test');
  console.log('Project ID:', projectId);
  console.log('Files count:', files?.length || 0);
  
  if (!files || files.length === 0) {
    console.error('❌ No files provided');
    console.groupEnd();
    return false;
  }

  files.forEach((file, index) => {
    console.log(`File ${index + 1}:`, {
      name: file.name,
      type: file.type,
      size: file.size,
      lastModified: new Date(file.lastModified).toISOString(),
      isFile: file instanceof File,
      isBlob: file instanceof Blob,
    });
  });

  const formData = new FormData();
  files.forEach((file) => {
    formData.append('files', file, file.name);
  });

  console.log('FormData entries:');
  for (let [key, value] of formData.entries()) {
    console.log(`  ${key}:`, value instanceof File ? `File: ${value.name}` : value);
  }

  console.groupEnd();
  return true;
}
