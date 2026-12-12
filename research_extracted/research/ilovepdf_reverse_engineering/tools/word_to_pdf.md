# Tool Specification: Word to PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Word to PDF
- **Internal Backend Identifier:** `tool: "officepdf"`, `subtool: "wordpdf"`
- **Purpose:** Converts Microsoft Word files (`.doc`, `.docx`) into standardized, non-editable PDF documents with high graphical and typographical fidelity.
- **Input Formats:** `.doc`, `.docx`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 15 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Word document (`.doc` or `.docx`). |
| `output_filename` | `string` | No | `"{filename}"` | Desired output PDF filename. |

---

## 3. Validation Rules
1. Input file must match magic bytes: `PK\x03\x04` (DOCX) or `\xD0\xCF\x11\xE0` (DOC).
2. Size must not exceed 15 MB.
3. Zip bomb check for `.docx`: Expansion ratio must not exceed 100:1.

---

## 4. Processing Sequence & Algorithm
1. Save uploaded file into task input folder.
2. Prepare isolated user profile path to prevent LibreOffice concurrency race conditions:
   `/tmp/yashraj_tasks/{task_id}/libreoffice_profile/`
3. Execute headless LibreOffice:
   ```bash
   soffice --headless --convert-to pdf:writer_pdf_Export \
           -env:UserInstallation=file:///tmp/yashraj_tasks/{task_id}/libreoffice_profile \
           --outdir /tmp/yashraj_tasks/{task_id}/output /tmp/yashraj_tasks/{task_id}/input/document.docx
   ```
4. Subprocess execution timeout is capped at 60 seconds.
5. Verify output PDF exists and has non-zero size.
6. Clean up temporary LibreOffice profile.
7. Return file metadata.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/convert.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_office_stream
from app.workers.tasks_convert import word_to_pdf_task

router = APIRouter()

@router.post("/word-to-pdf")
async def word_to_pdf_endpoint(
    file: UploadFile = File(...),
    output_filename: Optional[str] = Form("{filename}")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / file.filename
    await save_upload_file(file, dest)
    validate_office_stream(dest)
    
    word_to_pdf_task.apply_async(
        args=[task_id, str(dest), output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_convert.py
import subprocess
import shutil
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_convert.word_to_pdf_task")
def word_to_pdf_task(self, task_id: str, input_path: str, out_name_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    profile_dir = Path(f"/tmp/yashraj_tasks/{task_id}/libreoffice_profile")
    profile_dir.mkdir(parents=True, exist_ok=True)
    
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}.pdf"
    expected_out = out_dir / f"{Path(input_path).stem}.pdf"
    
    self.update_state(state="PROGRESS", meta={"progress": 25})
    
    # Run LibreOffice with isolated profile
    cmd = [
        "soffice",
        "--headless",
        "--convert-to", "pdf:writer_pdf_Export",
        f"-env:UserInstallation=file://{profile_dir}",
        "--outdir", str(out_dir),
        str(input_path)
    ]
    
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    if proc.returncode != 0 or not expected_out.exists():
        raise RuntimeError(f"LibreOffice conversion failed: {proc.stderr.decode()}")
        
    final_path = out_dir / out_name
    if expected_out != final_path:
        expected_out.rename(final_path)
        
    # Clean up profile
    shutil.rmtree(profile_dir, ignore_errors=True)
    
    return {
        "status": "TaskSuccess",
        "output_path": str(final_path),
        "download_filename": out_name,
        "filesize": final_path.stat().st_size,
        "output_filenumber": 1,
        "timer": round(time.time() - start, 3)
    }
```

---

## 6. Test Cases & Edge Cases
- **TC-01 (Modern DOCX):** 10-page Word document with tables and header graphics renders with identical page count.
- **TC-02 (Legacy DOC):** 97-2003 binary `.doc` converts smoothly.
- **TC-03 (Missing System Fonts):** Custom Windows font falls back cleanly to metric-compatible Liberation/DejaVu font without crashing.
