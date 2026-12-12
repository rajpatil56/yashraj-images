# Tool Specification: OCR PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** OCR PDF
- **Internal Backend Identifier:** `tool: "pdfoffice"`, `subtool: "pdfocr"`
- **Purpose:** Converts scanned, image-only PDF documents into searchable, selectable documents by executing optical character recognition and injecting an invisible, aligned text layer over the underlying scan image.
- **Input Formats:** `.pdf`
- **Output Formats:** `.pdf` (Searchable PDF/A)
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 15 MB (max 50 pages).

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target scanned PDF document. |
| `languages` | `string` | No | `"eng"` | OCR languages (e.g. `"eng"`, `"eng+hin"`, `"eng+spa"`). |
| `deskew` | `bool` | No | `true` | Automatically detect and correct skewed pages. |
| `output_filename` | `string` | No | `"{filename}_ocr"` | Base output filename. |

---

## 3. Validation Rules
1. Input file must be a valid PDF (`%PDF-`).
2. Maximum file size: 15 MB. Max pages: 50 pages.
3. Specified languages must match installed Tesseract language packs (`tesseract --list-langs`).

---

## 4. Processing Sequence & Algorithm
1. Save uploaded file into task input directory.
2. Ingest document via OCRmyPDF pipeline:
   ```bash
   ocrmypdf -l eng+hin --deskew --clean --rotate-pages \
            --output-type pdfa \
            /tmp/yashraj_tasks/{task_id}/input/scanned.pdf \
            /tmp/yashraj_tasks/{task_id}/output/searchable.pdf
   ```
3. OCRmyPDF executes internal stages:
   - Page Raster Extraction: Decomposes scanned pages into uncompressed TIFF images.
   - Pre-processing: Deskews tilted pages (`--deskew`) and removes edge artifacts (`--clean`).
   - Tesseract Engine: Identifies text lines, words, baseline positions, and glyph shapes.
   - Text Injection: Injects invisible text glyphs (PDF text render mode 3) positioned directly over the corresponding scan image.
   - PDF/A Packaging: Subsets fonts and attaches valid XMP metadata.
4. Verify output PDF contains selectable text.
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
from app.workers.tasks_optimize import ocr_pdf_task

router = APIRouter()

@router.post("/ocr-pdf")
async def ocr_pdf_endpoint(
    file: UploadFile = File(...),
    languages: Optional[str] = Form("eng"),
    deskew: Optional[bool] = Form(True),
    output_filename: Optional[str] = Form("{filename}_ocr")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    ocr_pdf_task.apply_async(
        args=[task_id, str(dest), languages, deskew, output_filename, file.filename],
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

@celery_app.task(bind=True, name="app.workers.tasks_optimize.ocr_pdf_task")
def ocr_pdf_task(self, task_id: str, input_path: str, languages: str, deskew: bool, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_ocr.pdf"
    out_path = out_dir / out_name
    
    self.update_state(state="PROGRESS", meta={"progress": 20})
    
    cmd = [
        "ocrmypdf",
        "-l", languages,
        "--output-type", "pdfa",
        "--jobs", "2",
        "--skip-text"  # Do not re-OCR pages that already contain digital text
    ]
    if deskew:
        cmd.append("--deskew")
    cmd.extend([str(input_path), str(out_path)])
    
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
    if proc.returncode not in (0, 1) or not out_path.exists():
        raise RuntimeError(f"OCR processing failed: {proc.stderr.decode()}")
        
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
- **TC-01 (Image Only Invoice):** Scanned invoice converted into searchable PDF; text copy-paste works cleanly.
- **TC-02 (Mixed Content):** Document with 1 digital text page and 1 scanned page processes cleanly using `--skip-text`.
- **TC-03 (Deskew Correction):** Document scanned at a 5-degree tilt is automatically straightened.
