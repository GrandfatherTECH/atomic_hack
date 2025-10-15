import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
import aiofiles

from app.core.config import Config

router = APIRouter(tags=["Files"])

PROJECTS_DIR = Config.PROJECTS_DIR

@router.get("/{project_id}/files")
async def list_files(project_id: str):
    """Get list of uploaded files for a project"""
    try:
        # Check if project exists
        meta_path = PROJECTS_DIR / project_id / "meta.json"
        if not meta_path.exists():
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Get files log
        files_log_path = PROJECTS_DIR / project_id / "files.json"
        
        if not files_log_path.exists():
            return {"files": [], "total": 0}
        
        # Load files log
        async with aiofiles.open(files_log_path, "r", encoding="utf-8") as f:
            files_log = json.loads(await f.read())
        
        # Filter out only successful uploads
        successful_files = [f for f in files_log if f.get("status") == "success"]
        
        return {
            "files": files_log,  # All files including errors
            "successful_files": successful_files,
            "total": len(files_log),
            "successful_count": len(successful_files)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing files: {str(e)}")

@router.get("/{project_id}/files/{file_id}")
async def get_file_info(project_id: str, file_id: str):
    """Get information about a specific file"""
    try:
        # Check if project exists
        meta_path = PROJECTS_DIR / project_id / "meta.json"
        if not meta_path.exists():
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Get files log
        files_log_path = PROJECTS_DIR / project_id / "files.json"
        
        if not files_log_path.exists():
            raise HTTPException(status_code=404, detail=f"File {file_id} not found")
        
        # Load files log
        async with aiofiles.open(files_log_path, "r", encoding="utf-8") as f:
            files_log = json.loads(await f.read())
        
        # Find the file
        for file_record in files_log:
            if file_record["id"] == file_id:
                return file_record
        
        raise HTTPException(status_code=404, detail=f"File {file_id} not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting file info: {str(e)}")

@router.delete("/{project_id}/files/{file_id}")
async def delete_file(project_id: str, file_id: str):
    """Delete a specific file"""
    try:
        # Check if project exists
        meta_path = PROJECTS_DIR / project_id / "meta.json"
        if not meta_path.exists():
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
        
        # Get files log
        files_log_path = PROJECTS_DIR / project_id / "files.json"
        
        if not files_log_path.exists():
            raise HTTPException(status_code=404, detail=f"File {file_id} not found")
        
        # Load files log
        async with aiofiles.open(files_log_path, "r", encoding="utf-8") as f:
            files_log = json.loads(await f.read())
        
        # Find and remove the file
        file_found = False
        updated_files = []
        file_to_delete = None
        
        for file_record in files_log:
            if file_record["id"] == file_id:
                file_found = True
                file_to_delete = file_record
            else:
                updated_files.append(file_record)
        
        if not file_found:
            raise HTTPException(status_code=404, detail=f"File {file_id} not found")
        
        # Delete the actual file from disk
        if file_to_delete and file_to_delete.get("stored_filename"):
            file_path = PROJECTS_DIR / project_id / "uploads" / file_to_delete["stored_filename"]
            if file_path.exists():
                file_path.unlink()
        
        # Save updated files log
        async with aiofiles.open(files_log_path, "w", encoding="utf-8") as f:
            await f.write(json.dumps(updated_files, ensure_ascii=False, default=str))
        
        return {"message": f"File {file_id} deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting file: {str(e)}")