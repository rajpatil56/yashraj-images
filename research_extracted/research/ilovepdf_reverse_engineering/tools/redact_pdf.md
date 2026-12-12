# Tool Specification: Redact PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** Redact PDF
- **Internal Backend Identifier:** `tool: "redact"`, `subtool: "redact"`
- **Purpose:** Permanently and irreversibly removes confidential text, numbers, graphics, and metadata from PDF files, clipping underlying raster pixels and stripping character glyphs from page content streams.
- **Input Formats:** `.pdf`
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 400 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF document. |
| `redactions` | `string` (JSON) | No | `[]` | Array of manual bounding boxes `[{page, x, y, width, height}]`. |
| `categories` | `List[str]` | No | `[]` | Automated smart redaction: `"emails"`, `"phone_numbers"`, `"credit_cards"`, `"ssn"`. |
| `search_terms` | `List[str]` | No | `[]` | Specific text queries to redact automatically. |
| `fill_color` | `string` | No | `"#000000"` | Hex fill color for redaction overlay blocks. |
| `output_filename` | `string` | No | `"{filename}_redacted"`| Base output filename. |

---

## 3. Validation Rules
1. Document must be a valid PDF (`%PDF-`).
2. Coordinate boxes must fall within page bounds.
3. Redaction must be irreversible (verifiable via raw byte inspection).

---

## 4. Processing Sequence & Algorithm
1. Open document via PyMuPDF: `doc = fitz.open(input_path)`.
2. Locate redaction bounding rectangles:
   - **Manual Coordinates:** Map web canvas coordinates $(x, y)$ to PDF points $(x, H - y - h)$.
   - **Search Terms:** For each term in `search_terms`: `rects = page.search_for(term)`.
   - **Smart Regex Categories:**
     - Email: `[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+`
     - Phone: `(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}`
     - SSN: `\d{3}-\d{2}-\d{4}`
     - Credit Card: `\b(?:\d{4}[-\s]?){3}\d{4}\b`
     - Scan page text words, match regexes, and retrieve bounding boxes.
3. True Redaction Burn-in:
   - For each target page and rectangle:
     `annot = page.add_redact_annot(rect, fill=hex_to_rgb(fill_color))`.
   - Execute irreversible redaction:
     `page.apply_redactions()`.
   - PyMuPDF physically removes character glyphs from the `/Contents` stream and paints solid color over clipped raster pixels.
4. Metadata Sanitization:
   - Set `doc.set_metadata({})` to wipe Author, Creator, Title, and Producer.
5. Save sanitized document: `doc.save(out_path, garbage=4, deflate=True, clean=True)`.
6. Return download metadata.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/edit.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import List, Optional
import uuid
import json
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_edit import redact_pdf_task

router = APIRouter()

@router.post("/redact")
async def redact_pdf_endpoint(
    file: UploadFile = File(...),
    redactions: Optional[str] = Form("[]"),
    categories: Optional[List[str]] = Form([]),
    search_terms: Optional[List[str]] = Form([]),
    fill_color: Optional[str] = Form("#000000"),
    output_filename: Optional[str] = Form("{filename}_redacted")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    parsed_redactions = json.loads(redactions) if redactions else []
    
    redact_pdf_task.apply_async(
        args=[task_id, str(dest), parsed_redactions, categories, search_terms, fill_color, output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_edit.py
import fitz
import re
from pathlib import Path
import time
from app.celery_app import celery_app

REGEX_PATTERNS = {
    "emails": r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
    "phone_numbers": r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}",
    "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
    "credit_cards": r"\b(?:\d{4}[-\s]?){3}\d{4}\b"
}

def hex_to_rgb(hex_str):
    hex_str = hex_str.lstrip("#")
    if len(hex_str) == 6:
        return tuple(int(hex_str[i:i+2], 16) / 255.0 for i in (0, 2, 4))
    return (0, 0, 0)

@celery_app.task(bind=True, name="app.workers.tasks_edit.redact_pdf_task")
def redact_pdf_task(self, task_id: str, input_path: str, manual_boxes: list, categories: list, search_terms: list, fill_color: str, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_redacted.pdf"
    out_path = out_dir / out_name
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    rgb = hex_to_rgb(fill_color)
    
    # 1. Manual boxes
    for box in manual_boxes:
        p_idx = box.get("page", 1) - 1
        if 0 <= p_idx < total_pages:
            page = doc[p_idx]
            H = page.rect.height
            x, y, w, h = box.get("x", 0), box.get("y", 0), box.get("width", 50), box.get("height", 20)
            rect = fitz.Rect(x, H - y - h, x + w, H - y)
            page.add_redact_annot(rect, fill=rgb)
            
    # 2. Automated Search Terms & Categories
    for idx, page in enumerate(doc):
        # Search literal terms
        for term in search_terms:
            for r in page.search_for(term):
                page.add_redact_annot(r, fill=rgb)
                
        # Regex categories
        for cat in categories:
            pattern = REGEX_PATTERNS.get(cat)
            if pattern:
                text_page = page.get_text("words")
                for w in text_page:
                    word_str = w[4]
                    if re.search(pattern, word_str):
                        page.add_redact_annot(fitz.Rect(w[0], w[1], w[2], w[3]), fill=rgb)
                        
        # Apply permanent physical redactions
        page.apply_redactions()
        self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / total_pages * 80)})
        
    # Sanitize document metadata
    doc.set_metadata({})
    doc.save(str(out_path), garbage=4, deflate=True, clean=True)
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
- **TC-01 (Text Purge Verification):** Raw byte search for redacted term yields 0 occurrences in resulting file.
- **TC-02 (Automated SSN Redaction):** All strings matching `\d{3}-\d{2}-\d{4}` are permanently blacked out.
- **TC-03 (Metadata Sanitization):** Author and title metadata fields are wiped clean.
