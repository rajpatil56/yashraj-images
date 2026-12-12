# Tool Specification: HTML to PDF

---

## 1. Tool Overview & Functional Profile
- **Tool Name:** HTML to PDF
- **Internal Backend Identifier:** `tool: "htmlpdf"`, `subtool: "htmlpdf"`
- **Purpose:** Converts live web URLs or raw HTML into high-fidelity PDF documents using headless browser rendering, supporting custom viewports, continuous single-page mode, ad blocking, and popup removal.
- **Input Formats:** HTTP/HTTPS URL string or HTML file upload.
- **Output Formats:** `.pdf`
- **Number of Files Accepted:** 1 URL or 1 HTML file.

---

## 2. User-Configurable Settings & Defaults
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `url` | `string` | Yes | N/A | Target webpage URL. |
| `view_width` | `int` | No | `1280` | Viewport width in pixels (`1280`, `1920`, `375`). |
| `page_size` | `string` | No | `"A4"` | `"A4"`, `"Letter"`. |
| `page_orientation` | `string` | No | `"portrait"` | `"portrait"` or `"landscape"`. |
| `page_margin` | `int` | No | `0` | Margin in mm (`0`, `20`, `40`). |
| `single_page` | `bool` | No | `false` | If true, captures entire scrollable page as one long continuous PDF page. |
| `block_ads` | `bool` | No | `true` | Intercepts and blocks third-party ad requests. |
| `remove_popups` | `bool` | No | `true` | Injects CSS/JS rules to hide cookie consent modals and sticky banners. |
| `output_filename` | `string` | No | `"webpage"` | Base output filename. |

---

## 3. Validation Rules
1. URL must start with `http://` or `https://`.
2. Reject loopback / private IP addresses (`127.0.0.1`, `10.0.0.0/8`, `192.168.0.0/16`, `169.254.169.254`) to prevent Server-Side Request Forgery (SSRF).
3. Browser navigation timeout is capped at 30 seconds.

---

## 4. Processing Sequence & Algorithm
1. Launch headless Chromium via Playwright:
   `browser = await playwright.chromium.launch(headless=True)`.
2. Create browser context with viewport:
   `context = await browser.new_context(viewport={"width": view_width, "height": 900})`.
3. If `block_ads == True`: Register route filter to abort ad domains (`doubleclick.net`, `googlesyndication.com`, etc.).
4. Navigate to URL:
   `await page.goto(url, wait_until="networkidle", timeout=30000)`.
5. If `remove_popups == True`: Inject DOM cleaning script to remove common cookie consent modals.
6. Generate PDF:
   - If `single_page == True`:
     - Measure document scroll height: `h = await page.evaluate("document.body.scrollHeight")`.
     - Render PDF: `await page.pdf(width=f"{view_width}px", height=f"{h}px", print_background=True)`.
   - If paginated:
     - Render PDF: `await page.pdf(format=page_size, landscape=(page_orientation == "landscape"), print_background=True, margin={"top": f"{page_margin}mm", "bottom": f"{page_margin}mm"})`.
7. Close browser context and return download response.

---

## 5. FastAPI Endpoint & Celery Implementation

```python
# app/api/v1/endpoints/convert.py
from fastapi import APIRouter, Form, HTTPException
from typing import Optional
import uuid
import ipaddress
from urllib.parse import urlparse
from app.workers.tasks_convert import html_to_pdf_task

router = APIRouter()

def validate_public_url(url: str):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise HTTPException(status_code=400, detail="Only HTTP/HTTPS URLs supported.")
    try:
        ip = ipaddress.ip_address(parsed.hostname)
        if ip.is_private or ip.is_loopback:
            raise HTTPException(status_code=400, detail="Private IP addresses are blocked.")
    except ValueError:
        pass  # Hostname is a domain name

@router.post("/html-to-pdf")
async def html_to_pdf_endpoint(
    url: str = Form(...),
    view_width: Optional[int] = Form(1280),
    page_size: Optional[str] = Form("A4"),
    page_orientation: Optional[str] = Form("portrait"),
    page_margin: Optional[int] = Form(0),
    single_page: Optional[bool] = Form(False),
    block_ads: Optional[bool] = Form(True),
    remove_popups: Optional[bool] = Form(True),
    output_filename: Optional[str] = Form("webpage")
):
    validate_public_url(url)
    task_id = str(uuid.uuid4())
    
    html_to_pdf_task.apply_async(
        args=[task_id, url, view_width, page_size, page_orientation, page_margin, single_page, block_ads, remove_popups, output_filename],
        task_id=task_id
    )
    return {"success": True, "task_id": task_id, "status": "TaskProcessing"}
```

```python
# app/workers/tasks_convert.py
import asyncio
from playwright.async_api import async_playwright
from pathlib import Path
import time
from app.celery_app import celery_app

async def render_html_pdf(task_id, url, width, p_size, orient, margin, single_p, block_ads, remove_popups, out_template):
    out_dir = Path(f"/tmp/yashraj_tasks/{task_id}/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_name = f"{out_template}.pdf"
    out_path = out_dir / out_name
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": width, "height": 900})
        page = await context.new_page()
        
        if block_ads:
            await page.route("**/*", lambda route: route.abort() if any(ad in route.request.url for ad in ["doubleclick", "googleadservices", "analytics"]) else route.continue_())
            
        await page.goto(url, wait_until="networkidle", timeout=30000)
        
        if remove_popups:
            await page.evaluate("""
                document.querySelectorAll('[class*="cookie"], [class*="modal"], [id*="cookie"], [id*="banner"]').forEach(el => el.remove());
            """)
            
        if single_p:
            scroll_h = await page.evaluate("document.body.scrollHeight")
            await page.pdf(path=str(out_path), width=f"{width}px", height=f"{scroll_h}px", print_background=True)
        else:
            await page.pdf(
                path=str(out_path),
                format=p_size,
                landscape=(orient == "landscape"),
                print_background=True,
                margin={"top": f"{margin}mm", "bottom": f"{margin}mm", "left": f"{margin}mm", "right": f"{margin}mm"}
            )
            
        await browser.close()
    return out_path, out_name

@celery_app.task(bind=True, name="app.workers.tasks_convert.html_to_pdf_task")
def html_to_pdf_task(self, task_id, url, width, p_size, orient, margin, single_p, block_ads, remove_popups, out_template):
    start = time.time()
    out_path, out_name = asyncio.run(
        render_html_pdf(task_id, url, width, p_size, orient, margin, single_p, block_ads, remove_popups, out_template)
    )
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
- **TC-01 (Continuous Single Page):** Long blog article captured as one continuous vertical PDF without page breaks.
- **TC-02 (SSRF Defense):** Request to `http://169.254.169.254/latest/meta-data` immediately rejected with 400 Bad Request.
- **TC-03 (JavaScript-Heavy Page):** Single-page React application rendered after full DOM hydration.
