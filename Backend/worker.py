#!/usr/bin/env python
"""
RQ Worker launcher script
This script starts an RQ worker that processes tasks from the default queue
"""
import sys
import os
from pathlib import Path

# Add the app directory to the Python path
sys.path.insert(0, str(Path(__file__).parent))

from rq import Worker, Queue, Connection
from app.core.config import Config
from app.core.task_queue import task_queue
from app.core.logger import setup_logger

# Import task modules to ensure they are registered
from app.tasks import indexing, cleanup, export, slide_generation, analytics

logger = setup_logger(__name__)

def main():
    """Start the RQ worker"""
    try:
        # Ensure data directories exist
        logger.info("Initializing data directories...")
        Config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        Config.PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
        logger.info(f"Data directory: {Config.DATA_DIR}")
        logger.info(f"Projects directory: {Config.PROJECTS_DIR}")
        
        redis_conn = task_queue.get_redis_connection()
        
        logger.info("=" * 80)
        logger.info("Starting RQ worker...")
        logger.info(f"Connected to Redis: {redis_conn}")
        logger.info("Task modules imported: indexing, cleanup, export, slide_generation, analytics")
        logger.info("Available task functions:")
        logger.info(f"  - indexing.index_project_files")
        logger.info(f"  - cleanup.cleanup_project_data")
        logger.info(f"  - export.export_presentation_with_worker")
        logger.info(f"  - slide_generation.generate_presentation_slides")
        logger.info(f"  - analytics.generate_plots_from_structure")
        logger.info("=" * 80)
        
        # Listen to the default queue
        with Connection(redis_conn):
            worker = Worker(['default'], connection=redis_conn)
            logger.info("Worker started and listening on queue 'default'...")
            logger.info("Waiting for jobs...")
            worker.work(with_scheduler=True)
            
    except KeyboardInterrupt:
        logger.info("Worker stopped by user")
        sys.exit(0)
    except Exception as e:
        logger.exception(f"Error starting worker: {str(e)}")
        sys.exit(1)

if __name__ == '__main__':
    main()
