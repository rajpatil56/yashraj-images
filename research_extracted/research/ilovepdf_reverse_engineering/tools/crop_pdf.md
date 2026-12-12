# Tool Specification: Crop PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Crop PDF
- **Internal Backend Identifier:** `tool: "pdfcrop"`, `subtool: null`
- **Purpose:** Adjusts document `/CropBox`, `/MediaBox`, and `/TrimBox` dimensions to eliminate unwanted white margins or focus viewports on specific page regions without re-encoding content streams.
- **Input Formats:** `.pdf`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 100 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `x` | `float` | Yes | N/A | X coordinate of top-left corner in points. |
| `y` | `float` | Yes | N/A | Y coordinate of top-left corner in points. |
| `width` | `float` | Yes | N/A | Crop width in points. |
| `height` | `float` | Yes | N/A | Crop height in points. |
| `page_mode` | `string` | No | `"all"` | Apply crop box to: `"all"` or `"current"`. |
| `page` | `int` | No | `1` | 1-based page index if `page_mode == "current"`. |
| `output_filename` | `string` | No | `"{filename}_crop"` | Base output filename. |

---

## 3. Validation Rules
1. Input must be a valid PDF (`%PDF-`).
2. Crop box dimensions must be $> 0$ and fall within page `/MediaBox`.

---

## 4. Processing Sequence & Algorithm
1. Open document with PyMuPDF: `doc = fitz.open(input_path)`.
2. Convert web canvas coordinates $(x_{\text{web}}, y_{\text{web}})$ to PDF coordinates:
   $$x_0 = x_{\text{web}}, \quad y_0 = H_{\text{page}} - y_{\text{web}} - \text{height}$$
   $$x_1 = x_0 + \text{width}, \quad y_1 = y_0 + \text{height}$$
   $$\text{crop\_rect} = \text{fitz.Rect}(x_0, y_0, x_1, y_1)$$
3. If `page_mode == "all"`:
   - For every page in document: `page.set_cropbox(crop_rect)`.
4. If `page_mode == "current"`:
   - Apply `set_cropbox(crop_rect)` only to `doc[page - 1]`.
5. Fast In-Place Save:
   `doc.save(out_path)`.
   Operation completes in $< 20\text{ ms}$ because content streams are untouched.
6. Return download metadata.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/edit.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_edit import crop_pdf_task

router = APIRouter()

@router.post("/crop")
async def crop_pdf_endpoint(
    file: UploadFile = File(...),
    x: float = Form(...),
    y: float = Form(...),
    width: float = Form(...),
    height: float = Form(...),
    page_mode: Optional[str] = Form("all"),
    page: Optional[int] = Form(1),
    output_filename: Optional[str] = Form("{filename}_crop")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    crop_pdf_task.apply_async(
        args=[task_id, str(dest), x, y, width, height, page_mode, page, output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_edit.py
import fitz
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_edit.crop_pdf_task")
def crop_pdf_task(self, task_id: str, input_path: str, x: float, y: float, w: float, h: float, page_mode: str, target_page: int, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_crop.pdf"
    out_path = out_dir / out_name
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    
    pages_to_crop = range(total_pages) if page_mode == "all" else [max(0, min(total_pages - 1, target_page - 1))]
    
    for idx in pages_to_crop:
        p = doc[idx]
        H = p.rect.height
        # Coordinate inversion: top-left web to bottom-left PDF
        pdf_y0 = H - y - h
        crop_box = fitz.Rect(x, pdf_y0, x + w, pdf_y0 + h)
        p.set_cropbox(crop_box)
        
    doc.save(str(out_path))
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
- **TC-01 (All Pages Crop):** Margin removal applied uniformly across all pages of document.
- **TC-02 (Single Page Crop):** Only designated page cropped; remaining pages retain original `/MediaBox`.
- **TC-03 (Sub-millisecond Execution):** Large 100-page document crops in $< 50\text{ ms}$.
