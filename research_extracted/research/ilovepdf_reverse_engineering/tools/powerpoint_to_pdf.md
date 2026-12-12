# Tool Specification: PowerPoint to PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** PowerPoint to PDF
- **Internal Backend Identifier:** `tool: "officepdf"`, `subtool: "powerpointpdf"`
- **Purpose:** Converts PowerPoint slide decks (`.ppt`, `.pptx`) into high-resolution, paginated PDF documents.
- **Input Formats:** `.ppt`, `.pptx`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 15 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | PowerPoint presentation file. |
| `output_filename` | `string` | No | `"{filename}"` | Base output filename. |

---

## 3. Validation Rules
1. Must match magic bytes: `PK\x03\x04` containing `ppt/presentation.xml` (PPTX) or legacy compound binary (PPT).
2. Size must not exceed 15 MB.

---

## 4. Processing Sequence & Algorithm
1. Ingest uploaded `.pptx` / `.ppt` into isolated task workspace.
2. Initialize headless LibreOffice with isolated user profile directory:
   `-env:UserInstallation=file:///tmp/yashraj_tasks/{task_id}/libreoffice_profile`
3. Execute conversion command:
   ```bash
   soffice --headless --convert-to pdf:impress_pdf_Export \
           -env:UserInstallation=file:///tmp/yashraj_tasks/{task_id}/libreoffice_profile \
           --outdir /tmp/yashraj_tasks/{task_id}/output /tmp/yashraj_tasks/{task_id}/input/presentation.pptx
   ```
4. Verify output PDF exists.
5. Linearize generated PDF via `qpdf --linearize` for fast web viewing.
6. Clean up temporary profile and return result.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/convert.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_office_stream
from app.workers.tasks_convert import powerpoint_to_pdf_task

router = APIRouter()

@router.post("/powerpoint-to-pdf")
async def powerpoint_to_pdf_endpoint(
    file: UploadFile = File(...),
    output_filename: Optional[str] = Form("{filename}")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / file.filename
    await save_upload_file(file, dest)
    validate_office_stream(dest)
    
    powerpoint_to_pdf_task.apply_async(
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

@celery_app.task(bind=True, name="app.workers.tasks_convert.powerpoint_to_pdf_task")
def powerpoint_to_pdf_task(self, task_id: str, input_path: str, out_name_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    profile_dir = Path(f"/tmp/yashraj_tasks/{task_id}/libreoffice_profile")
    profile_dir.mkdir(parents=True, exist_ok=True)
    
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}.pdf"
    expected_out = out_dir / f"{Path(input_path).stem}.pdf"
    
    self.update_state(state="PROGRESS", meta={"progress": 20})
    
    cmd = [
        "soffice",
        "--headless",
        "--convert-to", "pdf:impress_pdf_Export",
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
- **TC-01 (16:9 Aspect Ratio):** Widescreen slides produce landscape PDF pages matching slide aspect ratio.
- **TC-02 (Slide Transitions / Animations):** Slide transition effects are stripped; final slide visual state is cleanly rendered.
- **TC-03 (Embedded Video / Audio):** Media shapes render as static preview poster frames without corruption.
