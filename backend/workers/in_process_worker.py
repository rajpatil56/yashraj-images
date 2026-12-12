import concurrent.futures
import logging
from typing import List, Dict, Any

from backend.tasks import execute_task_logic
from backend.workers.job_store import update_job_progress, set_job_failed

logger = logging.getLogger(__name__)

# Dedicated thread pool for async execution
_EXECUTOR = concurrent.futures.ThreadPoolExecutor(max_workers=4)


def submit_in_process_job(
    task_type: str,
    file_paths: List[str],
    original_filenames: List[str],
    params: Dict[str, Any],
    job_id: str
):
    """Run job asynchronously via ThreadPoolExecutor when Celery/Redis is inactive."""
    def run():
        try:
            update_job_progress(job_id, 5, "starting worker thread")
            execute_task_logic(
                task_type=task_type,
                file_paths=file_paths,
                original_filenames=original_filenames,
                params=params,
                job_id=job_id
            )
        except Exception as e:
            logger.exception(f"Background thread job {job_id} failed: {e}")
            set_job_failed(job_id, str(e))

    _EXECUTOR.submit(run)
