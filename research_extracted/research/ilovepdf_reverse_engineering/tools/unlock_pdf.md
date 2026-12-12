# Tool Specification: Unlock PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Unlock PDF
- **Internal Backend Identifier:** `tool: "unlock"`, `subtool: null`
- **Purpose:** Removes Owner permission restrictions (printing limits, copying limits, form editing blocks) without requiring a password, and decrypts User-password protected PDFs when the correct password is provided.
- **Input Formats:** `.pdf`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** Up to 2 files.
- **Size Limits:** 100 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Encrypted PDF file. |
| `password` | `string` | No | `""` | User decryption password (optional if only owner-restricted). |
| `output_filename` | `string` | No | `"{filename}_unlocked"` | Base output filename. |

---

## 3. Validation Rules
1. Input file must be a valid PDF (`%PDF-`).
2. If document requires User password and none is supplied, return `PASSWORD_REQUIRED` (401).
3. If password provided is invalid, return `INVALID_PASSWORD` (403).

---

## 4. Processing Sequence & Algorithm
1. Open document with `pikepdf.Pdf.open(input_path, password=password)`.
2. pikepdf verifies encryption:
   - If document has only an Owner Password, `pikepdf` automatically decrypts the document using an empty password.
   - If User password is required and matches, stream filters are decoded.
3. Save document using `pdf.save(out_path)`:
   - The `/Encrypt` dictionary is omitted from the PDF trailer.
   - All standard permission flags are restored to uninhibited defaults.
4. Verify output PDF opens without any credentials.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/security.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_security import unlock_pdf_task

router = APIRouter()

@router.post("/unlock")
async def unlock_pdf_endpoint(
    file: UploadFile = File(...),
    password: Optional[str] = Form(""),
    output_filename: Optional[str] = Form("{filename}_unlocked")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    unlock_pdf_task.apply_async(
        args=[task_id, str(dest), password, output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_security.py
import pikepdf
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_security.unlock_pdf_task")
def unlock_pdf_task(self, task_id: str, input_path: str, password: str, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_unlocked.pdf"
    out_path = out_dir / out_name
    
    try:
        pdf = pikepdf.Pdf.open(input_path, password=password or "")
    except pikepdf.PasswordError:
        raise ValueError("INVALID_PASSWORD")
        
    pdf.save(str(out_path))
    pdf.close()
    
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
- **TC-01 (Owner Restricted):** PDF with print/copy restrictions unlocked instantly without requiring password.
- **TC-02 (User Password Decryption):** Document protected with `"ClientSecret2026"` unlocks cleanly when password is provided.
- **TC-03 (Wrong Password):** Bad password returns `INVALID_PASSWORD` error code.
