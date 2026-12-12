# Tool Specification: PDF Forms

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** PDF Forms
- **Internal Backend Identifier:** `tool: "formfiller"`, `subtool: null`
- **Purpose:** Automatically detects interactive AcroForm / XFA form fields, populates form fields (text inputs, checkboxes, radio groups, choice dropdowns), and optionally flattens fields into permanent static page content.
- **Input Formats:** `.pdf` + JSON field data map.
- **Output Formats:** `.pdf` (Interactive or flattened).
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 15 MB.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Interactive PDF form file. |
| `field_data` | `string` (JSON) | Yes | N/A | Key-value mapping of field names to values. |
| `flatten` | `bool` | No | `false` | If true, burns values into static vectors and removes `/AcroForm`. |
| `output_filename` | `string` | No | `"{filename}_formfiller"`| Base output filename. |

### Field Data JSON Schema Example:
```json
{
  "full_name": "Raj Patil",
  "ssn": "123-45-6789",
  "is_us_citizen": true,
  "tax_status": "individual",
  "state_dropdown": "CA"
}
```

---

## 3. Validation Rules
1. Input file must be a valid PDF (`%PDF-`).
2. Document must contain an `/AcroForm` catalog dictionary.

---

## 4. Processing Sequence & Algorithm
1. Open document with PyMuPDF: `doc = fitz.open(input_path)`.
2. Parse `field_data` JSON string into Python dictionary.
3. For each page in document:
   - Iterate through interactive widgets: `for widget in page.widgets():`.
   - Match `widget.field_name` with `field_data` keys:
     - Text field (`widget.field_type == fitz.PDF_WIDGET_TYPE_TEXT`):
       Set string value: `widget.field_value = str(value)`.
     - Checkbox (`widget.field_type == fitz.PDF_WIDGET_TYPE_CHECKBOX`):
       Set boolean: `widget.field_value = bool(value)`.
     - Radio group (`widget.field_type == fitz.PDF_WIDGET_TYPE_RADIOBUTTON`):
       Set active choice name.
     - Dropdown / List (`widget.field_type == fitz.PDF_WIDGET_TYPE_LISTBOX`):
       Set selected string option.
     - Call `widget.update()` to regenerate standard visual appearance stream (`/AP /N`).
4. Flattening (if `flatten == True`):
   - Burn widget appearance streams into page `/Contents` and delete `/AcroForm` catalog pointer.
5. Save document and return download response.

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
from app.workers.tasks_edit import pdf_forms_task

router = APIRouter()

@router.post("/pdf-forms")
async def pdf_forms_endpoint(
    file: UploadFile = File(...),
    field_data: str = Form(...),
    flatten: Optional[bool] = Form(False),
    output_filename: Optional[str] = Form("{filename}_formfiller")
):
    try:
        parsed_fields = json.loads(field_data)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid field_data JSON payload.")
        
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    pdf_forms_task.apply_async(
        args=[task_id, str(dest), parsed_fields, flatten, output_filename, file.filename],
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

@celery_app.task(bind=True, name="app.workers.tasks_edit.pdf_forms_task")
def pdf_forms_task(self, task_id: str, input_path: str, fields: dict, flatten: bool, out_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}_formfiller.pdf"
    out_path = out_dir / out_name
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    
    for idx, page in enumerate(doc):
        for widget in page.widgets():
            name = widget.field_name
            if name in fields:
                val = fields[name]
                if widget.field_type == fitz.PDF_WIDGET_TYPE_CHECKBOX:
                    widget.field_value = bool(val)
                else:
                    widget.field_value = str(val)
                widget.update()
        self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / total_pages * 80)})
        
    if flatten:
        # Bake form appearances into static vector content
        doc.bake()
        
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
- **TC-01 (Interactive Form Filling):** Standard IRS W-9 form fields populated; fields remain editable in Adobe Acrobat.
- **TC-02 (Form Flattening):** Form fields flattened with `flatten=True`; field values become non-editable page text.
- **TC-03 (Checkbox Toggling):** Boolean `True` correctly draws checkmark appearance stream.
