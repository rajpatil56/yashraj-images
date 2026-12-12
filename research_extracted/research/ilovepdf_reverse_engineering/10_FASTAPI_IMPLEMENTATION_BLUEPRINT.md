# 10 — FastAPI & Celery Implementation Blueprint

This document provides the foundational Python codebase blueprint for the Yashraj Images backend, featuring complete, production-ready **FastAPI** router structures, **Pydantic** validation schemas, **Celery** task definitions, and asynchronous task polling mechanisms.

---

## 1. Project Directory Layout

```
yashraj_backend/
├── app/
│   ├── main.py                    <- FastAPI application entrypoint and middleware
│   ├── config.py                  <- Environment settings (Redis, Storage paths, Timeouts)
│   ├── celery_app.py              <- Celery instance configuration and queue topology
│   ├── api/
│   │   ├── deps.py                <- Dependency injection (auth, rate limits, workspace)
│   │   └── v1/
│   │       ├── router.py          <- Aggregated API v1 router
│   │       ├── endpoints/
│   │       │   ├── tasks.py       <- Task status polling, task reset, task delete
│   │       │   ├── download.py    <- Binary file streaming and delivery
│   │       │   ├── organize.py    <- Merge, Split, Organize, Scan endpoints
│   │       │   ├── optimize.py    <- Compress, Repair, OCR endpoints
│   │       │   ├── convert.py     <- Office to PDF and PDF to Office / Image endpoints
│   │       │   ├── edit.py        <- Edit, Rotate, Watermark, Page Numbers, Crop, Redact
│   │       │   └── security.py    <- Unlock, Protect, Sign endpoints
│   ├── schemas/
│   │   ├── common.py              <- Standard responses, error envelopes
│   │   └── tools.py               <- Tool-specific Pydantic parameter schemas
│   ├── services/
│   │   ├── storage.py             <- Workspace directory management and file spooling
│   │   └── validators.py          <- Magic byte, MIME, and limit validation
│   └── workers/
│       ├── tasks_organize.py      <- Celery workers for Merge, Split, Organize
│       ├── tasks_optimize.py      <- Celery workers for Compress, Repair, OCR
│       ├── tasks_convert.py       <- Celery workers for LibreOffice / Image conversions
│       ├── tasks_edit.py          <- Celery workers for Edit, Redact, Watermark, etc.
│       └── tasks_security.py      <- Celery workers for Encrypt, Decrypt, Sign
└── requirements.txt
```

---

## 2. Core Application Setup (`app/main.py`)

```python
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.router import api_router
from app.schemas.common import ErrorResponse

app = FastAPI(
    title="Yashraj Images PDF Processing API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS configuration matching existing frontend origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global custom exception handler for clean RFC-7807 error envelopes
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            success=False,
            error_code="INTERNAL_PROCESSING_ERROR",
            message=str(exc)
        ).dict()
    )

app.include_router(api_router, prefix="/api/v1")
```

---

## 3. Celery & Redis Topology (`app/celery_app.py`)

```python
import os
from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "yashraj_pdf_workers",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=[
        "app.workers.tasks_organize",
        "app.workers.tasks_optimize",
        "app.workers.tasks_convert",
        "app.workers.tasks_edit",
        "app.workers.tasks_security",
    ]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    result_expires=7200,  # Retain task results in Redis for 2 hours
    worker_max_memory_per_child=500000,  # 500 MB memory ceiling to prevent leaks
    task_routes={
        "app.workers.tasks_organize.*": {"queue": "queue_fast"},
        "app.workers.tasks_edit.*": {"queue": "queue_fast"},
        "app.workers.tasks_security.*": {"queue": "queue_fast"},
        "app.workers.tasks_optimize.*": {"queue": "queue_heavy"},
        "app.workers.tasks_convert.*": {"queue": "queue_external"},
    }
)
```

---

## 4. Universal Task Polling & Download Router (`app/api/v1/endpoints/tasks.py`)

