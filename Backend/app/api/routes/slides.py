import json
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel


class SlideSelectionRequest(BaseModel):
    selected_variant_id: str

router = APIRouter(tags=["Slides"])

# NOTE: Main slide generation is now in app/tasks/slide_generation.py
# Use POST /api/projects/{project_id}/generate to queue generation task


@router.get("/{project_id}/slides")
async def get_slides_with_variants(project_id: str):
    """Get list of generated slides with completion status"""
    from app.core.logger import setup_logger
    logger = setup_logger(__name__)
    
    try:
        logger.info(f"Getting slides for project: {project_id}")
        project_slides_dir = Path("data") / "projects" / project_id / "slides"
        logger.info(f"Looking for slides in: {project_slides_dir}")
        
        # Check if slides directory exists
        if not project_slides_dir.exists():
            logger.warning(f"Slides directory does not exist: {project_slides_dir}")
            return {
                "slides": [],
                "complete": False,
                "total": 0,
                "generated": 0
            }
        
        # Load structure to get total expected slides
        drafts_path = project_slides_dir / "drafts.json"
        total_slides = 0
        if drafts_path.exists():
            logger.info(f"Loading structure from {drafts_path}")
            with open(drafts_path, "r", encoding="utf-8") as f:
                structure = json.load(f)
                total_slides = len(structure.get("slides", []))
            logger.info(f"Total expected slides: {total_slides}")
        else:
            logger.warning(f"Structure file not found: {drafts_path}")
        
        slides = []
        
        # Iterate through each slide directory
        slide_dirs = [d for d in project_slides_dir.iterdir() if d.is_dir()]
        logger.info(f"Found {len(slide_dirs)} slide directories")
        
        for slide_dir in slide_dirs:
            slide_id = slide_dir.name
            logger.info(f"Processing slide directory: {slide_id}")
            
            # Look for slide.json (new format)
            slide_file = slide_dir / "slide.json"
            if slide_file.exists():
                logger.info(f"Found slide.json for {slide_id}")
                with open(slide_file, "r", encoding="utf-8") as f:
                    slide_data = json.load(f)
                
                slides.append({
                    "slide_id": slide_id,
                    "order": slide_data.get("order", 0),
                    "title": slide_data.get("title", ""),
                    "layout": slide_data.get("layout", "title_bullets"),
                    "density": slide_data.get("density", "comfortable"),
                    "attachment_type": slide_data.get("attachment_type", "none"),
                    "content": slide_data.get("content", {}),
                    "html": slide_data.get("html", ""),
                    "status": slide_data.get("status", "generated"),
                    "generated_at": slide_data.get("generated_at"),
                    "render": slide_data.get("render"),
                    "source": slide_data.get("source"),
                })
                continue
            
            # Fallback: look for PNG variants (old format)
            logger.info(f"No slide.json found for {slide_id}, looking for PNG variants")
            variants = []
            
            # First, look for PNG files directly in the slide directory
            for png_file in slide_dir.glob("*.png"):
                variant_id = png_file.stem
                variants.append({
                    "id": variant_id,
                    "image": f"/slides/{project_id}/{slide_id}/{png_file.name}"
                })
            
            # Also look in the images subdirectory
            images_dir = slide_dir / "images"
            if images_dir.exists():
                for png_file in images_dir.glob("*.png"):
                    variant_id = png_file.stem
                    variants.append({
                        "id": variant_id,
                        "image": f"/slides/{project_id}/{slide_id}/images/{png_file.name}"
                    })
            
            # Add slide to the list if it has variants
            if variants:
                logger.info(f"Found {len(variants)} PNG variants for {slide_id}")
                slides.append({
                    "slide_id": slide_id,
                    "variants": variants
                })
        
        # Sort slides by order
        slides.sort(key=lambda x: x.get("order", 0))
        
        # Determine if generation is complete
        generated_count = len(slides)
        
        # Consider generation complete if:
        # 1. All expected slides are generated, OR
        # 2. At least 80% of slides are generated (to handle edge cases)
        completion_ratio = generated_count / total_slides if total_slides > 0 else 0
        is_complete = (total_slides > 0 and generated_count >= total_slides) or completion_ratio >= 0.8
        
        # Additional check: if we have slides but structure shows fewer, something is wrong
        if total_slides > 0 and generated_count > total_slides:
            logger.warning(f"Generated slides ({generated_count}) exceed expected total ({total_slides})")
            is_complete = True  # Consider it complete anyway
        
        logger.info(f"Returning {generated_count} slides out of {total_slides} total (complete: {is_complete}, ratio: {completion_ratio:.2f})")
        
        return {
            "slides": slides,
            "complete": is_complete,
            "total": total_slides,
            "generated": generated_count
        }
        
    except Exception as e:
        logger.error(f"Error retrieving slides for project {project_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error retrieving slides: {str(e)}")


@router.patch("/{project_id}/slides/{slide_id}")
async def save_slide_selection(project_id: str, slide_id: str, request: SlideSelectionRequest):
    """Save user slide selection"""
    from app.core.logger import setup_logger
    logger = setup_logger(__name__)
    
    try:
        logger.info(f"Saving slide selection for project {project_id}, slide {slide_id}")
        selected_variant_id = request.selected_variant_id
        if not selected_variant_id:
            raise HTTPException(status_code=400, detail="selected_variant_id is required")
        
        # Validate that the slide directory exists
        slide_dir = Path("data") / "projects" / project_id / "slides" / slide_id
        if not slide_dir.exists():
            logger.warning(f"Slide directory not found: {slide_dir}")
            raise HTTPException(status_code=404, detail=f"Slide {slide_id} not found")
        
        # Save the selection to a file
        selection_file = slide_dir / "selection.json"
        
        with open(selection_file, "w", encoding="utf-8") as f:
            json.dump({
                "slide_id": slide_id,
                "selected_variant_id": selected_variant_id,
                "updated_at": datetime.utcnow().isoformat()
            }, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Successfully saved selection for slide {slide_id}")
        return {
            "message": f"Selection saved for slide {slide_id}",
            "slide_id": slide_id,
            "selected_variant_id": selected_variant_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving slide selection: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error saving slide selection: {str(e)}")
