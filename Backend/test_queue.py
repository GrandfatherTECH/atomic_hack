#!/usr/bin/env python
"""
Test script to verify Redis queue and worker functionality
"""
import sys
import json
from pathlib import Path

# Add the app directory to the Python path
sys.path.insert(0, str(Path(__file__).parent))

from app.core.task_queue import task_queue
from app.core.logger import setup_logger
from app.core.config import Config
from app.tasks.indexing import index_project_files

logger = setup_logger(__name__)

def test_redis_connection():
    """Test Redis connection"""
    try:
        redis_conn = task_queue.get_redis_connection()
        redis_conn.ping()
        logger.info("✓ Successfully connected to Redis")
        return True
    except Exception as e:
        logger.error(f"✗ Failed to connect to Redis: {e}")
        return False


def test_enqueue_task(project_id: str):
    """Test enqueueing a task"""
    try:
        job = task_queue.enqueue_task(
            index_project_files,
            project_id,
            job_timeout='30m',
            result_ttl=0
        )
        logger.info(f"✓ Successfully enqueued task with job ID: {job.id}")
        logger.info(f"  Job status: {job.get_status()}")
        logger.info(f"  Job args: {job.args}")
        return job.id
    except Exception as e:
        logger.error(f"✗ Failed to enqueue task: {e}")
        return None


def check_queue_status():
    """Check queue status"""
    try:
        redis_conn = task_queue.get_redis_connection()
        from rq import Queue
        
        queue = Queue('default', connection=redis_conn)
        
        logger.info(f"Queue 'default' status:")
        logger.info(f"  Jobs in queue: {len(queue)}")
        logger.info(f"  Workers: {queue.count}")
        
        # List all jobs
        jobs = queue.jobs
        if jobs:
            logger.info(f"  Current jobs:")
            for job in jobs[:5]:  # Show first 5 jobs
                logger.info(f"    - {job.id}: {job.func_name} ({job.get_status()})")
        
        return True
    except Exception as e:
        logger.error(f"✗ Failed to check queue status: {e}")
        return False


def list_projects():
    """List all projects"""
    try:
        projects_dir = Config.PROJECTS_DIR
        if not projects_dir.exists():
            logger.warning("No projects directory found")
            return []
        
        projects = []
        for project_dir in projects_dir.iterdir():
            if project_dir.is_dir():
                meta_path = project_dir / "meta.json"
                if meta_path.exists():
                    with open(meta_path, 'r') as f:
                        meta = json.load(f)
                        projects.append({
                            'id': project_dir.name,
                            'name': meta.get('name', 'Unknown'),
                            'status': meta.get('status', 'unknown')
                        })
        
        if projects:
            logger.info(f"Found {len(projects)} projects:")
            for p in projects:
                logger.info(f"  - {p['id']}: {p['name']} (status: {p['status']})")
        else:
            logger.warning("No projects found")
        
        return projects
    except Exception as e:
        logger.error(f"Error listing projects: {e}")
        return []


def main():
    """Main test function"""
    logger.info("=" * 80)
    logger.info("REDIS QUEUE TEST")
    logger.info("=" * 80)
    
    # Test 1: Redis connection
    logger.info("\n1. Testing Redis connection...")
    if not test_redis_connection():
        return
    
    # Test 2: Check queue status
    logger.info("\n2. Checking queue status...")
    check_queue_status()
    
    # Test 3: List projects
    logger.info("\n3. Listing projects...")
    projects = list_projects()
    
    # Test 4: Enqueue a task if projects exist
    if projects:
        logger.info("\n4. Testing task enqueue...")
        project_id = projects[0]['id']
        logger.info(f"Enqueueing indexing task for project: {project_id}")
        job_id = test_enqueue_task(project_id)
        
        if job_id:
            logger.info("\n5. Re-checking queue status after enqueue...")
            check_queue_status()
    else:
        logger.warning("\n4. No projects found to test enqueueing")
    
    logger.info("\n" + "=" * 80)
    logger.info("TEST COMPLETED")
    logger.info("=" * 80)


if __name__ == '__main__':
    main()
