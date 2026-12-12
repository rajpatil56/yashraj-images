# Tool Specification: JPG to PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** JPG to PDF
- **Internal Backend Identifier:** `tool: "imagepdf"`, `subtool: null`
- **Purpose:** Combines an ordered collection of raster images into a single standardized PDF document, supporting custom page orientations, margins, and paper formats.
- **Input Formats:** `.jpg`, `.jpeg`, `.png`, `.bmp`, `.tiff`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** Up to 20 files (free tier), up to 80 files (premium).
- **Size Limits:** 40 MB aggregate.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `files` | `List[UploadFile]` | Yes | N/A | Ordered image files. |
| `orientation` | `string` | No | `"portrait"` | Page orientation: `"portrait"`, `"landscape"`, or `"auto"`. |
| `pagesize` | `string` | No | `"A4"` | Dimensions: `"A4"`, `"fit"` (exact image size), or `"letter"`. |
| `margin` | `int` | No | `0` | Border margin in points: `0` (none), `20` (small), `40` (large). |
| `merge_after` | `bool` | No | `true` | Combine all images into one PDF (`true`) or generate separate PDFs (`false`). |
| `output_filename` | `string` | No | `"{filename}"` | Base output filename. |

---

## 3. Validation Rules
1. Every file must match recognized image magic bytes (JPEG `FF D8 FF`, PNG `89 50 4E 47`, etc.).
2. Maximum file count: 20 images. Aggregate size: 40 MB.

---

## 4. Processing Sequence & Algorithm
1. Save images into task workspace.
2. Instantiate new PDF document: `pdf = fitz.open()`.
3. Standard dimensions (in points):
   - A4: $595.28 \times 841.89$ pt.
   - Letter: $612.0 \times 792.0$ pt.
4. For each image in specified order:
   - Read image metadata via Pillow (`PIL.Image.open`): width $W_{\text{img}}$, height $H_{\text{img}}$, EXIF orientation.
   - Correct EXIF rotation if present (`ImageOps.exif_transpose`).
   - Determine page dimensions:
     - If `pagesize == 'fit'`: $W_{\text{page}} = W_{\text{img}}$, $H_{\text{page}} = H_{\text{img}}$.
     - If `pagesize == 'A4'`:
       - If `orientation == 'auto'`: Choose landscape if $W_{\text{img}} > H_{\text{img}}$, else portrait.
       - Set $W_{\text{page}}, H_{\text{page}}$ accordingly.
   - Calculate scaled image box within available margins:
     $$W_{\text{avail}} = W_{\text{page}} - 2 \times \text{margin}, \quad H_{\text{avail}} = H_{\text{page}} - 2 \times \text{margin}$$
     $$s = \min(W_{\text{avail}} / W_{\text{img}}, H_{\text{avail}} / H_{\text{img}})$$
     $$\text{rect} = \text{fitz.Rect}(x_{\text{offset}}, y_{\text{offset}}, x_{\text{offset}} + s \cdot W_{\text{img}}, y_{\text{offset}} + s \cdot H_{\text{img}})$$
   - Insert page into PDF: `page = pdf.new_page(width=W_page, height=H_page)`.
   - Draw image: `page.insert_image(rect, filename=img_path)`.
5. Save PDF: `pdf.save(out_path, deflate=True)`.
6. Return download metadata.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/convert.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import List, Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_image_stream
from app.workers.tasks_convert import jpg_to_pdf_task

router = APIRouter()

@router.post("/jpg-to-pdf")
async def jpg_to_pdf_endpoint(
    files: List[UploadFile] = File(...),
    orientation: Optional[str] = Form("portrait"),
    pagesize: Optional[str] = Form("A4"),
    margin: Optional[int] = Form(0),
    merge_after: Optional[bool] = Form(True),
    output_filename: Optional[str] = Form("{filename}")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    paths = []
    
    for idx, f in enumerate(files):
        dest = ws["input"] / f"img_{idx}_{f.filename}"
        await save_upload_file(f, dest)
        validate_image_stream(dest)
        paths.append(str(dest))
        
    jpg_to_pdf_task.apply_async(
        args=[task_id, paths, orientation, pagesize, margin, merge_after, output_filename, files[0].filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_convert.py
import fitz
from PIL import Image, ImageOps
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_convert.jpg_to_pdf_task")
def jpg_to_pdf_task(self, task_id: str, paths: list, orientation: str, pagesize: str, margin: int, merge_after: bool, out_template: str, first_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(first_fname).stem
    out_name = f"{base_stem}.pdf"
    out_path = out_dir / out_name
    
    A4_W, A4_H = 595.28, 841.89
    doc = fitz.open()
    total = len(paths)
    
    for idx, p in enumerate(paths):
        with Image.open(p) as raw_img:
            img = ImageOps.exif_transpose(raw_img)
            i_w, i_h = img.size
            
        if pagesize == "fit":
            pw, ph = i_w * 72.0 / 96.0, i_h * 72.0 / 96.0
        else:
            is_landscape = (orientation == "landscape") or (orientation == "auto" and i_w > i_h)
            pw, ph = (A4_H, A4_W) if is_landscape else (A4_W, A4_H)
            
        avail_w = pw - (2 * margin)
        avail_h = ph - (2 * margin)
        scale = min(avail_w / i_w, avail_h / i_h)
        disp_w = i_w * scale
        disp_h = i_h * scale
        x0 = margin + (avail_w - disp_w) / 2.0
        y0 = margin + (avail_h - disp_h) / 2.0
        rect = fitz.Rect(x0, y0, x0 + disp_w, y0 + disp_h)
        
        page = doc.new_page(width=pw, height=ph)
        page.insert_image(rect, filename=p)
        self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / total * 80)})
        
    doc.save(str(out_path), deflate=True)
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
- **TC-01 (Portrait & Landscape Mix):** Auto-orientation chooses correct orientation per photo.
- **TC-02 (Margin Options):** Margin of 20 points renders uniform white border around each image.
- **TC-03 (EXIF Transposition):** Smartphone photos taken in portrait orientation render upright without inversion.
