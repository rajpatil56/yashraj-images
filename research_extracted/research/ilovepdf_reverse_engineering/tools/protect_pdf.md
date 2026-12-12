# Tool Specification: Protect PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Protect PDF
- **Internal Backend Identifier:** `tool: "protect"`, `subtool: null`
- **Purpose:** Encrypts PDF documents with robust cryptographic algorithms (standard AES-256), configuring User access passwords and granular Owner permission flags.
- **Input Formats:** `.pdf`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** Up to 2 files.
- **Size Limits:** 100 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `password` | `string` | Yes | N/A | User password required to open document. |
| `owner_password` | `string` | No | `""` | Optional owner password for permission modification. |
| `allow_printing` | `bool` | No | `true` | Permit printing. |
| `allow_copying` | `bool` | No | `false` | Permit text/graphics extraction. |
| `output_filename` | `string` | No | `"{filename}_protected"` | Base output filename. |

---

## 3. Validation Rules
1. Input must be a valid PDF (`%PDF-`).
2. Password must not be empty. Recommended minimum 6 characters.

---

## 4. Processing Sequence & Algorithm
1. Open document with `pikepdf.Pdf.open(input_path)`.
2. Configure permissions:
   `perm = pikepdf.Permissions(accessibility=True, extract=allow_copying, print_highres=allow_printing)`.
3. Configure AES-256 standard encryption handler:
   ```python
   enc = pikepdf.Encryption(
       user=password,
       owner=owner_password or password,
       allow=perm,
       aes=True,
       R=6  # Revision 6 AES-256 standard
   )
   ```
4. Save encrypted PDF: `pdf.save(out_path, encryption=enc)`.
5. Return download metadata.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/security.py
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_security import protect_pdf_task

router = APIRouter()

@router.post("/protect")
async def protect_pdf_endpoint(
    file: UploadFile = File(...),
    password: str = Form(...),
    owner_password: Optional[str] = Form(""),
    allow_printing: Optional[bool] = Form(True),
    allow_copying: Optional[bool] = Form(False),
    output_filename: Optional[str] = Form("{filename}_protected")
):
    if not password:
        raise HTTPException(status_code=400, detail="Password is required.")
        
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    protect_pdf_task.apply_async(
        args=[task_id, str(dest), password, owner_password, allow_printing, allow_copying, output_filename, file.filename],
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

@celery_app.task(bind=True, name="app.workers.tasks_security.protect_pdf_task")
def protect_pdf_task(self, task_id: str, input_path: str, user_pwd: str, owner_pwd: str, print_ok: bool, copy_ok: bool, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_protected.pdf"
    out_path = out_dir / out_name
    
    pdf = pikepdf.Pdf.open(input_path)
    perm = pikepdf.Permissions(
        accessibility=True,
        extract=copy_ok,
        print_highres=print_ok,
        print_lowres=print_ok
    )
    
    encryption = pikepdf.Encryption(
        user=user_pwd,
        owner=owner_pwd or user_pwd,
        allow=perm,
        aes=True,
        R=6
    )
    
    pdf.save(str(out_path), encryption=encryption)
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
- **TC-01 (AES-256 Prompt):** Output document prompts for password upon opening in Acrobat, Chrome, and Edge.
- **TC-02 (Permission Flags):** Text copying is disabled when `allow_copying=False`.
- **TC-03 (Unicode Passwords):** Passwords containing UTF-8 characters (e.g. `Pässwørd!@2026`) are processed without character encoding errors.
