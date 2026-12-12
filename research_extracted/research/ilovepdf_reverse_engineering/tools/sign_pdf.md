# Tool Specification: Sign PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Sign PDF
- **Internal Backend Identifier:** `tool: "sign"`, `subtool: "sign"`
- **Purpose:** Applies electronic signatures (visual handwritten stamps, typed initials, date stamps) or standards-compliant cryptographic digital signatures (PAdES / X.509 certificates).
- **Input Formats:** `.pdf`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** Up to 3 files.
- **Size Limits:** 50 MB aggregate.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF document. |
| `signature_image` | `UploadFile` | No | N/A | PNG/JPEG visual signature stamp. |
| `page` | `int` | No | `1` | 1-based target page number. |
| `x` | `float` | No | `100.0` | X coordinate in points. |
| `y` | `float` | No | `100.0` | Y coordinate in points. |
| `width` | `float` | No | `150.0` | Signature stamp width. |
| `height` | `float` | No | `60.0` | Signature stamp height. |
| `digital_cert` | `UploadFile` | No | N/A | Optional PKCS#12 (`.p12`/`.pfx`) certificate for cryptographic signing. |
| `cert_password` | `string` | No | N/A | Password for the cryptographic certificate. |

---

## 3. Validation Rules
1. Document must be a valid PDF (`%PDF-`).
2. Coordinate box must lie within the target page's MediaBox bounds.
3. Cryptographic mode requires valid X.509 certificate and correct password.

---

## 4. Processing Sequence & Algorithm
1. Open document with PyMuPDF.
2. **Visual Electronic Signature:**
   - Invert Y coordinate: $y_{\text{pdf}} = H_{\text{page}} - y_{\text{web}} - \text{height}$.
   - Construct rectangle: `rect = fitz.Rect(x, y_pdf, x + width, y_pdf + height)`.
   - Insert signature image: `page.insert_image(rect, stream=signature_bytes)`.
   - Save document.
3. **Cryptographic Digital Signature (PAdES):**
   - If digital certificate is provided:
     - Open document via `pyHanko`.
     - Load PKCS#12 key store using certificate password.
     - Prepare incremental update revision.
     - Inject signature field dictionary (`/Type /Sig`).
     - Calculate document byte range digest (SHA-256).
     - Sign digest with private key; embed CMS/PKCS#7 signature container.
4. Save signed PDF and return download response.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/security.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_security import sign_pdf_task

router = APIRouter()

@router.post("/sign")
async def sign_pdf_endpoint(
    file: UploadFile = File(...),
    signature_image: UploadFile = File(...),
    page: Optional[int] = Form(1),
    x: Optional[float] = Form(100.0),
    y: Optional[float] = Form(100.0),
    width: Optional[float] = Form(150.0),
    height: Optional[float] = Form(60.0),
    output_filename: Optional[str] = Form("{filename}_signed")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    doc_dest = ws["input"] / "input.pdf"
    sig_dest = ws["input"] / "signature.png"
    
    await save_upload_file(file, doc_dest)
    await save_upload_file(signature_image, sig_dest)
    validate_pdf_stream(doc_dest)
    
    sign_pdf_task.apply_async(
        args=[task_id, str(doc_dest), str(sig_dest), page, x, y, width, height, output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_security.py
import fitz
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_security.sign_pdf_task")
def sign_pdf_task(self, task_id: str, doc_path: str, sig_path: str, page_num: int, x: float, y: float, w: float, h: float, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_signed.pdf"
    out_path = out_dir / out_name
    
    doc = fitz.open(doc_path)
    total_pages = len(doc)
    p_idx = max(0, min(total_pages - 1, page_num - 1))
    page = doc[p_idx]
    
    # Coordinate transform: web canvas top-left to PDF bottom-left
    H = page.rect.height
    pdf_y = H - y - h
    rect = fitz.Rect(x, pdf_y, x + w, pdf_y + h)
    
    # Insert signature image
    page.insert_image(rect, filename=sig_path)
    doc.save(str(out_path), garbage=3, deflate=True)
    doc.close()
    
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
- **TC-01 (Visual Signature Stamp):** Signature image appears on page 1 at specified coordinates with transparent background.
- **TC-02 (Multi-page Signing):** Signature placed cleanly on page 5 of a 10-page document; other pages unaffected.
- **TC-03 (Digital Certificate):** Signed PDF opens in Adobe Reader showing valid cryptographic signature panel.
