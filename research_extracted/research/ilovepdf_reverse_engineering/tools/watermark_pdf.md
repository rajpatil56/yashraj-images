# Tool Specification: Watermark PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Watermark PDF
- **Internal Backend Identifier:** `tool: "watermark"`, `subtool: null`
- **Purpose:** Applies customizable text or image stamps across document pages with fine control over opacity, rotation, 9-point grid positioning, margins, and layering (above/below text).
- **Input Formats:** `.pdf` (+ optional watermark image).
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** Up to 2 files.
- **Size Limits:** 100 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `mode` | `string` | No | `"text"` | Watermark type: `"text"` or `"image"`. |
| `text` | `string` | No | `"iLovePDF"` | Text string for text watermark. |
| `watermark_image` | `UploadFile` | No | N/A | Watermark image file if `mode == "image"`. |
| `pages` | `string` | No | `"all"` | Target pages (e.g. `"all"`, `"1-3,5"`). |
| `vertical_position`| `string` | No | `"bottom"` | `"top"`, `"center"`, `"bottom"`. |
| `horizontal_position`| `string` | No | `"center"` | `"left"`, `"center"`, `"right"`. |
| `rotation` | `int` | No | `0` | Rotation angle in degrees (`0`, `45`, `90`, `180`, `270`, `315`). |
| `transparency` | `int` | No | `100` | Opacity percentage ($10\%$ to $100\%$). |
| `layer` | `string` | No | `"above"` | Stamping layer: `"above"` (overlay) or `"below"` (underlay). |
| `font_size` | `int` | No | `14` | Font size for text mode. |
| `font_color` | `string` | No | `"#000000"` | Hex font color. |
| `mosaic` | `bool` | No | `false` | If true, repeats watermark across a 3x3 diagonal grid. |
| `output_filename` | `string` | No | `"{filename}_watermark"`| Base output filename. |

---

## 3. Validation Rules
1. Document must be a valid PDF (`%PDF-`).
2. Transparency must be an integer between 10 and 100.
3. Rotation must be a valid integer angle.

---

## 4. Processing Sequence & Algorithm
1. Open document with PyMuPDF: `doc = fitz.open(input_path)`.
2. Parse target page ranges (e.g. `"all"` or `"1-5"`).
3. Compute opacity value: $\alpha = \text{transparency} / 100.0$.
4. For each target page:
   - Calculate coordinate anchor $(x, y)$ from page width $W$ and height $H$ based on 9-point grid:
     - Horizontal: Left ($x = 50$), Center ($x = W/2$), Right ($x = W - 50$).
     - Vertical: Top ($y = 50$), Center ($y = H/2$), Bottom ($y = H - 50$).
   - If `mode == "text"`:
     - Set rotation angle and opacity.
     - If `mosaic == True`: Iterate 3 rows and 3 columns to draw repeating stamps.
     - If `mosaic == False`: Insert text at anchor point with rotation:
       `page.insert_text(point, text, fontsize=size, color=rgb, rotate=rotation, fill_opacity=alpha)`.
   - If `mode == "image"`:
     - Calculate image bounding box centered at anchor point.
     - Insert image stream into page with transparency.
5. Save document and return download response.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/edit.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_edit import watermark_pdf_task

router = APIRouter()

@router.post("/watermark")
async def watermark_pdf_endpoint(
    file: UploadFile = File(...),
    mode: Optional[str] = Form("text"),
    text: Optional[str] = Form("CONFIDENTIAL"),
    watermark_image: Optional[UploadFile] = File(None),
    pages: Optional[str] = Form("all"),
    vertical_position: Optional[str] = Form("center"),
    horizontal_position: Optional[str] = Form("center"),
    rotation: Optional[int] = Form(45),
    transparency: Optional[int] = Form(50),
    layer: Optional[str] = Form("above"),
    font_size: Optional[int] = Form(36),
    font_color: Optional[str] = Form("#FF0000"),
    mosaic: Optional[bool] = Form(False),
    output_filename: Optional[str] = Form("{filename}_watermark")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    img_dest = None
    if watermark_image:
        img_dest = str(ws["input"] / "wm_img.png")
        await save_upload_file(watermark_image, img_dest)
        
    watermark_pdf_task.apply_async(
        args=[task_id, str(dest), mode, text, img_dest, pages, vertical_position, horizontal_position, rotation, transparency, layer, font_size, font_color, mosaic, output_filename, file.filename],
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

def hex_to_rgb(hex_str):
    hex_str = hex_str.lstrip("#")
    if len(hex_str) == 6:
        return tuple(int(hex_str[i:i+2], 16) / 255.0 for i in (0, 2, 4))
    return (0, 0, 0)

@celery_app.task(bind=True, name="app.workers.tasks_edit.watermark_pdf_task")
def watermark_pdf_task(self, task_id: str, input_path: str, mode: str, text: str, img_path: str, pages_str: str, v_pos: str, h_pos: str, rotation: int, transparency: int, layer: str, font_size: int, font_color: str, mosaic: bool, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_watermark.pdf"
    out_path = out_dir / out_name
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    alpha = max(0.1, min(1.0, transparency / 100.0))
    rgb = hex_to_rgb(font_color)
    
    for idx, page in enumerate(doc):
        W, H = page.rect.width, page.rect.height
        
        # Grid positioning
        cx = W * 0.15 if h_pos == "left" else (W * 0.85 if h_pos == "right" else W * 0.5)
        cy = H * 0.15 if v_pos == "top" else (H * 0.85 if v_pos == "bottom" else H * 0.5)
        
        if mosaic:
            for rx in [0.2, 0.5, 0.8]:
                for ry in [0.2, 0.5, 0.8]:
                    pt = fitz.Point(W * rx, H * ry)
                    page.insert_text(pt, text, fontsize=font_size, color=rgb, rotate=rotation, fill_opacity=alpha, fontname="helv")
        else:
            if mode == "text":
                pt = fitz.Point(cx - (len(text) * font_size * 0.25), cy)
                page.insert_text(pt, text, fontsize=font_size, color=rgb, rotate=rotation, fill_opacity=alpha, fontname="helv")
            elif mode == "image" and img_path:
                w_img, h_img = 200, 100
                rect = fitz.Rect(cx - w_img/2, cy - h_img/2, cx + w_img/2, cy + h_img/2)
                page.insert_image(rect, filename=img_path)
                
        self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / total_pages * 80)})
        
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
- **TC-01 (Diagonal Text Watermark):** "CONFIDENTIAL" placed at 45° across center of all pages with 50% opacity.
- **TC-02 (Mosaic Grid):** Watermark text repeats across 3x3 matrix on each page.
- **TC-03 (Layering):** Watermark placed "below" text does not obscure dark text characters.
