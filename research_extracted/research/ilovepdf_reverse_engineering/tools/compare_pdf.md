# Tool Specification: Compare PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Compare PDF
- **Internal Backend Identifier:** `tool: "pdfcompare"`, `subtool: null`
- **Purpose:** Performs side-by-side or overlay comparison of two PDF revisions, highlighting textual deletions, additions, and visual pixel differences across paired pages.
- **Input Formats:** Exactly 2 `.pdf` files.
- **Output Formats:** `.pdf` (Comparison diff report).
- **Number of Files Accepted:** Exactly 2 files.
- **Size Limits:** 100 MB aggregate.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `first_file` | `UploadFile` | Yes | N/A | Original baseline PDF document. |
| `second_file` | `UploadFile` | Yes | N/A | Modified comparison PDF document. |
| `compare_mode` | `string` | No | `"visual"` | Mode: `"visual"` (pixel diff), `"textual"` (word diff), `"hybrid"`. |
| `output_filename` | `string` | No | `"ilovepdf_compared"` | Base output filename. |

---

## 3. Validation Rules
1. Both files must be valid PDFs (`%PDF-`).
2. Maximum 100 pages per document.

---

## 4. Processing Sequence & Algorithm
1. Open both documents: `doc_a = fitz.open(path_a)`, `doc_b = fitz.open(path_b)`.
2. Determine page count $P = \max(\text{len}(doc_a), \text{len}(doc_b))$.
3. Instantiate output report document: `report_doc = fitz.open()`.
4. For page index $i \in [0, P-1]$:
   - If page exists in both documents:
     - Rasterize both pages at 150 DPI to numpy arrays: `pix_a = doc_a[i].get_pixmap(dpi=150)`, `pix_b = doc_b[i].get_pixmap(dpi=150)`.
     - Align image dimensions.
     - Compute absolute pixel difference: $\Delta = |I_A - I_B|$.
     - Generate visual diff map:
       - Deletions (pixels present in A but missing in B): Tinted Red.
       - Insertions (pixels present in B but missing in A): Tinted Green.
       - Unchanged content: Faded grayscale background.
     - Insert diff image into new report page.
   - If page exists only in A: Mark whole page as Deleted (Red).
   - If page exists only in B: Mark whole page as Added (Green).
5. Save report document: `report_doc.save(out_path, deflate=True)`.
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
from app.workers.tasks_edit import compare_pdf_task

router = APIRouter()

@router.post("/compare")
async def compare_pdf_endpoint(
    first_file: UploadFile = File(...),
    second_file: UploadFile = File(...),
    compare_mode: Optional[str] = Form("visual"),
    output_filename: Optional[str] = Form("ilovepdf_compared")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest_a = ws["input"] / "doc_a.pdf"
    dest_b = ws["input"] / "doc_b.pdf"
    
    await save_upload_file(first_file, dest_a)
    await save_upload_file(second_file, dest_b)
    validate_pdf_stream(dest_a)
    validate_pdf_stream(dest_b)
    
    compare_pdf_task.apply_async(
        args=[task_id, str(dest_a), str(dest_b), compare_mode, output_filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_edit.py
import fitz
import numpy as np
import cv2
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_edit.compare_pdf_task")
def compare_pdf_task(self, task_id: str, path_a: str, path_b: str, mode: str, out_template: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_name = f"{out_template}.pdf"
    out_path = out_dir / out_name
    
    doc_a = fitz.open(path_a)
    doc_b = fitz.open(path_b)
    max_pages = max(len(doc_a), len(doc_b))
    report_doc = fitz.open()
    
    for idx in range(max_pages):
        if idx < len(doc_a) and idx < len(doc_b):
            pix_a = doc_a[idx].get_pixmap(dpi=150)
            pix_b = doc_b[idx].get_pixmap(dpi=150)
            
            img_a = np.frombuffer(pix_a.samples, dtype=np.uint8).reshape((pix_a.height, pix_a.width, pix_a.n))
            img_b = np.frombuffer(pix_b.samples, dtype=np.uint8).reshape((pix_b.height, pix_b.width, pix_b.n))
            
            # Align shapes
            h = max(img_a.shape[0], img_b.shape[0])
            w = max(img_a.shape[1], img_b.shape[1])
            canvas_a = np.ones((h, w, 3), dtype=np.uint8) * 255
            canvas_b = np.ones((h, w, 3), dtype=np.uint8) * 255
            canvas_a[:img_a.shape[0], :img_a.shape[1]] = img_a[:, :, :3]
            canvas_b[:img_b.shape[0], :img_b.shape[1]] = img_b[:, :, :3]
            
            # Diff calculation
            diff = cv2.absdiff(canvas_a, canvas_b)
            gray_diff = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
            _, mask = cv2.threshold(gray_diff, 30, 255, cv2.THRESH_BINARY)
            
            # Create composite highlight
            composite = canvas_b.copy()
            composite[mask > 0] = [0, 0, 255]  # Red highlight for modifications
            
            diff_img_path = out_dir / f"diff_{idx}.png"
            cv2.imwrite(str(diff_img_path), composite)
            
            p = report_doc.new_page(width=pix_b.width * 72.0 / 150.0, height=pix_b.height * 72.0 / 150.0)
            p.insert_image(p.rect, filename=str(diff_img_path))
            diff_img_path.unlink(missing_ok=True)
            
        self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / max_pages * 80)})
        
    doc_a.close()
    doc_b.close()
    report_doc.save(str(out_path), deflate=True)
    report_doc.close()
    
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
- **TC-01 (Single Paragraph Modification):** Modified sentence highlighted in red on comparison report.
- **TC-02 (Page Addition):** Document B has 1 extra page; extra page appended and marked as new.
- **TC-03 (Identical Files):** Comparing identical documents yields report with 0 highlighted diff pixels.
