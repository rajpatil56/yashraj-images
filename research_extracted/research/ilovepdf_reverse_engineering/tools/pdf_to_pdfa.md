# Tool Specification: PDF to PDF/A

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** PDF to PDF/A
- **Internal Backend Identifier:** `tool: "pdfa"`, `subtool: null`
- **Purpose:** Converts standard PDF documents into ISO 19005 compliant archiving documents (PDF/A-1b, PDF/A-2b), embedding color profiles, subsetting all fonts, and removing forbidden interactive features.
- **Input Formats:** `.pdf`
- **Output Formats:** `.pdf` (PDF/A compliant)
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 100 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `conformance` | `string` | No | `"pdfa-2b"` | ISO conformance level: `"pdfa-1b"`, `"pdfa-2b"`, `"pdfa-2u"`, `"pdfa-3b"`. |
| `allow_pdfa_downgrade`| `int` | No | `1` | Fallback flag if strict compliance fails. |
| `output_filename` | `string` | No | `"{filename}_pdfa"` | Base output filename. |

---

## 3. Validation Rules
1. Input file must be a valid PDF (`%PDF-`).
2. Maximum file size: 100 MB.
3. Must not be encrypted with a password.

---

## 4. Processing Sequence & Algorithm
1. Save uploaded PDF into task workspace.
2. Ingest document via Ghostscript `pdfwrite` engine with PDF/A compatibility definition:
   ```bash
   gs -dPDFA=2 -dBATCH -dNOPAUSE -dNOOUTERSAVE \
      -sProcessColorModel=DeviceRGB \
      -sDEVICE=pdfwrite \
      -sPDFACompatibilityPolicy=1 \
      -sOutputFile=/tmp/yashraj_tasks/{task_id}/output/document_pdfa.pdf \
      /etc/ghostscript/PDFA_def.ps \
      /tmp/yashraj_tasks/{task_id}/input/document.pdf
   ```
3. Ghostscript performs standard compliance actions:
   - Embeds standard sRGB ICC color profile into OutputIntents dictionary.
   - Converts standard 14 PostScript font references to fully embedded TrueType/Type1 font subsets.
   - Purges JavaScript actions, audio/video multimedia streams, and encryption dictionaries.
   - Injects XMP metadata block containing `pdfaExtension`, `pdfaProperty`, and conformance level.
4. Linearize output PDF with `qpdf`.
5. Return download metadata.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/optimize.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_optimize import pdf_to_pdfa_task

router = APIRouter()

@router.post("/pdf-to-pdfa")
async def pdf_to_pdfa_endpoint(
    file: UploadFile = File(...),
    conformance: Optional[str] = Form("pdfa-2b"),
    output_filename: Optional[str] = Form("{filename}_pdfa")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    pdf_to_pdfa_task.apply_async(
        args=[task_id, str(dest), conformance, output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_optimize.py
import subprocess
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_optimize.pdf_to_pdfa_task")
def pdf_to_pdfa_task(self, task_id: str, input_path: str, conformance: str, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_pdfa.pdf"
    out_path = out_dir / out_name
    
    # Map conformance to GS flag
    pdfa_version = "2" if "2" in conformance else ("1" if "1" in conformance else "3")
    
    self.update_state(state="PROGRESS", meta={"progress": 25})
    
    cmd = [
        "gs",
        f"-dPDFA={pdfa_version}",
        "-dBATCH",
        "-dNOPAUSE",
        "-dNOOUTERSAVE",
        "-dSAFER",
        "-sProcessColorModel=DeviceRGB",
        "-sDEVICE=pdfwrite",
        "-sPDFACompatibilityPolicy=1",
        f"-sOutputFile={out_path}",
        str(input_path)
    ]
    
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
    if proc.returncode != 0 or not out_path.exists():
        raise RuntimeError(f"Ghostscript PDF/A conversion failed: {proc.stderr.decode()}")
        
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
- **TC-01 (Conformance Verification):** Converted document passes veraPDF conformance validation for PDF/A-2b.
- **TC-02 (Font Embedding):** Non-embedded Times New Roman font is converted to fully embedded font program.
- **TC-03 (JavaScript Stripping):** Interactive JavaScript alerts or form scripts are safely removed.
