import json
import zipfile
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

import aiofiles
from openpyxl import load_workbook
from pdfminer.high_level import extract_text as pdf_extract_text
from pdfminer.layout import LAParams
import mammoth
from lxml import etree

from rq import get_current_job

from app.core.config import Config
from app.core.logger import setup_logger
from app.core.opensearch_client import opensearch_client
from app.core.task_queue import task_queue
logger = setup_logger(__name__)

TASK_STATUS_TTL_SECONDS = 6 * 60 * 60  # keep task status for 6 hours


def update_task_status(task_id: str, status: str, stage: str, progress: float, message: str):
    """Update task status in Redis"""
    redis_conn = task_queue.get_redis_connection()
    
    status_data = {
        "task_id": task_id,
        "status": status,
        "stage": stage,
        "progress": progress,
        "message": message,
        "updated_at": datetime.utcnow().isoformat()
    }
    
    redis_conn.setex(f"task:{task_id}", TASK_STATUS_TTL_SECONDS, json.dumps(status_data))


def index_project_files(project_id: str) -> bool:
    """
    Main indexing task: parse files, extract content, chunk, embed, and index to OpenSearch
    job: RQ job object that contains the job ID
    """
    import asyncio

    job = get_current_job()
    task_id = job.id if job else f"manual-{project_id}"

    if job and not getattr(job, "meta", None):
        job.meta = {}

    if job:
        try:
            job.meta["message"] = f"Indexing project {project_id}"
            job.save_meta()
        except Exception:
            logger.debug("Unable to persist job meta for task %s", task_id)

    return asyncio.run(_index_project_files_async(project_id, task_id))


async def _index_project_files_async(project_id: str, task_id: str) -> bool:
    """
    Async implementation of indexing task
    """
    logger.info(f"Starting indexing for project {project_id} with task ID {task_id}")
    
    try:
        # Update project status to indexing
        await update_project_status(project_id, "indexing")
        
        update_task_status(task_id, "running", "initialization", 0.0, f"Starting indexing for project {project_id}")
        
        # Ensure required OpenSearch indices exist
        await ensure_opensearch_indices()
        
        update_task_status(task_id, "running", "reading_files", 0.1, "Reading uploaded files")
        
        # Get project uploads directory
        uploads_dir = Path("data") / "projects" / project_id / "uploads"
        logger.info(f"Checking uploads directory: {uploads_dir}")
        
        # Check if uploads directory exists
        if not uploads_dir.exists():
            logger.warning(f"No uploads directory found for project {project_id} at {uploads_dir}")
            update_task_status(task_id, "completed", "done", 1.0, "No files to index")
            await update_project_status(project_id, "completed", "No files to index")
            return True
        
        logger.info(f"Uploads directory exists: {uploads_dir.absolute()}")
        
        # Process all files in the uploads directory
        try:
            files = [f for f in uploads_dir.iterdir() if f.is_file()]
        except Exception as e:
            logger.error(f"Error listing files in {uploads_dir}: {str(e)}")
            update_task_status(task_id, "failed", "error", 0.0, f"Error listing files: {str(e)}")
            await update_project_status(project_id, "failed", f"Error listing files: {str(e)}")
            return False
        total_files = len(files)
        logger.info(f"Found {total_files} files in uploads directory")
        
        if total_files == 0:
            logger.warning(f"No files found in uploads directory for project {project_id}")
            update_task_status(task_id, "completed", "done", 1.0, "No files to index")
            await update_project_status(project_id, "completed", "No files to index")
            return True
        
        for idx, file_path in enumerate(files):
            logger.info(f"Processing file {idx+1}/{total_files}: {file_path.name}")
            progress = 0.1 + (0.8 * (idx / total_files))  # Distribute 80% of progress to file processing
            update_task_status(task_id, "running", "processing_files", progress, f"Processing file {file_path.name}")
            
            await process_file(file_path, project_id, task_id)
        
        update_task_status(task_id, "running", "finalizing", 0.95, "Finalizing indexing")
        
        # Update project status to completed
        await update_project_status(project_id, "completed", "Indexing completed successfully")
        
        update_task_status(task_id, "completed", "done", 1.0, "Indexing completed successfully")
        
        logger.info(f"Indexing completed for project {project_id}")
        return True
        
    except Exception as e:
        logger.error(f"Error during indexing for project {project_id}: {str(e)}")
        await update_project_status(project_id, "failed", str(e))
        
        update_task_status(task_id, "failed", "error", 0.0, str(e))
        
        return False


