# Tool Specification: Rotate PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Rotate PDF
- **Internal Backend Identifier:** `tool: "rotate"`, `subtool: null`
- **Purpose:** Permanently rotates PDF pages clockwise in increments of 90 degrees (90°, 180°, 270°), supporting global rotation or per-page custom angles.
- **Input Formats:** `.pdf`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** Up to 20 files.
- **Size Limits:** 100 MB aggregate.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `angle` | `int` | No | `90` | Global rotation angle: `90`, `180`, `270`. |
| `pages` | `string` (JSON) | No | `null` | Optional JSON map of per-page rotations (e.g. `{"1": 90, "3": 180}`). |
| `output_filename` | `string` | No | `"{filename}_rotated"`| Base output filename. |

---

## 3. Validation Rules
1. Input must be a valid PDF (`%PDF-`).
2. Rotation angles must be valid multiples of 90 degrees ($0, 90, 180, 270$).

---

## 4. Processing Sequence & Algorithm
1. Open document with PyMuPDF: `doc = fitz.open(input_path)`.
2. For each page in document:
   - Determine target rotation increment $\Delta\theta$ (from per-page map or global `angle`).
   - Read current rotation: $\theta_{\text{curr}} = \text{page.rotation}$.
   - Compute new rotation:
     $$\theta_{\text{new}} = (\theta_{\text{curr}} + \Delta\theta) \pmod{360}$$
   - Apply rotation: `page.set_rotation(theta_new)`.
3. In-Place Save: Modifies only dictionary keys without touching or re-encoding content streams:
   `doc.save(out_path)`.
4. Execution time: $< 20\text{ ms}$ for standard documents.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/edit.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
import json
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_edit import rotate_pdf_task

router = APIRouter()

@router.post("/rotate")
async def rotate_pdf_endpoint(
    file: UploadFile = File(...),
    angle: Optional[int] = Form(90),
    pages: Optional[str] = Form(None),
    output_filename: Optional[str] = Form("{filename}_rotated")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    page_map = json.loads(pages) if pages else None
    
    rotate_pdf_task.apply_async(
        args=[task_id, str(dest), angle, page_map, output_filename, file.filename],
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

@celery_app.task(bind=True, name="app.workers.tasks_edit.rotate_pdf_task")
def rotate_pdf_task(self, task_id: str, input_path: str, global_angle: int, page_map: dict, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_rotated.pdf"
    out_path = out_dir / out_name
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    
    for idx, page in enumerate(doc):
        # Check per-page override
        p_num_str = str(idx + 1)
        rot_inc = page_map.get(p_num_str, global_angle) if page_map else global_angle
        new_rot = (page.rotation + rot_inc) % 360
        page.set_rotation(new_rot)
        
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
- **TC-01 (Global 90°):** All pages rotated by +90 degrees.
- **TC-02 (Per-page Map):** Page 1 rotated 90°, Page 2 rotated 180°, Page 3 unchanged.
- **TC-03 (Cumulative Modulo 360):** Rotating a page already at 270° by +90° results in 0° cleanly.
