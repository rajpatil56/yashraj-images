# Tool Specification: PDF to Word

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** PDF to Word
- **Internal Backend Identifier:** `tool: "pdfoffice"`, `subtool: "pdfword"`
- **Purpose:** Converts PDF documents into editable Microsoft Word documents (`.docx`), accurately reconstructing layout, columns, paragraphs, tables, and images.
- **Input Formats:** `.pdf`
- **Output Formats:** `.docx`
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 15 MB (free tier).

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `ocr` | `int` | No | `0` | `0` for standard digital parsing; `1` for OCR scanning mode. |
| `output_filename` | `string` | No | `"{filename}"` | Base output filename. |

---

## 3. Validation Rules
1. Input file must be a valid PDF (`%PDF-`).
2. Maximum file size: 15 MB. Max pages: 100 pages.
3. Must not be password encrypted (or password must be supplied).

---

## 4. Processing Sequence & Algorithm
1. Check document text density:
   - If total extracted text $< 50$ characters across entire document and `ocr == 0`: automatically flag warning or prompt for OCR mode.
2. Digital Reconstruction Mode (`ocr == 0`):
   - Instantiate `pdf2docx.Converter(input_path)`.
   - Parse blocks, lines, spans, fonts, and bounding boxes.
   - Group text runs into paragraphs with matched line height and margins.
   - Detect table bounding boxes using ruling lines (lattice); reconstruct native Word tables (`<w:tbl>`).
   - Extract inline and floating images; position inside Word OpenXML structure.
   - Serialize to `.docx`.
3. OCR Mode (`ocr == 1`):
   - Rasterize pages to 300 DPI images via PyMuPDF.
   - Run Tesseract OCR (`pytesseract.image_to_data`) to obtain word bounding boxes and text strings.
   - Build a fresh `.docx` using `python-docx`, grouping words into lines and paragraphs.
4. Save output file and return download link.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/convert.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_convert import pdf_to_word_task

router = APIRouter()

@router.post("/pdf-to-word")
async def pdf_to_word_endpoint(
    file: UploadFile = File(...),
    ocr: Optional[int] = Form(0),
    output_filename: Optional[str] = Form("{filename}")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    pdf_to_word_task.apply_async(
        args=[task_id, str(dest), ocr, output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_convert.py
from pdf2docx import Converter
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_convert.pdf_to_word_task")
def pdf_to_word_task(self, task_id: str, input_path: str, ocr: int, out_name_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}.docx"
    out_path = out_dir / out_name
    
    self.update_state(state="PROGRESS", meta={"progress": 20})
    
    cv = Converter(input_path)
    # Convert all pages
    cv.convert(str(out_path), start=0, end=None)
    cv.close()
    
    self.update_state(state="PROGRESS", meta={"progress": 95})
    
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
- **TC-01 (Multi-column Document):** 2-column newsletter converts with distinct columns rather than interleaved lines.
- **TC-02 (Data Table):** PDF table converts into native editable Word table.
- **TC-03 (Scanned Document):** Scanned PDF with OCR mode enabled produces editable Word text.