async def ensure_opensearch_indices():
    """Ensure required OpenSearch indices exist"""
    # Define index mappings
    chunk_mapping = {
        "properties": {
            "project_id": {"type": "keyword"},
            "file_id": {"type": "keyword"},
            "chunk_id": {"type": "keyword"},
            "content": {"type": "text"},
            "type": {"type": "keyword"},
            "embedding": {
                "type": "knn_vector",
                "dimension": 384
            },
            "created_at": {"type": "date"}
        }
    }
    
    table_mapping = {
        "properties": {
            "project_id": {"type": "keyword"},
            "file_id": {"type": "keyword"},
            "sheet_name": {"type": "keyword"},
            "chunk_id": {"type": "keyword"},
            "content": {"type": "text"},
            "type": {"type": "keyword"},
            "embedding": {
                "type": "knn_vector",
                "dimension": 384
            },
            "created_at": {"type": "date"}
        }
    }
    
    try:
        # Create indices if they don't exist
        opensearch_client.create_index("chunks", mappings=chunk_mapping)
        opensearch_client.create_index("tables", mappings=table_mapping)
        # For now, we're not storing figures separately but could add a figures index later
        logger.info("OpenSearch indices ensured")
    except Exception as e:
        logger.error(f"Error ensuring OpenSearch indices: {str(e)}")
        raise


async def update_project_status(project_id: str, status: str, message: str = ""):
    """Update project status in meta.json"""
    meta_path = Path("data") / "projects" / project_id / "meta.json"
    
    if not meta_path.exists():
        logger.error(f"Meta file not found for project {project_id}")
        return
    
    async with aiofiles.open(meta_path, "r", encoding="utf-8") as f:
        content = await f.read()
        project_data = json.loads(content)
    
    project_data["status"] = status
    project_data["last_indexed"] = datetime.utcnow().isoformat()
    if message:
        project_data["indexing_message"] = message
    
    # Clear current_task_id if indexing is completed or failed
    if status in ["completed", "failed"]:
        project_data["current_task_id"] = None
    
    async with aiofiles.open(meta_path, "w", encoding="utf-8") as f:
        await f.write(json.dumps(project_data, ensure_ascii=False, default=str))


async def process_file(file_path: Path, project_id: str, task_id: str = None):
    """Process a single file based on its extension"""
    extension = file_path.suffix.lower()
    
    if extension == ".pdf":
        await process_pdf(file_path, project_id, task_id)
    elif extension == ".docx":
        await process_docx(file_path, project_id, task_id)
    elif extension == ".xlsx":
        await process_xlsx(file_path, project_id, task_id)
    elif extension == ".pptx":
        await process_pptx(file_path, project_id, task_id)
    else:
        logger.warning(f"Unsupported file type: {extension} for {file_path.name}")


