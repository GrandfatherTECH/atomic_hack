from fastapi import APIRouter

router = APIRouter(tags=["Export"])

@router.post("/{project_id}/export")
async def export_project(project_id: str, format: str = "pptx"):
    return {"message": f"Export project {project_id} in {format} format"}

@router.get("/{project_id}/export/status/{export_id}")
async def get_export_status(project_id: str, export_id: str):
    return {"message": f"Get status of export {export_id} for project {project_id}"}

@router.get("/{project_id}/export/{export_id}/download")
async def download_export(project_id: str, export_id: str):
    return {"message": f"Download export {export_id} for project {project_id}"}