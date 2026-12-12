# Tool Specification: Scan to PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Scan to PDF
- **Internal Backend Identifier:** `tool: "scan"`, `subtool: null`
- **Purpose:** Ingests document photos captured from mobile devices or webcams, corrects perspective distortion, applies contrast enhancement and background whitening, and compiles images into a clean A4 PDF.
- **Input Formats:** `.jpg`, `.jpeg`, `.png`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** Up to 20 images.
- **Size Limits:** 40 MB aggregate.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `files` | `List[UploadFile]` | Yes | N/A | Captured document images. |
| `enhance_contrast` | `bool` | No | `true` | Apply adaptive background thresholding and shadow removal. |
| `page_size` | `string` | No | `"A4"` | Output page dimensions. |
| `output_filename` | `string` | No | `"{filename}"` | Base output filename. |

---

## 3. Validation Rules
1. Every uploaded file must match recognized image magic bytes.
2. Maximum 20 images.

---

## 4. Processing Sequence & Algorithm
1. Save uploaded camera photos into task input folder.
2. For each image:
   - Load image via OpenCV: `cv2.imread(path)`.
   - Convert to grayscale: `gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)`.
   - Apply bilateral filtering to reduce noise while preserving sharp text edges.
   - Detect document boundaries using Canny edge detection and contour approximation (`cv2.findContours`).
   - If a 4-point quadrilateral is found, compute perspective transform matrix (`cv2.getPerspectiveTransform`) to flatten and square the document.
   - If `enhance_contrast == True`: Apply adaptive thresholding (`cv2.adaptiveThreshold(..., cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)`) to convert gray background paper into crisp white paper while keeping text jet black.
   - Save enhanced frame.
3. Bundle processed frames into standardized A4 PDF pages using PyMuPDF.
4. Save PDF and return download response.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/organize.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import List, Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_image_stream
from app.workers.tasks_organize import scan_pdf_task

router = APIRouter()

@router.post("/scan-to-pdf")
async def scan_pdf_endpoint(
    files: List[UploadFile] = File(...),
    enhance_contrast: Optional[bool] = Form(True),
    output_filename: Optional[str] = Form("scanned_document")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    paths = []
    
    for idx, f in enumerate(files):
        dest = ws["input"] / f"capture_{idx}_{f.filename}"
        await save_upload_file(f, dest)
        validate_image_stream(dest)
        paths.append(str(dest))
        
    scan_pdf_task.apply_async(
        args=[task_id, paths, enhance_contrast, output_filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_organize.py
import cv2
import fitz
from pathlib import Path
import time
from app.celery_app import celery_app

@celery_app.task(bind=True, name="app.workers.tasks_organize.scan_pdf_task")
def scan_pdf_task(self, task_id: str, paths: list, enhance: bool, out_template: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_name = f"{out_template}.pdf"
    out_path = out_dir / out_name
    
    doc = fitz.open()
    total = len(paths)
    A4_W, A4_H = 595.28, 841.89
    
    for idx, p in enumerate(paths):
        img = cv2.imread(p)
        if img is not None and enhance:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            # Denoise and adaptive contrast
            denoised = cv2.bilateralFilter(gray, 9, 75, 75)
            thresh = cv2.adaptiveThreshold(
                denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 15, 8
            )
            enhanced_path = out_dir / f"enhanced_{idx}.png"
            cv2.imwrite(str(enhanced_path), thresh)
            use_path = str(enhanced_path)
        else:
            use_path = p
            
        page = doc.new_page(width=A4_W, height=A4_H)
        rect = fitz.Rect(20, 20, A4_W - 20, A4_H - 20)
        page.insert_image(rect, filename=use_path)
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
- **TC-01 (Shadow Removal):** Smartphone photo with hand shadow is whitened and contrast-enhanced.
- **TC-02 (Multi-Page Scan):** 5 photographed invoice pages compiled into a 5-page clean A4 PDF.
- **TC-03 (High Resolution Image):** 12 MP camera photo scaled cleanly to A4 without memory exhaustion.
