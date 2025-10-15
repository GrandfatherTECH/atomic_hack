#!/usr/bin/env python
"""
Script to check RQ worker status and queue information
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.core.task_queue import task_queue
from app.core.logger import setup_logger
from rq import Worker

logger = setup_logger(__name__)

def main():
    """Check worker and queue status"""
    try:
        redis_conn = task_queue.get_redis_connection()
        queue = task_queue.get_queue()
        
        logger.info("=" * 80)
        logger.info("RQ Queue Status Check")
        logger.info("=" * 80)
        
        # Check workers
        workers = Worker.all(connection=redis_conn)
        logger.info(f"Active workers: {len(workers)}")
        for worker in workers:
            logger.info(f"  - Worker {worker.name}: {worker.state}")
        
        # Check queue
        logger.info(f"\nQueue 'default' status:")
        logger.info(f"  - Jobs queued: {len(queue)}")
        logger.info(f"  - Jobs in queue: {queue.count}")
        
        # List jobs in queue
        jobs = queue.jobs
        if jobs:
            logger.info(f"\nJobs in queue:")
            for job in jobs:
                logger.info(f"  - Job {job.id}: {job.func_name} (status: {job.get_status()})")
        else:
            logger.info("  No jobs in queue")
        
        # Check failed jobs
        from rq.registry import FailedJobRegistry
        failed_registry = FailedJobRegistry(queue=queue)
        failed_jobs = failed_registry.get_job_ids()
        
        if failed_jobs:
            logger.info(f"\nFailed jobs: {len(failed_jobs)}")
            for job_id in failed_jobs[:10]:  # Show first 10
                job = queue.fetch_job(job_id)
                if job:
                    logger.info(f"  - Job {job_id}: {job.func_name}")
                    if job.exc_info:
                        logger.error(f"    Error: {job.exc_info}")
        
        logger.info("=" * 80)
        
    except Exception as e:
        logger.exception(f"Error checking status: {str(e)}")
        sys.exit(1)

if __name__ == '__main__':
    main()
