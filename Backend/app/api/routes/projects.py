import json
import os
import mimetypes
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, Optional
from uuid import uuid4

import aiofiles
from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.config import Config
from app.core.logger import setup_logger
from app.core.task_queue import task_queue
from app.models.project import Project

logger = setup_logger(__name__)

router = APIRouter(
    tags=["Projects"],
    responses={404: {"description": "Project not found"}}
)

# Directory for storing project data
PROJECTS_DIR = Config.PROJECTS_DIR
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

class ProjectCreateRequest(BaseModel):
    name: str
    ttl_hours: int
    settings: Optional[Dict[str, Any]] = {}
    status: str = "created"

class ProjectUpdateSettingsRequest(BaseModel):
    settings: Dict[str, Any]

def get_project_path(project_id: str) -> Path:
    """Get the path to a project's meta.json file"""
    return PROJECTS_DIR / project_id / "meta.json"

def save_project_meta(project_id: str, project_data: Dict[str, Any]):
    """Save project metadata to meta.json"""
    project_dir = PROJECTS_DIR / project_id
    project_dir.mkdir(parents=True, exist_ok=True)

    # Strip runtime-only values before persisting
    runtime_keys = {"current_task_status", "active_task"}
    for key in runtime_keys:
        project_data.pop(key, None)
    
    # Convert datetime objects to ISO format strings for JSON serialization
    serializable_data = {}
    for key, value in project_data.items():
        if isinstance(value, datetime):
            serializable_data[key] = value.isoformat()
        else:
            serializable_data[key] = value
    
    meta_path = project_dir / "meta.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(serializable_data, f, ensure_ascii=False)

