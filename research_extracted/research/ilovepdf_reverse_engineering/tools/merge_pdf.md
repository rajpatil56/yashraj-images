# Tool Specification: Merge PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Merge PDF
- **Internal Backend Identifier:** `tool: "merge"`, `subtool: null`
- **Purpose:** Concatenates two or more distinct PDF documents into a single ordered PDF file while preserving document structure, outline trees (bookmarks), forms, and embedded graphics.
- **Input Formats:** `.pdf` (`application/pdf`)
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** Minimum 2 files, Maximum 25 files (free tier), Maximum 500 files (premium).
- **Size Limits:** 100 MB aggregate upload size.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `files` | `List[UploadFile]` | Yes | N/A | Ordered list of PDF file streams. |
| `output_filename` | `string` | No | `"ilovepdf_merged"` | Target base filename (without `.pdf` extension). |

---

## 3. Validation Rules
1. **Magic Bytes:** Every file must start with `%PDF-` within the first 1024 bytes.
2. **File Count:** $2 \le \text{count} \le 25$.
3. **Encryption:** Reject any document encrypted with an unknown User password (`PASSWORD_REQUIRED`).
4. **Aggregate Size:** Total payload size must not exceed 100 MB.

---

## 4. Processing Sequence & Algorithm
1. Ingest uploaded file streams into isolated task workspace: `/tmp/yashraj_tasks/{task_id}/input/input_{i}.pdf`.
2. Instantiate target PDF document via PyMuPDF: `target_doc = fitz.open()`.
3. Track running page count: `cumulative_pages = 0`.
4. For each document in client-specified order:
   - Open source document: `src_doc = fitz.open(path)`.
   - Validate encryption: `if src_doc.is_encrypted: raise EncryptedPdfError()`.
   - Insert all pages: `target_doc.insert_pdf(src_doc)`.
   - Extract source Table of Contents / Bookmarks: `toc = src_doc.get_toc()`.
   - Offset bookmark destination page indices:
     $$\text{toc}[j][2] = \text{toc}[j][2] + \text{cumulative\_pages}$$
   - Append adjusted bookmarks to `merged_toc`.
   - Update `cumulative_pages += len(src_doc)`.
5. Apply merged Table of Contents: `target_doc.set_toc(merged_toc)`.
6. Save optimized document with garbage collection, object deduplication, and stream deflation:
   `target_doc.save(out_path, garbage=4, deflate=True, clean=True)`.
7. Return file metadata and download link.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/organize.py
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status
from typing import List, Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_organize import merge_pdf_task

router = APIRouter()

@router.post("/merge")
async def merge_pdf_endpoint(
    files: List[UploadFile] = File(...),
    output_filename: Optional[str] = Form("ilovepdf_merged")
):
    if len(files) < 2:
        raise HTTPException(status_code=400, detail="At least 2 files required.")
    if len(files) > 25:
        raise HTTPException(status_code=400, detail="Maximum 25 files exceeded.")
    
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    paths = []
    
    for idx, f in enumerate(files):
        dest = ws["input"] / f"doc_{idx}.pdf"
        await save_upload_file(f, dest)
        validate_pdf_stream(dest)
        paths.append(str(dest))
        
    merge_pdf_task.apply_async(args=[task_id, paths, output_filename], task_id=task_id)
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_organize.py
import fitz
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_organize.merge_pdf_task")
def merge_pdf_task(self, task_id: str, paths: list, output_filename: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_name = f"{output_filename}.pdf" if not output_filename.endswith(".pdf") else output_filename
    out_path = out_dir / out_name
    
    merged = fitz.open()
    merged_toc = []
    cum_pages = 0
    total = len(paths)
    
    for idx, p in enumerate(paths):
        with fitz.open(p) as src:
            if src.is_encrypted:
                raise ValueError(f"File {Path(p).name} is encrypted.")
            merged.insert_pdf(src)
            toc = src.get_toc()
            for item in toc:
                item[2] += cum_pages
                merged_toc.append(item)
            cum_pages += len(src)
        self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / total * 80)})
        
    merged.set_toc(merged_toc)
    merged.save(str(out_path), garbage=4, deflate=True, clean=True)
    merged.close()
    
    return {
        "status": "TaskSuccess",
        "output_path": str(out_path),
        "download_filename": out_name,
        "filesize": out_path.stat().st_size,
        "output_filenumber": 1,
        "timer": round(time.time() - start, 3)
    }
```

---

## 6. Test Cases & Edge Cases
- **TC-01 (Happy Path):** Merge three 5-page PDFs. Output contains exactly 15 pages; bookmark links jump to correct targets.
- **TC-02 (Encrypted File):** Input includes 1 encrypted file. Processing immediately fails with `PASSWORD_REQUIRED`.
- **TC-03 (Mixed Orientations):** Document A is Portrait; Document B is Landscape. Each page maintains its original orientation and dimensions.
- **TC-04 (Form Field Collisions):** Form fields with identical names are renamed to prevent value overwriting.
