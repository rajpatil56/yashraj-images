# Tool Specification: PDF to PowerPoint

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** PDF to PowerPoint
- **Internal Backend Identifier:** `tool: "pdfoffice"`, `subtool: "pdfpowerpoint"`
- **Purpose:** Converts PDF documents into editable Microsoft PowerPoint presentations (`.pptx`), transforming pages into individual slides with structured text frames, graphics, and background layouts.
- **Input Formats:** `.pdf`
- **Output Formats:** `.pptx`
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 15 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `ocr` | `int` | No | `0` | Standard digital text vs OCR scan. |
| `output_filename` | `string` | No | `"{filename}"` | Base output filename. |

---

## 3. Validation Rules
1. Input file must be a valid PDF (`%PDF-`).
2. Maximum file size: 15 MB. Max pages: 100 pages.
3. Password encryption must be resolved before conversion.

---

## 4. Processing Sequence & Algorithm
1. Open PDF document with PyMuPDF: `doc = fitz.open(input_path)`.
2. Inspect first page dimensions to determine aspect ratio:
   - If width / height $\approx 1.77$ (16:9 widescreen): set slide width $=13.333\text{ in}$, height $=7.5\text{ in}$.
   - If width / height $\approx 1.33$ (4:3 standard): set slide width $=10.0\text{ in}$, height $=7.5\text{ in}$.
3. Instantiate PowerPoint presentation using `python-pptx`: `prs = Presentation()`. Set slide dimensions.
4. For each page in PDF:
   - Add slide using blank layout: `slide = prs.slides.add_slide(prs.slide_layouts[6])`.
   - Render page background as high-resolution raster image or extract background shapes.
   - Extract text blocks with coordinates: `blocks = page.get_text("blocks")`.
   - For each block $(x_0, y_0, x_1, y_1, \text{text}, \dots)$:
     - Compute inches coordinates: $\text{left} = x_0 / 72.0$, $\text{top} = y_0 / 72.0$, $\text{width} = (x_1 - x_0) / 72.0$, $\text{height} = (y_1 - y_0) / 72.0$.
     - Add text box: `txBox = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))`.
     - Populate paragraphs and runs with matched font size and styling.
5. Save `.pptx` file and return download payload.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/convert.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_convert import pdf_to_powerpoint_task

router = APIRouter()

@router.post("/pdf-to-powerpoint")
async def pdf_to_powerpoint_endpoint(
    file: UploadFile = File(...),
    output_filename: Optional[str] = Form("{filename}")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    pdf_to_powerpoint_task.apply_async(
        args=[task_id, str(dest), output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_convert.py
import fitz
from pptx import Presentation
from pptx.util import Inches, Pt
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_convert.pdf_to_powerpoint_task")
def pdf_to_powerpoint_task(self, task_id: str, input_path: str, out_name_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}.pptx"
    out_path = out_dir / out_name
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    prs = Presentation()
    
    # Configure widescreen 16:9
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]
    
    for idx, page in enumerate(doc):
        slide = prs.slides.add_slide(blank_layout)
        p_w, p_h = page.rect.width, page.rect.height
        w_ratio = 13.333 / (p_w / 72.0)
        h_ratio = 7.5 / (p_h / 72.0)
        
        # Render background page image for graphics preservation
        pix = page.get_pixmap(dpi=150)
        bg_tmp = out_dir / f"bg_{idx}.png"
        pix.save(str(bg_tmp))
        slide.shapes.add_picture(str(bg_tmp), 0, 0, width=Inches(13.333), height=Inches(7.5))
        bg_tmp.unlink(missing_ok=True)
        
        # Extract text blocks
        blocks = page.get_text("blocks")
        for b in blocks:
            x0, y0, x1, y1, text = b[0], b[1], b[2], b[3], b[4]
            left = (x0 / 72.0) * w_ratio
            top = (y0 / 72.0) * h_ratio
            width = ((x1 - x0) / 72.0) * w_ratio
            height = ((y1 - y0) / 72.0) * h_ratio
            
            tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
            tf = tb.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = text.strip()
            p.font.size = Pt(14)
            
        self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / total_pages * 85)})
        
    prs.save(str(out_path))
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
- **TC-01 (16:9 Slides):** Widescreen PDF presentation converts to PPTX with exact slide dimensions.
- **TC-02 (Text Editing):** Text boxes on generated slides are directly editable in PowerPoint.
- **TC-03 (Embedded Graphics):** Slide background graphics are preserved behind editable text.