def load_project_meta(project_id: str) -> Dict[str, Any]:
    """Load project metadata from meta.json"""
    meta_path = get_project_path(project_id)
    if not meta_path.exists():
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    
    with open(meta_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Convert ISO format strings back to datetime objects where needed
    if "created_at" in data and isinstance(data["created_at"], str):
        data["created_at"] = datetime.fromisoformat(data["created_at"])
    if "expires_at" in data and isinstance(data["expires_at"], str):
        data["expires_at"] = datetime.fromisoformat(data["expires_at"])
    
    return data

def delete_project_data(project_id: str):
    """Delete project directory and all its content, including OpenSearch records"""
    from app.tasks.cleanup import cleanup_project_data
    # Use the centralized cleanup function that handles both filesystem and OpenSearch
    cleanup_project_data(project_id)

def schedule_project_deletion(project_id: str, ttl_hours: int):
    """Schedule project deletion after TTL hours using Redis RQ"""
    if ttl_hours <= 0:
        logger.warning(
            "TTL for project %s is non-positive (%s). Deleting immediately.",
            project_id,
            ttl_hours,
        )
        delete_project_data(project_id)
        return None

    deletion_time = datetime.utcnow() + timedelta(hours=ttl_hours)

    job = task_queue.enqueue_task_at(
        deletion_time,
        delete_project_data,
        project_id,
        job_timeout='10m',
        result_ttl=0,
    )

    logger.info(
        "Scheduled deletion for project %s at %s (job_id=%s)",
        project_id,
        deletion_time.isoformat(),
        job.id,
    )

    return job

@router.post("/")
async def create_project(request: ProjectCreateRequest):
    """Create a new project with UUID and TTL"""
    project_id = str(uuid4())
    
    # Create project data
    project_data = {
        "id": project_id,
        "name": request.name,
        "ttl_hours": request.ttl_hours,
        "settings": request.settings,
        "status": request.status,
        "created_at": datetime.utcnow().isoformat(),
        "expires_at": (datetime.utcnow() + timedelta(hours=request.ttl_hours)).isoformat(),
        "current_task_id": None,
        "current_task_status": None,
        "last_indexed": None,
        "indexing_message": None,
    }
    
    # Create project directory structure
    project_dir = PROJECTS_DIR / project_id
    project_dir.mkdir(parents=True, exist_ok=True)
    
    # Create subdirectories
    (project_dir / "uploads").mkdir(exist_ok=True)
    (project_dir / "slides").mkdir(exist_ok=True)
    (project_dir / "export").mkdir(exist_ok=True)
    
    # Save project metadata
    save_project_meta(project_id, project_data)
    
    # Schedule deletion task
    deletion_job = schedule_project_deletion(project_id, request.ttl_hours)
    if deletion_job:
        project_data["deletion_job_id"] = deletion_job.id
        save_project_meta(project_id, project_data)
    
    # Return project data as Project model
    return Project(**project_data)

@router.get("/{project_id}")
async def get_project(project_id: str):
    """Get project state"""
    try:
        project_data = load_project_meta(project_id)

        task_id = project_data.get("current_task_id")
        if task_id:
            try:
                task_state = task_queue.fetch_task_state(task_id)
            except Exception:
                task_state = None
            if task_state:
                project_data["current_task_status"] = task_state

        return Project(**project_data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found: {str(e)}")

@router.delete("/{project_id}")
async def delete_project(project_id: str):
    """Delete project and its data"""
    try:
        # Check if project exists
        load_project_meta(project_id)
        
        # Delete project data
        delete_project_data(project_id)
        
        return {"message": f"Project {project_id} deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found: {str(e)}")

@router.patch("/{project_id}/settings")
async def update_project_settings(project_id: str, request: ProjectUpdateSettingsRequest):
    """Update project settings (theme, roles, model)"""
    try:
        # Load existing project data
        project_data = load_project_meta(project_id)
        
        # Update settings
        project_data["settings"].update(request.settings)
        
        # Save updated project data
        save_project_meta(project_id, project_data)
        
        return Project(**project_data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found: {str(e)}")

@router.post("/{project_id}/generate")
async def queue_presentation_generation(project_id: str):
    """Queue presentation generation task - checks structure and starts slide generation"""
    logger.info(f"=== Starting presentation generation queue for project: {project_id} ===")
    try:
        # 1. Check if project exists
        logger.info(f"Step 1: Checking if project {project_id} exists")
        project_data = load_project_meta(project_id)
        logger.info(f"Project found: {project_data.get('name', 'Unknown')}")
        
        # 2. Check if structure exists
        structure_path = PROJECTS_DIR / project_id / "slides" / "drafts.json"
        logger.info(f"Step 2: Checking structure at {structure_path}")
        logger.info(f"Structure exists: {structure_path.exists()}")
        
        if not structure_path.exists():
            logger.error(f"Structure not found at {structure_path}")
            raise HTTPException(
                status_code=400,
                detail="Presentation structure not found. Please generate structure first."
            )
        
        # 3. Validate structure has slides
        logger.info(f"Step 3: Loading and validating structure")
        with open(structure_path, "r", encoding="utf-8") as f:
            structure = json.load(f)
        
        logger.info(f"Structure keys: {structure.keys()}")
        logger.info(f"Number of slides in structure: {len(structure.get('slides', []))}")
        
        if "slides" not in structure or not structure["slides"]:
            logger.error(f"Invalid structure: 'slides' key missing or empty")
            raise HTTPException(
                status_code=400,
                detail="Structure is invalid or empty. Please regenerate structure."
            )
        
        # 4. Queue the slide generation task
        logger.info(f"Step 4: Queuing slide generation task")
        from app.tasks.slide_generation import generate_presentation_slides
        
        job = task_queue.enqueue_task(
            generate_presentation_slides,
            project_id,
            job_timeout='60m',  # 1 час на генерацию
            result_ttl=3600
        )
        logger.info(f"Task queued with job_id: {job.id}")
        
        # 5. Update project meta with task_id and status
        logger.info(f"Step 5: Updating project metadata")
        project_data["current_task_id"] = job.id
        project_data["status"] = "generating_slides"
        save_project_meta(project_id, project_data)
        
        logger.info(f"=== Successfully queued presentation generation for project {project_id} (job_id={job.id}) ===")
        
        return {
            "status": "queued",
            "task_id": job.id,
            "message": "Presentation generation started",
            "total_slides": len(structure["slides"])
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error queuing presentation generation for project {project_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error queuing generation: {str(e)}")


@router.post("/{project_id}/files")
async def upload_project_files(project_id: str, files: list[UploadFile] = File(...)):
    """Upload multiple files to a project"""
    logger.info(f"=== Starting file upload for project: {project_id} ===")
    logger.info(f"Number of files to upload: {len(files)}")
    try:
        # Check if project exists
        logger.info(f"Checking if project {project_id} exists")
        load_project_meta(project_id)
        
        # Get project uploads directory
        uploads_dir = PROJECTS_DIR / project_id / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        
        # File log to track uploads
        files_log_path = PROJECTS_DIR / project_id / "files.json"
        
        # Initialize or load existing files log
        if files_log_path.exists():
            async with aiofiles.open(files_log_path, "r", encoding="utf-8") as f:
                files_log = json.loads(await f.read())
        else:
            files_log = []
        
        uploaded_files_info = []
        
        for file in files:
            # Validate file type
            mime_type, _ = mimetypes.guess_type(file.filename)
            allowed_types = [
                "application/pdf",           # PDF
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",  # DOCX
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",        # XLSX
                "application/vnd.openxmlformats-officedocument.presentationml.presentation" # PPTX
            ]
            
            if mime_type not in allowed_types:
                # Add to log with error status
                file_info = {
                    "id": str(uuid4()),
                    "filename": file.filename,
                    "status": "error",
                    "error": f"File type not allowed: {mime_type}",
                    "uploaded_at": datetime.utcnow().isoformat()
                }
                files_log.append(file_info)
                uploaded_files_info.append(file_info)
                continue
            
            # Generate unique file ID and filename
            file_id = str(uuid4())
            file_ext = Path(file.filename).suffix
            safe_filename = f"{file_id}{file_ext}"
            file_path = uploads_dir / safe_filename
            
            # Write file using aiofiles for async operation
            async with aiofiles.open(file_path, "wb") as f:
                # Read and write file in chunks to handle large files efficiently
                while content := await file.read(1024 * 1024):  # 1MB chunks
                    await f.write(content)
            
            # Add to log with success status
            file_info = {
                "id": file_id,
                "filename": file.filename,
                "stored_filename": safe_filename,
                "status": "success",
                "size": os.path.getsize(file_path),
                "mime_type": mime_type,
                "uploaded_at": datetime.utcnow().isoformat()
            }
            files_log.append(file_info)
            uploaded_files_info.append(file_info)
        
        # Save updated file log
        async with aiofiles.open(files_log_path, "w", encoding="utf-8") as f:
            await f.write(json.dumps(files_log, ensure_ascii=False, default=str))
        
        # Automatically start indexing if any files were successfully uploaded
        successful_uploads = [f for f in uploaded_files_info if f.get("status") == "success"]
        logger.info(f"Successfully uploaded {len(successful_uploads)} files")
        
        if successful_uploads:
            logger.info(f"Starting automatic indexing for {len(successful_uploads)} files")
            try:
                from app.core.task_queue import task_queue
                from app.tasks.indexing import index_project_files, update_task_status
                
                logger.info("Queueing indexing task...")
                # Queue the indexing task
                job = task_queue.enqueue_task(
                    index_project_files,
                    project_id,
                    job_timeout='30m',
                    result_ttl=0
                )
                logger.info(f"Indexing task queued with job_id: {job.id}")
                
                # Update project meta with current task_id
                meta_path = PROJECTS_DIR / project_id / "meta.json"
                if meta_path.exists():
                    with open(meta_path, "r", encoding="utf-8") as f:
                        project_data = json.load(f)
                    
                    project_data["current_task_id"] = job.id
                    project_data["status"] = "indexing"
                    
                    with open(meta_path, "w", encoding="utf-8") as f:
                        json.dump(project_data, f, ensure_ascii=False, default=str)
                
                # Update task status
                update_task_status(job.id, "queued", "initial", 0.0, f"Indexing queued for project {project_id}")
                
                logger.info(f"Automatically started indexing for project {project_id} (job_id={job.id})")
            except Exception as e:
                logger.error(f"Failed to start automatic indexing for project {project_id}: {e}")
        
        # Return list of uploaded file IDs
        return {"uploaded_files": uploaded_files_info}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error uploading files: {str(e)}")

@router.post("/{project_id}/export")
async def export_presentation(project_id: str, format: str = "pptx"):
    """Export presentation to PPTX format"""
    logger.info(f"=== Starting presentation export for project: {project_id} ===")
    try:
        # Check if project exists
        load_project_meta(project_id)
        
        # Check if slides exist
        slides_dir = PROJECTS_DIR / project_id / "slides"
        drafts_path = slides_dir / "drafts.json"
        
        if not drafts_path.exists():
            raise HTTPException(
                status_code=400,
                detail="No slides found. Please generate slides first."
            )
        
        # Queue the export task
        from app.tasks.export import export_presentation_with_worker
        
        job = task_queue.enqueue_task(
            export_presentation_with_worker,
            project_id,
            job_timeout='30m',
            result_ttl=3600
        )
        
        logger.info(f"Export task queued with job_id: {job.id}")
        
        return {
            "status": "queued",
            "task_id": job.id,
            "message": "Presentation export started"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting presentation for project {project_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error starting export: {str(e)}")

@router.get("/{project_id}/download/{file_id}")
async def download_file(project_id: str, file_id: str):
    """Download a specific file (currently supports PPTX export)"""
    try:
        # Check if project exists
        load_project_meta(project_id)
        
        # For the export functionality, we expect the file_id to be 'presentation'
        # which corresponds to the generated PPTX file
        if file_id == "presentation":
            # Look for the exported PPTX file
            export_path = PROJECTS_DIR / project_id / "export" / "presentation.pptx"
            
            if not export_path.exists():
                raise HTTPException(
                    status_code=404, 
                    detail="Exported presentation not found. Please generate the presentation first."
                )
            
            return FileResponse(
                path=str(export_path),
                media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                filename=f"presentation_{project_id}.pptx"
            )
        else:
            # If file_id is not 'presentation', it might be an uploaded file
            uploads_dir = PROJECTS_DIR / project_id / "uploads"
            files_log_path = PROJECTS_DIR / project_id / "files.json"
            
            if files_log_path.exists():
                async with aiofiles.open(files_log_path, "r", encoding="utf-8") as f:
                    files_log = json.loads(await f.read())
                
                # Find the file with the matching ID
                target_file = None
                for file_record in files_log:
                    if file_record["id"] == file_id:
                        target_file = file_record
                        break
                
                if target_file:
                    file_path = uploads_dir / target_file["stored_filename"]
                    if file_path.exists():
                        # Determine the appropriate media type
                        mime_type, _ = mimetypes.guess_type(file_path)
                        if not mime_type:
                            mime_type = "application/octet-stream"
                        
                        return FileResponse(
                            path=str(file_path),
                            media_type=mime_type,
                            filename=target_file["filename"]
                        )
            
            raise HTTPException(
                status_code=404,
                detail=f"File with ID {file_id} not found in project {project_id}"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Error downloading file: {str(e)}"
        )