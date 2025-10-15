from fastapi import APIRouter
from app.core.task_queue import task_queue

router = APIRouter(tags=["Status"])

@router.get("/status")
async def get_api_status():
    return {"status": "ok", "message": "API is running"}

@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """Get the status of a specific task by its ID"""
    state = task_queue.fetch_task_state(task_id)

    if state:
        return state

    return {
        "task_id": task_id,
        "status": "not_found",
        "message": "Task not found"
    }

@router.get("/system")
async def get_system_status():
    return {"status": "ok", "message": "System is operational"}