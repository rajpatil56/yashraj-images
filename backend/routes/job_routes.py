import uuid
import json
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, UploadFile, File, Form, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from backend.config import TEMP_DIR, REDIS_URL, ALLOWED_EXTENSIONS
from backend.utils.file_manager import create_job_directory, save_upload_file, safe_filename
from backend.workers.job_store import register_job, get_job, set_job_failed
from backend.workers.in_process_worker import submit_in_process_job
from backend.tasks import process_job_celery
from backend.celery_app import get_queue_for_task

router = APIRouter(prefix="/api/jobs", tags=["Background Jobs"])


def _can_use_celery() -> bool:
    """Check if Redis connection is live for Celery dispatch."""
    try:
        import redis
        client = redis.Redis.from_url(REDIS_URL, socket_connect_timeout=0.5)
        return client.ping()
    except Exception:
        return False


@router.post("/create")
async def create_job(
    request: Request,
    task_type: str = Form(...),
    file: Optional[UploadFile] = File(None),
    files: Optional[List[UploadFile]] = File(None),
):
    """Enqueue a long-running PDF task and return tracking Job ID."""
    job_id = uuid.uuid4().hex
    job_dir = create_job_directory(job_id)

    # Collect uploaded files
    uploaded_files: List[UploadFile] = []
    if file:
        uploaded_files.append(file)
    if files:
        uploaded_files.extend(files)

    if not uploaded_files:
        raise HTTPException(status_code=400, detail="No document or image file uploaded.")

    # Save files to isolated job directory with extension validation
    saved_paths = []
    original_names = []
    for idx, uf in enumerate(uploaded_files):
        fname = safe_filename(uf.filename or f"upload_{idx}.pdf")
        ext = Path(fname).suffix.lower()
        if ext and ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file format '{ext}'. Allowed extensions: PDF, DOCX, PPTX, XLSX, JPG, PNG."
            )
        dest = job_dir / f"input_{idx}_{fname}"
        await save_upload_file(uf, dest)
        saved_paths.append(str(dest))
        original_names.append(fname)

    # Extract all additional form parameters
    form_data = await request.form()
    params = {}
    for key, val in form_data.items():
        if key not in ("task_type", "file", "files"):
            params[key] = val

    # Register in job store
    register_job(job_id, task_type)

    # Dispatch: Try Celery first with dedicated queue, fallback seamlessly to in-process worker
    use_celery = _can_use_celery()
    if use_celery:
        try:
            target_queue = get_queue_for_task(task_type)
            process_job_celery.apply_async(
                kwargs={
                    "task_type": task_type,
                    "file_paths": saved_paths,
                    "original_filenames": original_names,
                    "params": params,
                    "job_id": job_id
                },
                queue=target_queue
            )
        except Exception:
            # Fallback if queuing fails
            submit_in_process_job(
                task_type=task_type,
                file_paths=saved_paths,
                original_filenames=original_names,
                params=params,
                job_id=job_id
            )
    else:
        submit_in_process_job(
            task_type=task_type,
            file_paths=saved_paths,
            original_filenames=original_names,
            params=params,
            job_id=job_id
        )

    return {
        "status": "queued",
        "job_id": job_id,
        "task_type": task_type,
        "message": "Task queued for processing."
    }


@router.get("/{job_id}/status")
async def get_job_status(job_id: str):
    """Retrieve progress and completion status of a job."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    
    return {
        "job_id": job["job_id"],
        "task_type": job["task_type"],
        "status": job["status"],
        "progress": job["progress"],
        "output_filename": job["output_filename"],
        "error": job["error"],
        "meta": job["meta"],
        "download_url": f"/api/jobs/{job_id}/download" if job["status"] == "completed" else None
    }


@router.get("/{job_id}/download")
async def download_job_result(job_id: str):
    """Stream completed job artifact."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    if job["status"] != "completed" or not job["result_path"]:
        raise HTTPException(status_code=400, detail=f"Job is not completed yet (current status: {job['status']})")

    file_path = Path(job["result_path"])
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Processed file expired or not found.")

    meta = job.get("meta", {})
    headers = {
        "Content-Disposition": f'attachment; filename="{job["output_filename"]}"'
    }
    if "originalSize" in meta:
        headers["x-original-size"] = str(meta["originalSize"])
    if "compressedSize" in meta:
        headers["x-compressed-size"] = str(meta["compressedSize"])
    if "savingsPct" in meta:
        headers["x-savings-percent"] = str(meta["savingsPct"])

    return FileResponse(
        path=str(file_path),
        media_type=job.get("mime_type", "application/pdf"),
        filename=job["output_filename"],
        headers=headers
    )
