import json
import time
import logging
from typing import Dict, Any, Optional
from pathlib import Path

from backend.config import REDIS_URL

logger = logging.getLogger("job_store")
logger.setLevel(logging.INFO)

_redis_client = None
_redis_available = None
_local_jobs: Dict[str, Dict[str, Any]] = {}
JOB_TTL_SECONDS = 86400  # 24 hours retention for job metadata


def _get_redis():
    """Lazily initialize and return Redis client for shared job state."""
    global _redis_client, _redis_available
    if _redis_available is False:
        return None
    if _redis_client is None:
        try:
            import redis
            client = redis.Redis.from_url(
                REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=0.8,
                socket_timeout=1.5
            )
            client.ping()
            _redis_client = client
            _redis_available = True
            logger.info(f"Connected to Redis shared job store at {REDIS_URL}")
        except Exception as e:
            _redis_available = False
            _redis_client = None
            logger.info(f"Redis unavailable ({e}), using in-process job store.")
    return _redis_client


def register_job(job_id: str, task_type: str) -> Dict[str, Any]:
    """Register a new job in the shared store."""
    job = {
        "job_id": job_id,
        "task_type": task_type,
        "status": "queued",
        "progress": 0,
        "result_path": None,
        "output_filename": None,
        "mime_type": "application/pdf",
        "error": None,
        "created_at": time.time(),
        "updated_at": time.time(),
        "meta": {}
    }
    r = _get_redis()
    if r:
        try:
            r.set(f"imagelover:job:{job_id}", json.dumps(job), ex=JOB_TTL_SECONDS)
        except Exception as e:
            logger.warning(f"Redis write error: {e}")
    _local_jobs[job_id] = job
    return job


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve job metadata from shared Redis or local memory fallback."""
    r = _get_redis()
    if r:
        try:
            val = r.get(f"imagelover:job:{job_id}")
            if val:
                return json.loads(val)
        except Exception as e:
            logger.warning(f"Redis read error: {e}")
    return _local_jobs.get(job_id)


def update_job_progress(job_id: str, progress: int, status: str = "processing"):
    """Update job progress percentage and status string."""
    job = get_job(job_id)
    if not job:
        job = {
            "job_id": job_id,
            "task_type": "unknown",
            "created_at": time.time()
        }
    job["progress"] = progress
    job["status"] = status
    job["updated_at"] = time.time()
    r = _get_redis()
    if r:
        try:
            r.set(f"imagelover:job:{job_id}", json.dumps(job), ex=JOB_TTL_SECONDS)
        except Exception as e:
            logger.warning(f"Redis write error: {e}")
    _local_jobs[job_id] = job


def set_job_completed(
    job_id: str,
    result_path: str,
    output_filename: str,
    mime_type: str = "application/pdf",
    meta: Optional[Dict[str, Any]] = None
):
    """Mark job as completed with the output artifact path and filename."""
    job = get_job(job_id) or {
        "job_id": job_id,
        "task_type": "unknown",
        "created_at": time.time()
    }
    job["status"] = "completed"
    job["progress"] = 100
    job["result_path"] = str(result_path)
    job["output_filename"] = output_filename
    job["mime_type"] = mime_type
    if meta:
        job["meta"] = meta
    job["updated_at"] = time.time()
    r = _get_redis()
    if r:
        try:
            r.set(f"imagelover:job:{job_id}", json.dumps(job), ex=JOB_TTL_SECONDS)
        except Exception as e:
            logger.warning(f"Redis write error: {e}")
    _local_jobs[job_id] = job


def set_job_failed(job_id: str, error_message: str):
    """Mark job as failed with specific error message."""
    job = get_job(job_id) or {
        "job_id": job_id,
        "task_type": "unknown",
        "created_at": time.time()
    }
    job["status"] = "failed"
    job["error"] = error_message
    job["updated_at"] = time.time()
    r = _get_redis()
    if r:
        try:
            r.set(f"imagelover:job:{job_id}", json.dumps(job), ex=JOB_TTL_SECONDS)
        except Exception as e:
            logger.warning(f"Redis write error: {e}")
    _local_jobs[job_id] = job
