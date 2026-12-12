# Tool Specification: Edit PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Edit PDF
- **Internal Backend Identifier:** `tool: "editpdf"`, `subtool: "editpdf"`
- **Purpose:** Burns user-defined canvas annotations (custom text boxes, vector shapes, imported PNG/JPEG image stamps, and freehand polyline drawings) permanently into existing PDF pages.
- **Input Formats:** `.pdf` + JSON array of annotation elements.
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 100 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `elements` | `string` (JSON) | Yes | `[]` | Serialized JSON array of canvas elements. |
| `output_filename` | `string` | No | `"{filename}_edited"` | Base output filename. |

### Annotation Element JSON Schema:
```json
[
  {
    "type": "text",
    "page": 1,
    "x": 100.0,
    "y": 250.0,
    "text": "Reviewed and Approved",
    "fontSize": 16,
    "fontFamily": "helv",
    "color": "#FF0000",
    "opacity": 1.0
  },
  {
    "type": "shape",
    "page": 1,
    "shape": "rectangle",
    "x": 50,
    "y": 100,
    "width": 200,
    "height": 100,
    "strokeColor": "#0000FF",
    "strokeWidth": 2,
    "fillColor": "#EEEEFF",
    "opacity": 0.6
  },
  {
    "type": "image",
    "page": 2,
    "x": 300,
    "y": 400,
    "width": 120,
    "height": 80,
    "image_base64": "data:image/png;base64,..."
  }
]
```

---

## 3. Validation Rules
1. Input file must be a valid PDF (`%PDF-`).
2. Element `page` index must be $\ge 1$ and $\le \text{total\_pages}$.
3. Coordinate transformation must respect bottom-left origin ($72\text{ pt/inch}$).

---

## 4. Processing Sequence & Algorithm
1. Open PDF with PyMuPDF: `doc = fitz.open(input_path)`.
2. Parse `elements` JSON payload.
3. Group elements by page index.
4. For each page:
   - Page dimensions: $W = \text{page.rect.width}$, $H = \text{page.rect.height}$.
   - Iterate elements:
     - **Text:** Convert web coordinates $(x, y)$ to PDF coordinates $(x, H - y - \text{font\_size})$.
       `page.insert_text(point, text, fontsize=size, fontname="helv", color=rgb, fill_opacity=opacity)`.
     - **Shape:** Create `shape = page.new_shape()`.
       If rectangle: `shape.draw_rect(fitz.Rect(x, H - y - h, x + w, H - y))`.
       Commit: `shape.finish(color=stroke_rgb, fill=fill_rgb, width=stroke_w); shape.commit()`.
     - **Image:** Decode base64 or read temporary stamp file.
       Insert: `page.insert_image(fitz.Rect(x, H - y - h, x + w, H - y), stream=img_bytes)`.
5. Save modified document: `doc.save(out_path, garbage=4, deflate=True)`.
6. Return download link.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/edit.py
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from typing import Optional
import uuid
import json
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_edit import edit_pdf_task

router = APIRouter()

@router.post("/edit")
async def edit_pdf_endpoint(
    file: UploadFile = File(...),
    elements: str = Form(...),
    output_filename: Optional[str] = Form("{filename}_edited")
):
    try:
        parsed_elements = json.loads(elements)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid elements JSON payload.")
        
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    edit_pdf_task.apply_async(
        args=[task_id, str(dest), parsed_elements, output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_edit.py
import fitz
import base64
from pathlib import Path
import time
from app.celery_app import celery_app

def hex_to_rgb(hex_str):
    hex_str = hex_str.lstrip("#")
    if len(hex_str) == 6:
        return tuple(int(hex_str[i:i+2], 16) / 255.0 for i in (0, 2, 4))
    return (0, 0, 0)

@celery_app.task(bind=True, name="app.workers.tasks_edit.edit_pdf_task")
def edit_pdf_task(self, task_id: str, input_path: str, elements: list, out_name_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_edited.pdf"
    out_path = out_dir / out_name
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    
    for el in elements:
        p_idx = el.get("page", 1) - 1
        if 0 <= p_idx < total_pages:
            page = doc[p_idx]
            H = page.rect.height
            el_type = el.get("type")
            
            if el_type == "text":
                x = el.get("x", 0)
                y = el.get("y", 0)
                size = el.get("fontSize", 14)
                color = hex_to_rgb(el.get("color", "#000000"))
                # Coordinate inversion: top-left to bottom-left
                pt = fitz.Point(x, y + size)
                page.insert_text(pt, el.get("text", ""), fontsize=size, color=color, fontname="helv")
                
            elif el_type == "shape":
                x = el.get("x", 0)
                y = el.get("y", 0)
                w = el.get("width", 50)
                h = el.get("height", 50)
                rect = fitz.Rect(x, y, x + w, y + h)
                shape = page.new_shape()
                stroke_c = hex_to_rgb(el.get("strokeColor", "#000000"))
                fill_c = hex_to_rgb(el.get("fillColor", "#FFFFFF")) if el.get("fillColor") else None
                shape.draw_rect(rect)
                shape.finish(color=stroke_c, fill=fill_c, width=el.get("strokeWidth", 1))
                shape.commit()
                
            elif el_type == "image" and "image_base64" in el:
                header, b64data = el["image_base64"].split(",", 1) if "," in el["image_base64"] else ("", el["image_base64"])
                img_bytes = base64.b64decode(b64data)
                x = el.get("x", 0)
                y = el.get("y", 0)
                w = el.get("width", 100)
                h = el.get("height", 100)
                rect = fitz.Rect(x, y, x + w, y + h)
                page.insert_image(rect, stream=img_bytes)
                
    doc.save(str(out_path), garbage=4, deflate=True)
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
- **TC-01 (Text Stamping):** Text element inserted at $(50, 50)$ is visible and burned into page stream.
- **TC-02 (Vector Rectangle):** Semitransparent vector box overlays text without hiding underlying characters.
- **TC-03 (Signature Image Stamp):** PNG image with alpha transparency retains transparent background over PDF content.
