#!/usr/bin/env python3
"""
Cleanup script for removing expired projects and their associated data.
This script is designed to be called by the Redis queue for automated cleanup.
"""
import os
import shutil
from pathlib import Path

from app.core.config import Config
from app.core.logger import setup_logger
from app.core.opensearch_client import opensearch_client


logger = setup_logger(__name__)


def cleanup_project_data(project_id: str) -> bool:
    """
    Remove project data from filesystem and OpenSearch.
    
    Args:
        project_id: ID of the project to clean up
        
    Returns:
        True if cleanup was successful, False otherwise
    """
    success = True
    
    try:
        # Remove project directory from filesystem
        project_path = Path("data") / "projects" / project_id
        if project_path.exists():
            shutil.rmtree(project_path)
            logger.info(f"Removed project directory: {project_path}")
        else:
            logger.warning(f"Project directory not found: {project_path}")
        
        # Remove related records from OpenSearch
        # Delete all documents related to this project from all relevant indices
        indices_to_clean = ["chunks", "tables"]
        
        for index in indices_to_clean:
            try:
                # Create a query to delete all documents with the matching project_id
                query = {
                    "query": {
                        "term": {
                            "project_id": project_id
                        }
                    }
                }
                
                # Use OpenSearch's delete_by_query to remove all matching documents
                result = opensearch_client.get_client().delete_by_query(
                    index=index,
                    body=query
                )
                
                deleted_count = result.get('deleted', 0)
                logger.info(f"Removed {deleted_count} documents from {index} for project {project_id}")
                
            except Exception as e:
                logger.error(f"Error removing documents from {index} for project {project_id}: {str(e)}")
                success = False
        
        # Also try to remove from other possible indices if they exist
        # This may include charts, figures, etc. if they have separate indices
        other_indices = ["slides", "figures"]  # Add other indices as needed
        for index in other_indices:
            try:
                # Check if index exists before attempting to delete from it
                if opensearch_client.get_client().indices.exists(index=index):
                    query = {
                        "query": {
                            "term": {
                                "project_id": project_id
                            }
                        }
                    }
                    
                    result = opensearch_client.get_client().delete_by_query(
                        index=index,
                        body=query
                    )
                    
                    deleted_count = result.get('deleted', 0)
                    if deleted_count > 0:
                        logger.info(f"Removed {deleted_count} documents from {index} for project {project_id}")
                        
            except Exception as e:
                logger.error(f"Error removing documents from {index} for project {project_id}: {str(e)}")
                # Don't set success to False for optional indices
    
    except Exception as e:
        logger.error(f"Error during project cleanup for {project_id}: {str(e)}")
        success = False
    
    return success


def main():
    """Main function for direct script execution (for testing purposes)"""
    import sys
    
    if len(sys.argv) != 2:
        print("Usage: python cleanup.py <project_id>")
        sys.exit(1)
    
    project_id = sys.argv[1]
    logger.info(f"Starting cleanup for project: {project_id}")
    
    success = cleanup_project_data(project_id)
    
    if success:
        logger.info(f"Cleanup completed successfully for project: {project_id}")
        sys.exit(0)
    else:
        logger.error(f"Cleanup failed for project: {project_id}")
        sys.exit(1)


if __name__ == "__main__":
    main()