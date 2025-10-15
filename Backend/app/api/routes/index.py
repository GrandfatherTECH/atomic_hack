import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from app.core.task_queue import task_queue
from app.tasks.indexing import index_project_files

router = APIRouter(tags=["Indexing"])

@router.post("/{project_id}/index")
async def index_project(project_id: str):
    """Start indexing task for a project"""
    try:
        # Queue the indexing task - RQ will automatically pass the job context as the first parameter
        job = task_queue.enqueue_task(
            index_project_files,
            project_id,
            job_timeout='30m',  # 30 minutes timeout for indexing job
            result_ttl=0  # Don't keep job results
        )
        
        # Update project meta with current task_id
        meta_path = Path("data") / "projects" / project_id / "meta.json"
        if meta_path.exists():
            with open(meta_path, "r", encoding="utf-8") as f:
                project_data = json.load(f)
            
            project_data["current_task_id"] = job.id
            project_data["status"] = "indexing"
            
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(project_data, f, ensure_ascii=False, default=str)
        
        # Now update the task status with initial status
        from app.tasks.indexing import update_task_status
        update_task_status(job.id, "queued", "initial", 0.0, f"Indexing queued for project {project_id}")
        
        return {
            "message": f"Indexing started for project {project_id}",
            "job_id": job.id,
            "task_id": job.id,  # Same ID for both job and task
            "status": "queued"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error starting indexing task: {str(e)}")