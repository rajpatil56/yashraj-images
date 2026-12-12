# Tool Specification: Organize PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Organize PDF
- **Internal Backend Identifier:** `tool: "organize"`, `subtool: "organize"`
- **Purpose:** Full visual page management interface allowing users to reorder, delete, rotate, and assemble pages across one or multiple PDF documents into a freshly constructed document.
- **Input Formats:** 1 to 5 `.pdf` files + layout instruction array.
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** Up to 5 files.
- **Size Limits:** 100 MB aggregate.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `files` | `List[UploadFile]` | Yes | N/A | One or more source PDF files. |
| `layout` | `string` (JSON) | Yes | N/A | Ordered array of page mapping objects. |
| `output_filename` | `string` | No | `"{filename}"` | Base output filename. |

### Layout Descriptor JSON Schema:
```json
[
  {"file": 0, "page": 3, "rotation": 0},
  {"file": 0, "page": 1, "rotation": 90},
  {"file": 1, "page": 2, "rotation": 180}
]
```

---

## 3. Validation Rules
1. Every input file must be a valid PDF.
2. Layout array must contain at least 1 valid page mapping.
3. Referenced `file` indices must be $< \text{len(files)}$.
4. Referenced `page` indices must be within source document boundaries.

---

## 4. Processing Sequence & Algorithm
1. Open all source documents in an indexed list: `docs = [fitz.open(p) for p in paths]`.
2. Instantiate new target document: `out_doc = fitz.open()`.
3. Iterate through `layout` array:
   - For item in `layout`:
     - Extract `file_idx = item["file"]`, `page_idx = item["page"] - 1`, `rot = item.get("rotation", 0)`.
     - Insert page into target document:
       `out_doc.insert_pdf(docs[file_idx], from_page=page_idx, to_page=page_idx)`.
     - Apply rotation to the newly inserted page:
       `target_page = out_doc[-1]`.
       `target_page.set_rotation((target_page.rotation + rot) % 360)`.
4. Close all source documents.
5. Save target document with garbage collection and stream deduplication:
   `out_doc.save(out_path, garbage=4, deflate=True)`.
6. Return download metadata.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/organize.py
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from typing import List, Optional
import uuid
import json
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_organize import organize_pdf_task

router = APIRouter()

@router.post("/organize")
async def organize_pdf_endpoint(
    files: List[UploadFile] = File(...),
    layout: str = Form(...),
    output_filename: Optional[str] = Form("{filename}")
):
    try:
        parsed_layout = json.loads(layout)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid layout JSON payload.")
        
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    paths = []
    
    for idx, f in enumerate(files):
        dest = ws["input"] / f"doc_{idx}.pdf"
        await save_upload_file(f, dest)
        validate_pdf_stream(dest)
        paths.append(str(dest))
        
    organize_pdf_task.apply_async(
        args=[task_id, paths, parsed_layout, output_filename, files[0].filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_organize.py
import fitz
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_organize.organize_pdf_task")
def organize_pdf_task(self, task_id: str, paths: list, layout: list, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_organized.pdf"
    out_path = out_dir / out_name
    
    src_docs = [fitz.open(p) for p in paths]
    out_doc = fitz.open()
    total_ops = len(layout)
    
    for idx, item in enumerate(layout):
        f_idx = item.get("file", 0)
        p_idx = item.get("page", 1) - 1
        rot = item.get("rotation", 0)
        
        if 0 <= f_idx < len(src_docs):
            src = src_docs[f_idx]
            if 0 <= p_idx < len(src):
                out_doc.insert_pdf(src, from_page=p_idx, to_page=p_idx)
                if rot != 0:
                    page = out_doc[-1]
                    page.set_rotation((page.rotation + rot) % 360)
                    
        self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / total_ops * 80)})
        
    for s in src_docs:
        s.close()
        
    out_doc.save(str(out_path), garbage=4, deflate=True)
    out_doc.close()
    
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
- **TC-01 (Page Deletion):** 5-page document with pages 2 and 4 removed results in a 3-page PDF.
- **TC-02 (Page Inversion):** 3-page document reversed to `[3, 2, 1]`.
- **TC-03 (Cross-Document Page Interleaving):** Interleaving odd pages from File 1 and even pages from File 2.
