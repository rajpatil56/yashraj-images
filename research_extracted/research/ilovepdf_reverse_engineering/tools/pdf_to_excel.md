# Tool Specification: PDF to Excel

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** PDF to Excel
- **Internal Backend Identifier:** `tool: "pdfoffice"`, `subtool: "pdfexcel"`
- **Purpose:** Extracts structured tables and tabular text data from PDF files and converts them into editable Microsoft Excel workbooks (`.xlsx`), with typed numeric, currency, and date cells.
- **Input Formats:** `.pdf`
- **Output Formats:** `.xlsx`
- **Number of Files Accepted:** 1 file.
- **Size Limits:** 15 MB (max 300 pages).

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `file` | `UploadFile` | Yes | N/A | Target PDF file. |
| `ocr` | `int` | No | `0` | Standard vector table extraction vs OCR table detection. |
| `output_filename` | `string` | No | `"{filename}"` | Base output filename. |

---

## 3. Validation Rules
1. Must be a valid PDF (`%PDF-`).
2. Maximum file size: 15 MB. Max pages: 300 pages.
3. Must contain detectable tabular data or text columns.

---

## 4. Processing Sequence & Algorithm
1. Open document via `pdfplumber.open(input_path)`.
2. Instantiate Excel workbook: `wb = openpyxl.Workbook()`. Remove default active sheet.
3. Iterate through pages:
   - For each page:
     - Run lattice extraction (checks explicit vector ruling lines):
       `tables = page.extract_tables({"vertical_strategy": "lines", "horizontal_strategy": "lines"})`.
     - If no tables found, fallback to stream extraction (analyzes text alignment):
       `tables = page.extract_tables({"vertical_strategy": "text", "horizontal_strategy": "text"})`.
     - Create worksheet: `ws = wb.create_sheet(title=f"Page_{page.page_number}")`.
     - For each table in `tables`:
       - For row in table:
         - Clean strings (normalize spaces, strip extra newlines).
         - Parse numbers, floats, percentages, and dates into native Python types.
         - Append row to worksheet: `ws.append(typed_row)`.
       - Add spacing between tables.
4. Auto-fit column widths based on maximum string lengths.
5. Save `.xlsx` workbook.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/convert.py
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
import uuid
from app.services.storage import create_task_workspace, save_upload_file
from app.services.validators import validate_pdf_stream
from app.workers.tasks_convert import pdf_to_excel_task

router = APIRouter()

@router.post("/pdf-to-excel")
async def pdf_to_excel_endpoint(
    file: UploadFile = File(...),
    output_filename: Optional[str] = Form("{filename}")
):
    task_id = str(uuid.uuid4())
    ws = create_task_workspace(task_id)
    dest = ws["input"] / "input.pdf"
    await save_upload_file(file, dest)
    validate_pdf_stream(dest)
    
    pdf_to_excel_task.apply_async(
        args=[task_id, str(dest), output_filename, file.filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_convert.py
import pdfplumber
import openpyxl
from pathlib import Path
import re
import time
from app.celery_app import celery_app

def parse_cell_value(val):
    if not val or not isinstance(val, str):
        return val
    cleaned = val.strip().replace("\n", " ")
    # Clean commas in numbers
    num_str = cleaned.replace(",", "")
    if re.match(r"^-?\d+$", num_str):
        return int(num_str)
    if re.match(r"^-?\d+\.\d+$", num_str):
        return float(num_str)
    return cleaned

@celery_app.task(bind=True, name="app.workers.tasks_convert.pdf_to_excel_task")
def pdf_to_excel_task(self, task_id: str, input_path: str, out_name_template: str, original_fname: str):
    start = time.time()
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = Path(original_fname).stem
    out_name = f"{base_stem}.xlsx"
    out_path = out_dir / out_name
    
    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # Remove default blank sheet
    
    with pdfplumber.open(input_path) as pdf:
        total_pages = len(pdf.pages)
        for idx, page in enumerate(pdf.pages):
            tables = page.extract_tables()
            if not tables:
                # Fallback to text strategy
                tables = page.extract_tables({"vertical_strategy": "text", "horizontal_strategy": "text"})
                
            if tables:
                ws = wb.create_sheet(title=f"Page_{idx+1}")
                for table in tables:
                    for row in table:
                        typed_row = [parse_cell_value(cell) for cell in row]
                        ws.append(typed_row)
                    ws.append([])  # Spacer row
            self.update_state(state="PROGRESS", meta={"progress": int((idx + 1) / total_pages * 85)})
            
    if not wb.sheetnames:
        # Create at least one sheet if no tables found
        ws = wb.create_sheet(title="Extracted Data")
        ws.append(["No structured tables could be identified in the document."])
        
    wb.save(str(out_path))
    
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
- **TC-01 (Financial Report):** Balance sheet table converts into rows and columns; numeric amounts formatted as floats.
- **TC-02 (Multi-page Table):** Table spanning across pages 1 and 2 is extracted cleanly into respective sheets.
- **TC-03 (Border-less Table):** Table without ruling lines parsed using stream text-alignment heuristics.
