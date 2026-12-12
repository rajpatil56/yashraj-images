# Tool Specification: Page Numbers

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Page Numbers
- **Internal Backend Identifier:** `tool: "pagenumber"`, `subtool: null`
- **Purpose:** Injects standardized, dynamic page number text into PDF documents with configurable positioning, font typography, page ranges, cover page exclusion, and facing-page offsets.
- **Input Formats:** `.pdf`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** Up to 2 files.
- **Size Limits:** 100 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `text` | `string` | No | `"{n}"` | Template string (e.g. `"{n}"`, `"Page {n}"`, `"Page {n} of {p}"`). |
| `pages` | `string` | No | `"all"` | Target page ranges (e.g. `"all"`, `"2-end"`). |
| `starting_number` | `int` | No | `1` | Initial page number sequence counter. |
| `first_cover` | `bool` | No | `false` | If true, omits page number on cover page 1 and starts on page 2. |
| `facing_pages` | `bool` | No | `false` | If true, alternates left/right outer margins for booklet printing. |
| `vertical_position`| `string` | No | `"bottom"` | `"top"`, `"bottom"`. |
| `horizontal_position`| `string` | No | `"center"` | `"left"`, `"center"`, `"right"`. |
| `font_size` | `int` | No | `14` | Point size. |
| `font_color` | `string` | No | `"#000000"` | Hex color string. |
| `output_filename` | `string` | No | `"{filename}_pagenumber"`| Base output filename. |

---

## 3. Validation Rules
1. Input must be a valid PDF (`%PDF-`).
2. Starting number must be an integer $\ge 1$.

---

## 4. Processing Sequence & Algorithm
1. Open document with PyMuPDF: `doc = fitz.open(input_path)`. Determine total pages $P$.
2. For each page index $i \in [0, P-1]$:
   - If `first_cover == True` and $i == 0$: skip cover page.
   - Page counter: $n = i + \text{starting\_number} - (1 \text{ if first\_cover else } 0)$.
   - Render text string: `label = text.replace("{n}", str(n)).replace("{p}", str(P))`.
   - Determine coordinate anchor:
     - Vertical: Top ($y = 36$), Bottom ($y = H - 36$).
     - Horizontal: Left ($x = 36$), Center ($x = W/2$), Right ($x = W - 36$).
     - If `facing_pages == True`: Alternate between outer right on odd pages and outer left on even pages.
   - Insert text: `page.insert_text(point, label, fontsize=size, color=rgb, fontname="helv")`.
3. Save modified document with garbage collection: `doc.save(out_path, deflate=True)`.
4. Return download response.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/edit.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_edit import page_numbers_task

router = APIRouter()

@router.post("/page-numbers")
async def page_numbers_endpoint(
    file: UploadFile = File(...),
    text: Optional[str] = Form("Page {n} of {p}"),
    pages: Optional[str] = Form("all"),
    starting_number: Optional[int] = Form(1),
    first_cover: Optional[bool] = Form(False),
    facing_pages: Optional[bool] = Form(False),
    vertical_position: Optional[str] = Form("bottom"),
    horizontal_position: Optional[str] = Form("center"),
    font_size: Optional[int] = Form(12),
    font_color: Optional[str] = Form("#000000"),
    output_filename: Optional[str] = Form("{filename}_pagenumber")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    page_numbers_task.apply_async(
        args=[task_id, str(dest), text, pages, starting_number, first_cover, facing_pages, vertical_position, horizontal_position, font_size, font_color, output_filename, file.filename],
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

@celery_app.task(bind=True, name="app.workers.tasks_edit.page_numbers_task")
def page_numbers_task(self, task_id: str, input_path: str, text_template: str, pages_str: str, start_num: int, first_cover: bool, facing: bool, v_pos: str, h_pos: str, font_size: int, font_color: str, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_pagenumber.pdf"
    out_path = out_dir / out_name
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    rgb = hex_to_rgb(font_color)
    
    for idx, page in enumerate(doc):
        if first_cover and idx == 0:
            continue
            
        cur_num = idx + start_num - (1 if first_cover else 0)
        label = text_template.replace("{n}", str(cur_num)).replace("{p}", str(total_pages))
        
        W, H = page.rect.width, page.rect.height
        y = 36 if v_pos == "top" else (H - 36)
        
        # Determine X alignment
        if facing:
            x = (W - 54) if (idx % 2 == 0) else 54
        else:
            if h_pos == "left":
                x = 54
            elif h_pos == "right":
                x = W - 54 - (len(label) * font_size * 0.5)
            else:
                x = (W / 2.0) - (len(label) * font_size * 0.25)
                
        page.insert_text(fitz.Point(x, y), label, fontsize=font_size, color=rgb, fontname="helv")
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
- **TC-01 (Cover Page Exclusion):** 10-page document with `first_cover=True` numbers page 2 as `"1"` and leaves page 1 blank.
- **TC-02 (Total Page Count Macro):** String `"Page {n} of {p}"` correctly outputs `"Page 5 of 20"` on page 5.
- **TC-03 (Facing Pages Offset):** Even pages number left; odd pages number right.