async def process_pdf(file_path: Path, project_id: str, task_id: str = None):
    """Process PDF file - extract text, tables, images"""
    try:
        if task_id:
            update_task_status(task_id, "running", "processing_pdf", 0.2, f"Processing PDF: {file_path.name}")
        
        # Extract text from PDF
        text = pdf_extract_text(str(file_path), laparams=LAParams())
        
        # Chunk the text
        chunks = chunk_text(text)
        total_chunks = len(chunks)
        
        # Index each chunk to OpenSearch
        for i, chunk in enumerate(chunks):
            if task_id and total_chunks > 0:
                # Update progress periodically
                if i % max(1, total_chunks // 10) == 0:  # Update every 10% of chunks
                    progress = 0.2 + (0.6 * (i / total_chunks))  # Distribute 60% of remaining progress
                    update_task_status(task_id, "running", "processing_pdf", progress, 
                                     f"Processing PDF chunk {i+1}/{total_chunks}")
            
            chunk_doc = {
                "project_id": project_id,
                "file_id": file_path.name,
                "chunk_id": f"{file_path.stem}_chunk_{i}",
                "content": chunk,
                "type": "text",
                "created_at": datetime.utcnow().isoformat()
            }
            
            # Generate embedding
            embedding = generate_embedding(chunk)
            chunk_doc["embedding"] = embedding
            
            # Index to OpenSearch
            opensearch_client.insert_document("chunks", chunk_doc)
        
        logger.info(f"Successfully processed PDF: {file_path.name}")
        if task_id:
            update_task_status(task_id, "running", "processing_pdf", 0.8, f"Completed PDF: {file_path.name}")
    except Exception as e:
        logger.exception("Error processing PDF %s: %s", file_path.name, str(e))
        if task_id:
            update_task_status(task_id, "failed", "error", 0.0, f"Error processing PDF: {str(e)}")
        raise


async def process_docx(file_path: Path, project_id: str, task_id: str = None):
    """Process DOCX file - extract text, tables, images"""
    try:
        if task_id:
            update_task_status(task_id, "running", "processing_docx", 0.2, f"Processing DOCX: {file_path.name}")
        
        # Extract content from DOCX
        with open(file_path, "rb") as docx_file:
            result = mammoth.extract_raw_text(docx_file)
            text = result.value
        
        # Chunk the text
        chunks = chunk_text(text)
        total_chunks = len(chunks)
        
        # Index each chunk to OpenSearch
        for i, chunk in enumerate(chunks):
            if task_id and total_chunks > 0:
                # Update progress periodically
                if i % max(1, total_chunks // 10) == 0:  # Update every 10% of chunks
                    progress = 0.2 + (0.6 * (i / total_chunks))  # Distribute 60% of remaining progress
                    update_task_status(task_id, "running", "processing_docx", progress, 
                                     f"Processing DOCX chunk {i+1}/{total_chunks}")
            
            chunk_doc = {
                "project_id": project_id,
                "file_id": file_path.name,
                "chunk_id": f"{file_path.stem}_chunk_{i}",
                "content": chunk,
                "type": "text",
                "created_at": datetime.utcnow().isoformat()
            }
            
            # Generate embedding
            embedding = generate_embedding(chunk)
            chunk_doc["embedding"] = embedding
            
            # Index to OpenSearch
            opensearch_client.insert_document("chunks", chunk_doc)
        
        logger.info(f"Successfully processed DOCX: {file_path.name}")
        if task_id:
            update_task_status(task_id, "running", "processing_docx", 0.8, f"Completed DOCX: {file_path.name}")
    except Exception as e:
        logger.exception("Error processing DOCX %s: %s", file_path.name, str(e))
        if task_id:
            update_task_status(task_id, "failed", "error", 0.0, f"Error processing DOCX: {str(e)}")
        raise


async def process_xlsx(file_path: Path, project_id: str, task_id: str = None):
    """Process XLSX file - extract tables and text"""
    workbook = None
    try:
        if task_id:
            update_task_status(task_id, "running", "processing_xlsx", 0.2, f"Processing XLSX: {file_path.name}")
        
        # Load workbook
        workbook = load_workbook(file_path, read_only=True)
        sheet_names = workbook.sheetnames
        total_sheets = len(sheet_names)
        
        for idx, sheet_name in enumerate(sheet_names):
            if task_id and total_sheets > 0:
                sheet_progress = 0.2 + (0.6 * (idx / total_sheets))  # Distribute progress across sheets
                update_task_status(task_id, "running", "processing_xlsx", sheet_progress, 
                                 f"Processing sheet {idx+1}/{total_sheets}: {sheet_name}")
            
            worksheet = workbook[sheet_name]
            
            # Extract table data
            table_data = []
            for row in worksheet.iter_rows(values_only=True):
                table_data.append(list(row))
            
            # Convert table to text for indexing
            table_text = "\n".join([", ".join([str(cell) if cell else "" for cell in row]) for row in table_data if any(cell for cell in row)])
            
            # Chunk the table text
            chunks = chunk_text(table_text)
            total_chunks = len(chunks)
            
            # Index each chunk to OpenSearch
            for i, chunk in enumerate(chunks):
                chunk_doc = {
                    "project_id": project_id,
                    "file_id": file_path.name,
                    "sheet_name": sheet_name,
                    "chunk_id": f"{file_path.stem}_{sheet_name}_chunk_{i}",
                    "content": chunk,
                    "type": "table",
                    "created_at": datetime.utcnow().isoformat()
                }
                
                # Generate embedding
                embedding = generate_embedding(chunk)
                chunk_doc["embedding"] = embedding
                
                # Index to OpenSearch
                opensearch_client.insert_document("tables", chunk_doc)
        
        logger.info(f"Successfully processed XLSX: {file_path.name}")
        if task_id:
            update_task_status(task_id, "running", "processing_xlsx", 0.8, f"Completed XLSX: {file_path.name}")
    except Exception as e:
        logger.exception("Error processing XLSX %s: %s", file_path.name, str(e))
        if task_id:
            update_task_status(task_id, "failed", "error", 0.0, f"Error processing XLSX: {str(e)}")
        raise
    finally:
        if workbook:
            workbook.close()


async def process_pptx(file_path: Path, project_id: str, task_id: str = None):
    """Process PPTX file - extract text, tables, images"""
    try:
        if task_id:
            update_task_status(task_id, "running", "processing_pptx", 0.2, f"Processing PPTX: {file_path.name}")
        
        # Extract content from PPTX using zip and lxml
        with zipfile.ZipFile(file_path, 'r') as zip_file:
            # Get list of slides
            slide_files = [name for name in zip_file.namelist() if name.startswith('ppt/slides/slide')]
            total_slides = len(slide_files)
            
            for idx, slide_file in enumerate(slide_files):
                if task_id and total_slides > 0:
                    slide_progress = 0.2 + (0.6 * (idx / total_slides))  # Distribute progress across slides
                    update_task_status(task_id, "running", "processing_pptx", slide_progress, 
                                     f"Processing slide {idx+1}/{total_slides}: {slide_file}")
                
                with zip_file.open(slide_file) as slide:
                    tree = etree.parse(slide)
                    
                    # Extract text from slide
                    text_elements = tree.xpath('//a:t', namespaces={'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'})
                    slide_text = " ".join([elem.text for elem in text_elements if elem.text])
                    
                    if slide_text.strip():  # Only index if there's text
                        # Chunk the text
                        chunks = chunk_text(slide_text)
                        
                        # Index each chunk to OpenSearch
                        for i, chunk in enumerate(chunks):
                            chunk_doc = {
                                "project_id": project_id,
                                "file_id": file_path.name,
                                "slide_name": slide_file,
                                "chunk_id": f"{file_path.stem}_{slide_file}_chunk_{i}",
                                "content": chunk,
                                "type": "slide_text",
                                "created_at": datetime.utcnow().isoformat()
                            }
                            
                            # Generate embedding
                            embedding = generate_embedding(chunk)
                            chunk_doc["embedding"] = embedding
                            
                            # Index to OpenSearch
                            opensearch_client.insert_document("chunks", chunk_doc)
        
        logger.info(f"Successfully processed PPTX: {file_path.name}")
        if task_id:
            update_task_status(task_id, "running", "processing_pptx", 0.8, f"Completed PPTX: {file_path.name}")
    except Exception as e:
        logger.exception("Error processing PPTX %s: %s", file_path.name, str(e))
        if task_id:
            update_task_status(task_id, "failed", "error", 0.0, f"Error processing PPTX: {str(e)}")
        raise


def chunk_text(text: str, max_chunk_size: int = 1024) -> List[str]:
    """Split text into chunks of max_chunk_size characters"""
    if not text:
        return []
    
    chunks = []
    start = 0
    
    while start < len(text):
        end = start + max_chunk_size
        
        # Try to break at sentence or word boundary if possible
        if end < len(text):
            # Look for a good breaking point
            for break_point in [". ", "! ", "? ", "; ", " ", "\n"]:
                last_break = text.rfind(break_point, start, end)
                if last_break != -1 and last_break > start:
                    end = last_break + len(break_point)
                    break
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        start = end
    
    return chunks


def generate_embedding(text: str) -> List[float]:
    """
    Generate embedding for text. 
    This is a placeholder - in real implementation you would use:
    - Local embedding model (sentence-transformers)
    - Hugging Face API
    - OpenAI or other LLM API
    """
    # For now, returning a mock embedding of size 384 (typical for many embedding models)
    # In a real implementation, you would call an actual embedding service
    # Example with Hugging Face API:
    # import requests
    # headers = {"Authorization": f"Bearer {Config.HF_API_KEY}"}
    # data = {"inputs": text, "options": {"wait_for_model": True}}
    # response = requests.post(Config.HF_EMBEDDING_API_URL, headers=headers, json=data)
    # return response.json()[0]  # Assuming the API returns embeddings in this format
    
    # For demonstration purposes, we'll create a simple hash-based embedding
    # In reality, you would use a real embedding model
    import hashlib
    # Create a deterministic pseudo-embedding based on the text content
    hash_obj = hashlib.md5(text.encode('utf-8'))
    hex_dig = hash_obj.hexdigest()
    
    # Convert hex digest to a list of floats (simple approach for demo)
    embedding = []
    for i in range(0, len(hex_dig), 2):
        hex_pair = hex_dig[i:i+2]
        num = int(hex_pair, 16) / 255.0  # Normalize to 0-1
        embedding.append(num)
    
    # Pad or truncate to a fixed size (384 is common for many embedding models)
    while len(embedding) < 384:
        embedding.append(0.0)
    
    return embedding[:384]