```python
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
from celery.result import AsyncResult
from app.celery_app import celery_app
from pathlib import Path
import json

router = APIRouter()

@router.get("/task/{task_id}")
async def get_task_status(task_id: str):
    """
    Poll the execution status of an asynchronous PDF processing job.
    Matches iLovePDF client polling logic.
    """
    res = AsyncResult(task_id, app=celery_app)
    
    if res.state == "PENDING":
        return {"status": "TaskProcessing", "progress": 0}
    elif res.state == "PROGRESS":
        return {"status": "TaskProcessing", "progress": res.info.get("progress", 50)}
    elif res.state == "SUCCESS":
        data = res.result
        return {
            "status": "TaskSuccess",
            "progress": 100,
            "download_filename": data.get("download_filename"),
            "filesize": data.get("filesize"),
            "output_filenumber": data.get("output_filenumber", 1),
            "timer": data.get("timer", 0.0)
        }
    elif res.state == "FAILURE":
        return {
            "status": "TaskError",
            "error_code": "PROCESSING_FAILED",
            "message": str(res.result)
        }
    
    return {"status": "TaskProcessing", "progress": 10}

@router.get("/download/{task_id}")
async def download_task_output(task_id: str):
    """
    Stream the processed file binary (.pdf or .zip) directly to the client.
    """
    res = AsyncResult(task_id, app=celery_app)
    if res.state != "SUCCESS":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Task not ready for download")
    
    file_path = Path(res.result.get("output_path"))
    download_filename = res.result.get("download_filename", "processed.pdf")
    
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Output file expired or missing")
    
    media_type = "application/pdf" if file_path.suffix.lower() == ".pdf" else "application/zip"
    
    return FileResponse(
        path=file_path,
        media_type=media_type,
        filename=download_filename,
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"}
    )
```

---

## 5. Sample Endpoint & Celery Task Worker: Merge PDF

### FastAPI Endpoint (`app/api/v1/endpoints/organize.py`)
```python
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status
from typing import List, Optional
import uuid
import time
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_organize import merge_pdf_task

router = APIRouter()

@router.post("/merge")
async def api_merge_pdf(
    files: List[UploadFile] = File(...),
    output_filename: Optional[str] = Form("ilovepdf_merged")
):
    if len(files) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least two PDF files are required for merging."
        )
    if len(files) > 25:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 25 files allowed for merging."
        )
    
    task_id = str(uuid.uuid4())
    workspace = create_task_workspace(task_id)
    saved_file_paths = []
    
    # Ingest and validate each file
    for idx, upload in enumerate(files):
        dest_path = workspace["input"] / f"input_{idx}.pdf"
        await save_upload_file(upload, dest_path)
        validate_pdf_stream(dest_path)  # Checks %PDF- magic bytes
        saved_file_paths.append(str(dest_path))
    
    # Enqueue background Celery task
    merge_pdf_task.apply_async(
        args=[task_id, saved_file_paths, output_filename],
        task_id=task_id
    )
    
    return {
        "success": True,
        "task_id": task_id,
        "status": "TaskProcessing",
        "file_count": len(files)
    }
```

### Celery Task Worker (`app/workers/tasks_organize.py`)
```python
import fitz  # PyMuPDF
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_organize.merge_pdf_task")
def merge_pdf_task(self, task_id: str, file_paths: list, output_filename: str):
    start_time = time.time()
    self.update_state(state="PROGRESS", meta={"progress": 10})
    
    workspace_out = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    workspace_out.mkdir(parents=True, exist_ok=True)
    clean_out_name = f"{output_filename}.pdf" if not output_filename.endswith(".pdf") else output_filename
    out_path = workspace_out / clean_out_name
    
    merged_doc = fitz.open()
    total_files = len(file_paths)
    
    for i, path in enumerate(file_paths):
        with fitz.open(path) as src_doc:
            if src_doc.is_encrypted:
                raise ValueError(f"File {Path(path).name} is encrypted and cannot be merged.")
            merged_doc.insert_pdf(src_doc)
        
        progress_pct = int(20 + (i + 1) / total_files * 70)
        self.update_state(state="PROGRESS", meta={"progress": progress_pct})
    
    # Save optimized output
    merged_doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    merged_doc.close()
    
    elapsed = round(time.time() - start_time, 3)
    file_size = out_path.stat().st_size
    
    return {
        "status": "TaskSuccess",
        "output_path": str(out_path),
        "download_filename": clean_out_name,
        "filesize": file_size,
        "output_filenumber": 1,
        "timer": elapsed
    }
```
