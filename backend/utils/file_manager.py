import os
import re
import time
import shutil
import uuid
from pathlib import Path
from typing import Union
from fastapi import UploadFile
from backend.config import TEMP_DIR, MAX_FILE_SIZE_BYTES
from backend.utils.exceptions import FileTooLargeError

def safe_filename(original: str) -> str:
    """Sanitize and return a safe filename preserving reasonable characters."""
    if not original:
        return f"file_{uuid.uuid4().hex[:8]}.pdf"
    
    # Strip directory components
    name = Path(original).name
    # Replace unsafe characters with underscore
    name = re.sub(r'[^a-zA-Z0-9_\-\. ]', '_', name)
    # Strip leading/trailing spaces or dots
    name = name.strip(' .')
    if not name:
        name = f"document_{uuid.uuid4().hex[:8]}.pdf"
    return name

def create_job_directory(job_id: str = None) -> Path:
    """Create an isolated workspace directory for a job."""
    if not job_id:
        job_id = uuid.uuid4().hex
    job_dir = TEMP_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    return job_dir

async def save_upload_file(upload_file: UploadFile, dest_path: Path) -> int:
    """Save an incoming UploadFile to dest_path while tracking file size."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    total_size = 0
    chunk_size = 1024 * 1024  # 1MB chunks

    with open(dest_path, "wb") as buffer:
        while True:
            chunk = await upload_file.read(chunk_size)
            if not chunk:
                break
            total_size += len(chunk)
            if total_size > MAX_FILE_SIZE_BYTES:
                buffer.close()
                if dest_path.exists():
                    dest_path.unlink()
                raise FileTooLargeError(
                    f"File exceeds maximum allowed limit of {MAX_FILE_SIZE_BYTES // (1024 * 1024)}MB"
                )
            buffer.write(chunk)
    
    await upload_file.seek(0)
    return total_size

def save_bytes_to_temp(data: bytes, filename: str = None, job_id: str = None) -> Path:
    """Save a byte array to a temporary file."""
    if len(data) > MAX_FILE_SIZE_BYTES:
        raise FileTooLargeError("Generated or provided content exceeds maximum file size.")
    job_dir = create_job_directory(job_id)
    if not filename:
        filename = f"file_{uuid.uuid4().hex[:8]}.pdf"
    safe_name = safe_filename(filename)
    dest_path = job_dir / safe_name
    with open(dest_path, "wb") as f:
        f.write(data)
    return dest_path

def cleanup_path(path: Union[str, Path]):
    """Safely delete a file or directory tree."""
    try:
        p = Path(path)
        if p.is_file() or p.is_symlink():
            p.unlink(missing_ok=True)
        elif p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
    except Exception:
        pass

def cleanup_old_files(max_age_seconds: int = 7200):
    """Remove temporary files and directories older than max_age_seconds."""
    now = time.time()
    try:
        for item in TEMP_DIR.iterdir():
            try:
                mtime = item.stat().st_mtime
                if now - mtime > max_age_seconds:
                    cleanup_path(item)
            except Exception:
                continue
    except Exception:
        pass
