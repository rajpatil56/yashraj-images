# Tool Specification: Split PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Split PDF
- **Internal Backend Identifier:** `tool: "split"`, `subtool: null`
- **Purpose:** Deconstructs a PDF document into smaller individual files or extracts selected page sets based on custom page ranges, fixed intervals, or individual page bursts.
- **Input Formats:** `.pdf`
- **Output Formats:** `.pdf` (if extracting to one file) or `.zip` (if multiple files generated).
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 100 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF document. |
| `split_mode` | `string` | No | `"ranges"` | Mode: `"ranges"` (custom ranges), `"fixed"` (fixed interval), `"extract"` (discrete pages). |
| `ranges` | `string` | No | `"all"` | Page range syntax (e.g. `"1-3, 5, 7-10"`). |
| `fixed_range` | `int` | No | `1` | Interval $N$ for fixed splitting (every $N$ pages). |
| `merge_after_ranges`| `bool` | No | `false` | If true, concatenates all extracted sub-ranges into a single PDF. |
| `output_filename` | `string` | No | `"{filename}"` | Base output filename. |
| `packaged_filename`| `string` | No | `"ilovepdf_split"`| Base filename for generated ZIP archive. |

---

## 3. Validation Rules
1. Input must be a valid PDF (`%PDF-`).
2. Page ranges must be within document bounds: $1 \le \text{page} \le \text{total\_pages}$.
3. Syntax check: Inverted ranges (e.g. `5-2`) must be normalized or rejected with `422 Unprocessable Entity`.

---

## 4. Processing Sequence & Algorithm
1. Open document with PyMuPDF: `doc = fitz.open(input_path)`. Determine total page count $P$.
2. Parse mode:
   - **Custom Ranges (`split_mode == 'ranges'`):** Parse ranges string (e.g. `"1-5, 6-10"`). Convert to 0-based intervals: `[(0, 4), (5, 9)]`.
   - **Fixed Interval (`split_mode == 'fixed'`):** Generate intervals: $[(0, N-1), (N, 2N-1), \dots]$.
   - **Extract Pages (`split_mode == 'extract'`):** Generate single-page intervals.
3. Slice documents:
   - For each interval $(s, e)$:
     - Instantiate new document: `sub_doc = fitz.open()`.
     - Insert pages: `sub_doc.insert_pdf(doc, from_page=s, to_page=e)`.
     - Save sub-document: `sub_doc.save(sub_path, garbage=3, deflate=True)`.
4. Packaging:
   - If `merge_after_ranges == True`: Concatenate all extracted slices into a single output PDF.
   - If multiple files generated: Compress all sub-documents into `{packaged_filename}.zip` using Python `zipfile` with `ZIP_DEFLATED`.
5. Return download metadata.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/organize.py
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_organize import split_pdf_task

router = APIRouter()

@router.post("/split")
async def split_pdf_endpoint(
    file: UploadFile = File(...),
    split_mode: Optional[str] = Form("ranges"),
    ranges: Optional[str] = Form("all"),
    fixed_range: Optional[int] = Form(1),
    merge_after_ranges: Optional[bool] = Form(False),
    output_filename: Optional[str] = Form("{filename}"),
    packaged_filename: Optional[str] = Form("ilovepdf_split")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    split_pdf_task.apply_async(
        args=[task_id, str(dest), split_mode, ranges, fixed_range, merge_after_ranges, output_filename, packaged_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_organize.py
import fitz
import zipfile
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_organize.split_pdf_task")
def split_pdf_task(self, task_id: str, input_path: str, split_mode: str, ranges: str, fixed_range: int, merge_after: bool, out_name: str, pkg_name: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    
    # Parse range intervals
    intervals = []
    if split_mode == "ranges":
        for part in ranges.split(","):
            part = part.strip()
            if "-" in part:
                s, e = map(int, part.split("-"))
                intervals.append((max(0, s - 1), min(total_pages - 1, e - 1)))
            else:
                p = int(part) - 1
                intervals.append((p, p))
    elif split_mode == "fixed":
        step = max(1, fixed_range)
        for s in range(0, total_pages, step):
            intervals.append((s, min(total_pages - 1, s + step - 1)))
    
    # Extraction
    generated_files = []
    if merge_after:
        merged_out = fitz.open()
        for s, e in intervals:
            merged_out.insert_pdf(doc, from_page=s, to_page=e)
        final_path = out_dir / f"{base_stem}_split.pdf"
        merged_out.save(str(final_path), garbage=3, deflate=True)
        merged_out.close()
        doc.close()
        return {
            "status": "TaskSuccess",
            "output_path": str(final_path),
            "download_filename": final_path.name,
            "filesize": final_path.stat().st_size,
            "output_filenumber": 1,
            "timer": round(time.time() - start, 3)
        }
    else:
        for idx, (s, e) in enumerate(intervals):
            sub = fitz.open()
            sub.insert_pdf(doc, from_page=s, to_page=e)
            sub_file = out_dir / f"{base_stem}_part_{idx+1}.pdf"
            sub.save(str(sub_file), garbage=3, deflate=True)
            sub.close()
            generated_files.append(sub_file)
            
        # Bundle into ZIP
        zip_path = out_dir / f"{pkg_name}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for gf in generated_files:
                zf.write(gf, arcname=gf.name)
                
        doc.close()
        return {
            "status": "TaskSuccess",
            "output_path": str(zip_path),
            "download_filename": zip_path.name,
            "filesize": zip_path.stat().st_size,
            "output_filenumber": len(generated_files),
            "timer": round(time.time() - start, 3)
        }
```

---

## 6. Test Cases & Edge Cases
- **TC-01 (Custom Ranges):** 10-page document, ranges `"1-3, 7-10"`. Produces a ZIP containing 2 files (3 pages and 4 pages).
- **TC-02 (Merge-After):** 10-page document, ranges `"1-2, 5"`, `merge_after=True`. Produces 1 PDF of 3 pages.
- **TC-03 (Single Page PDF):** Splitting a 1-page document with fixed=1 produces 1 file cleanly without crashing.
