# Tool Specification: Repair PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Repair PDF
- **Internal Backend Identifier:** `tool: "repair"`, `subtool: null`
- **Purpose:** Reconstructs damaged, truncated, or syntactically corrupt PDF files, recovering intact object streams and rebuilding invalid cross-reference tables (`xref`).
- **Input Formats:** `.pdf` (even if unreadable by standard viewers).
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 100 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Damaged PDF file. |
| `output_filename` | `string` | No | `"{filename}_repaired"` | Base output filename. |

---

## 3. Validation Rules
1. Input file must contain at least partial PDF object tokens (`obj ... endobj`).
2. Maximum file size: 100 MB.

---

## 4. Processing Sequence & Algorithm
1. Ingest damaged file into task input directory.
2. Primary Repair via QPDF engine:
   - Invoke QPDF repair mode:
     ```bash
     qpdf --repair-file /tmp/yashraj_tasks/{task_id}/input/damaged.pdf \
          /tmp/yashraj_tasks/{task_id}/output/repaired.pdf
     ```
   - QPDF scans entire byte stream, ignores damaged xref offsets, reconstructs indirect object hierarchy, and rebuilds valid trailer dictionary.
3. Fallback Repair via PyMuPDF:
   - If QPDF returns fatal exit code:
     - Read raw bytes: `data = open(input_path, 'rb').read()`.
     - Open in salvage mode: `doc = fitz.open("pdf", data)`.
     - Save reconstructed document: `doc.save(out_path, garbage=4, clean=True)`.
4. Verify repaired file has $> 0$ readable pages.
5. Return download metadata.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/optimize.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.workers.tasks_optimize import repair_pdf_task

router = APIRouter()

@router.post("/repair")
async def repair_pdf_endpoint(
    file: UploadFile = File(...),
    output_filename: Optional[str] = Form("{filename}_repaired")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    
    repair_pdf_task.apply_async(
        args=[task_id, str(dest), output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_optimize.py
import subprocess
import fitz
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_optimize.repair_pdf_task")
def repair_pdf_task(self, task_id: str, input_path: str, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_repaired.pdf"
    out_path = out_dir / out_name
    
    self.update_state(state="PROGRESS", meta={"progress": 20})
    
    # Try QPDF repair first
    cmd = ["qpdf", "--repair-file", str(input_path), str(out_path)]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    
    # If QPDF failed or did not create file, fallback to PyMuPDF salvage
    if proc.returncode != 0 or not out_path.exists():
        try:
            with open(input_path, "rb") as f:
                raw_bytes = f.read()
            doc = fitz.open("pdf", raw_bytes)
            doc.save(str(out_path), garbage=4, clean=True)
            doc.close()
        except Exception as e:
            raise RuntimeError(f"PDF repair failed: Document is beyond recovery. Details: {e}")
            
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
- **TC-01 (Broken Xref):** PDF with corrupted cross-reference table recovered cleanly; all pages visible.
- **TC-02 (Truncated File):** PDF missing last 1000 bytes repaired; all pages up to truncation point salvaged.
- **TC-03 (Total Garbage Bytes):** Random non-PDF binary file returns clean unprocessable entity error.
