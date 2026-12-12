# Tool Specification: PDF to JPG

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** PDF to JPG
- **Internal Backend Identifier:** `tool: "pdfjpg"`, `subtool: null`
- **Purpose:** Converts PDF document pages into high-resolution JPEG images or extracts all embedded images directly from the PDF file.
- **Input Formats:** `.pdf`
- **Output Formats:** `.jpg` (if single image) or `.zip` (if multiple images).
- **Number of Files Accepted:** Up to 2 files.
- **Size Limits:** 25 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `pdfjpg_mode` | `string` | No | `"pages"` | Mode: `"pages"` (rasterize entire pages) or `"extract"` (extract embedded images). |
| `dpi` | `string` | No | `"150"` | Resolution DPI: `"150"` (standard) or `"300"` (high resolution). |
| `output_filename` | `string` | No | `"{filename}_page"` | Base filename for image outputs. |
| `packaged_filename`| `string` | No | `"ilovepdf_pages-to-jpg"` | Base filename for output ZIP archive. |

---

## 3. Validation Rules
1. Input file must be a valid PDF (`%PDF-`).
2. Maximum file size: 25 MB. Max pages: 200 pages.
3. DPI parameter must be a positive integer $\le 600$.

---

## 4. Processing Sequence & Algorithm
1. Open document with PyMuPDF: `doc = fitz.open(input_path)`.
2. **Mode: Pages (Rasterization):**
   - Calculate zoom factor: $\text{scale} = \text{int(dpi)} / 72.0$.
   - Matrix: `mat = fitz.Matrix(scale, scale)`.
   - For each page index $i$:
     - Render RGB pixmap: `pix = page.get_pixmap(matrix=mat, alpha=False)`.
     - Save as JPEG: `pix.save(out_dir / f"page_{i+1}.jpg")`.
3. **Mode: Extract (Embedded Images):**
   - Iterate pages; locate all `/XObject` items where `/Subtype == '/Image'`.
   - Extract raw image bytes without recompression artifacts:
     `image_info = doc.extract_image(xref)`.
   - Save image stream to file using native format (`.jpg`, `.png`).
4. **Packaging:**
   - If single image generated: Return as direct `.jpg` download.
   - If multiple images generated: Compress into `{packaged_filename}.zip` using `zipfile.ZIP_DEFLATED`.
5. Return download metadata.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/convert.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_convert import pdf_to_jpg_task

router = APIRouter()

@router.post("/pdf-to-jpg")
async def pdf_to_jpg_endpoint(
    file: UploadFile = File(...),
    pdfjpg_mode: Optional[str] = Form("pages"),
    dpi: Optional[str] = Form("150"),
    output_filename: Optional[str] = Form("{filename}_page"),
    packaged_filename: Optional[str] = Form("ilovepdf_pages-to-jpg")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    pdf_to_jpg_task.apply_async(
        args=[task_id, str(dest), pdfjpg_mode, dpi, output_filename, packaged_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_convert.py
import fitz
import zipfile
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_convert.pdf_to_jpg_task")
def pdf_to_jpg_task(self, task_id: str, input_path: str, mode: str, dpi: str, out_name_t: str, pkg_name: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    generated_images = []
    
    if mode == "pages":
        target_dpi = int(dpi) if dpi.isdigit() else 150
        scale = target_dpi / 72.0
        mat = fitz.Matrix(scale, scale)
        
        for idx, page in enumerate(doc):
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img_path = out_dir / f"{base_stem}_page_{idx+1}.jpg"
            pix.save(str(img_path))
            generated_images.append(img_path)
            self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / total_pages * 80)})
    else:
        # Extract embedded images
        img_idx = 1
        for idx, page in enumerate(doc):
            img_list = page.get_images(full=True)
            for img in img_list:
                xref = img[0]
                base_img = doc.extract_image(xref)
                ext = base_img["ext"]
                img_path = out_dir / f"{base_stem}_img_{img_idx}.{ext}"
                with open(img_path, "wb") as f:
                    f.write(base_img["image"])
                generated_images.append(img_path)
                img_idx += 1
            self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / total_pages * 80)})
            
    doc.close()
    
    if len(generated_images) == 1:
        single_path = generated_images[0]
        return {
            "status": "TaskSuccess",
            "output_path": str(single_path),
            "download_filename": single_path.name,
            "filesize": single_path.stat().st_size,
            "output_filenumber": 1,
            "timer": round(time.time() - start, 3)
        }
    else:
        zip_path = out_dir / f"{pkg_name}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for img_file in generated_images:
                zf.write(img_file, arcname=img_file.name)
        return {
            "status": "TaskSuccess",
            "output_path": str(zip_path),
            "download_filename": zip_path.name,
            "filesize": zip_path.stat().st_size,
            "output_filenumber": len(generated_images),
            "timer": round(time.time() - start, 3)
        }
```

---

## 6. Test Cases & Edge Cases
- **TC-01 (Standard 150 DPI):** 3-page document converts to 3 JPG images packaged in ZIP.
- **TC-02 (High DPI 300):** Image dimensions are exactly double those of 150 DPI render.
- **TC-03 (Raw Extraction):** Document containing 5 embedded PNGs extracts all 5 images with identical SHA-256 byte parity.
