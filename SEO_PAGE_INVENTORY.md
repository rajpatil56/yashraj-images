# YashRaj Images — Complete Project & SEO Page Inventory

**Project Root:** `C:\Users\RAJ PATIL\Downloads\imagelover`  
**Stack Identified:**
- **Frontend:** Vanilla HTML5 + CSS3 (`assets/css/web.css`, `assets/css/app.css`) + Vanilla JavaScript (`assets/js/app.js`, `assets/js/api-client.js`, `assets/js/pdf-core.js`, `assets/js/image-core.js`) + client-side vendor libraries (`assets/vendor/*`: `pdf-lib.min.js`, `jspdf.umd.min.js`, `pdf.min.mjs`, `jszip.min.js`, `fabric.min.js`, `cropper.min.js`, `browser-image-compression.js`, `compressor.min.js`, `html2canvas.min.js`, `pica.min.js`).
- **Backend (Active in Docker):** Python 3.11 FastAPI (`backend/main.py`) serving static HTML/assets AND API routers (`backend/routes/pdf_routes.py`, `backend/routes/image_routes.py`, `backend/routes/job_routes.py`), backed by PyMuPDF, Pikepdf, pypdfium2, pdfplumber, Pillow, OpenCV (`face_detection_yunet_2023mar.onnx`), Stirling-PDF (`stirling_client.py`), Redis, and Celery (`backend/celery_app.py`, `backend/tasks.py`). *(Note: Legacy `server.js` Node/Express file exists in repo root, while `docker-compose.yml` executes `uvicorn backend.main:app` on port `8000`.)*

---

## 1. Protected Tool Logic Files (DO NOT MODIFY LOGIC)

Per the strict safety directive, the following files contain core processing, API, validation, upload/download, or application logic and **must remain untouched** (except if an external read-only check is needed):

- **Backend Processing & APIs (Protected):**
  - `backend/routes/pdf_routes.py`, `backend/routes/image_routes.py`, `backend/routes/job_routes.py`
  - `backend/services/*.py` (`conversion_service.py`, `image_service.py`, `ocr_service.py`, `pdf_service.py`, `qr_service.py`, `security_service.py`, `stirling_client.py`, `validation_service.py`)
  - `backend/tasks.py`, `backend/celery_app.py`, `backend/workers/*`, `backend/utils/*`, `backend/config.py`
  - *(Note: `backend/main.py` serves HTML/static routes — only non-tool-breaking static routes for `/robots.txt` and `/sitemap.xml` or root static files will be evaluated, and API routers/CORS/middleware will NOT be altered.)*
- **Frontend Core Engines (Protected):**
  - `assets/js/pdf-core.js`
  - `assets/js/image-core.js`
  - `assets/js/api-client.js`
  - `assets/js/app.js`
  - `assets/vendor/*`
- **Tool Inline `<script>` Blocks inside HTML Pages (Protected):**
  - Every tool HTML page's inline `<script>` section (`uploaderView`, `fileInput`, `dropZone`, `processTaskBtn`, `completeTask`, `PDFCore`, `ImageCore`, `fetch('/api/...')`, canvas/download handlers) MUST remain **byte-for-byte unchanged**.

---

## 2. Complete HTML File & Route Inventory (93 Root HTML Files -> 45 Unique Pages)

### A. Portal & Informational Pages (5 Unique Pages)

| Canonical File | Alias / Duplicate Files | Current Title | Current Meta Desc Length | H1 | Tool Count / Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `index.html` (`/`) | None | `Yashraj Images \| Every tool you need for PDFs & Images in one place` | 149 | `Every tool you need to work with PDFs and Images` | Lists **40** tool cards (says "41" in text & "Node.js Sharp"); 0 `<h2>`; 0 footer links; logo missing `width`/`height` |
| `pdf.html` (`/pdf`, `/pdf.html`) | None | `Yashraj Images \| Every tool you need to work with PDFs in one place` | 178 | `Every tool you need to work with PDFs in one place` | Lists **27** PDF cards (says "28" in text); 0 `<h2>`; 0 footer links; logo missing `width`/`height` |
| `img.html` (`/img.html`) | None | `Yashraj Images \| Every tool you need to edit images in one place` | 170 | `Every tool you need to edit images in one place` | Lists **13** Image cards; 0 `<h2>`; 0 footer links; logo missing `width`/`height` |
| `about.html` | None | `About Us \| Yashraj Images` | 91 | `About Yashraj Images` | 98 words; contains 1 logo missing `width`/`height` |
| `contact.html` | None | `Contact & Support \| Yashraj Images` | 77 | `Contact & Support` | 35 words; 0 `<h2>` |

### B. PDF Tools Inventory (27 Unique PDF Tools, 60 Root Files Including Duplicates)

| # | Canonical URL File | Duplicate / Alias Files | Processing Engine | Accepted Input (`#fileInput`) | Existing H1 |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | `merge-pdf.html` | `merge_pdf.html` | Client (`PDFCore.mergePDFs`) | `.pdf,application/pdf` (multiple) | `Merge PDF` |
| 2 | `split-pdf.html` | `split_pdf.html` | Client (`PDFCore.splitPDF`) | `.pdf,application/pdf` (multiple/page range) | `Split PDF` |
| 3 | `compress-pdf.html` | `compress_pdf.html` | FastAPI (`/api/pdf/compress-pdf`) | `.pdf,application/pdf` | `Compress PDF` |
| 4 | `pdf-to-word.html` | `pdf_to_word.html` | FastAPI (`/api/pdf/pdf-to-word`) | `.pdf,application/pdf` | `PDF to Word` |
| 5 | `pdf-to-powerpoint.html` | `pdf_to_powerpoint.html` | FastAPI (`/api/pdf/pdf-to-powerpoint`) | `.pdf,application/pdf` | `PDF to PowerPoint` |
| 6 | `pdf-to-excel.html` | `pdf_to_excel.html` | FastAPI (`/api/pdf/pdf-to-excel`) | `.pdf,application/pdf` | `PDF to Excel` |
| 7 | `word-to-pdf.html` | `word_to_pdf.html` | FastAPI (`/api/pdf/word-to-pdf`) | `.docx,.doc` | `Word to PDF` |
| 8 | `powerpoint-to-pdf.html` | `powerpoint_to_pdf.html` | FastAPI (`/api/pdf/powerpoint-to-pdf`) | `.pptx,.ppt` | `PowerPoint to PDF` |
| 9 | `excel-to-pdf.html` | `excel_to_pdf.html` | FastAPI (`/api/pdf/excel-to-pdf`) | `.xlsx,.xls` | `Excel to PDF` |
| 10 | `edit-pdf.html` | `edit_pdf.html` | Client (`PDFCore.editPDF`) | `.pdf,application/pdf` | `Edit PDF` |
| 11 | `pdf-to-jpg.html` | `pdf_to_jpg.html` | Client (`PDFCore.pdfToImages`) | `.pdf,application/pdf` | `PDF to JPG` |
| 12 | `jpg-to-pdf.html` | `jpg_to_pdf.html` | Client (`PDFCore.imagesToPDF`) | `.jpg,.jpeg,.png,.webp,.bmp,.gif,image/*` (multiple) | `JPG to PDF` |
| 13 | `sign-pdf.html` | `sign_pdf.html` | FastAPI (`/api/pdf/sign-pdf`) | `.pdf,application/pdf` | `Sign PDF` |
| 14 | `watermark-pdf.html` *(note: dropdown uses `watermark-pdf.html`; home uses `pdf-add-watermark.html`)* | `pdf-add-watermark.html`, `pdf_add_watermark.html`, `watermark_pdf.html` | FastAPI (`/api/pdf/watermark-pdf`) | `.pdf,application/pdf` | `Watermark PDF` |
| 15 | `rotate-pdf.html` | `rotate_pdf.html` | Client (`PDFCore` / `PDFLib`) | `.pdf,application/pdf` (multiple) | `Rotate PDF` |
| 16 | `html-to-pdf.html` | `html_to_pdf.html` | FastAPI (`/api/pdf/html-to-pdf`) | `.html,.htm,text/html` (+ HTML/URL input) | `HTML to PDF` |
| 17 | `unlock-pdf.html` | `unlock_pdf.html` | FastAPI (`/api/pdf/unlock-pdf`) | `.pdf,application/pdf` | `Unlock PDF` |
| 18 | `protect-pdf.html` | `protect_pdf.html` | FastAPI (`/api/pdf/protect-pdf`) | `.pdf,application/pdf` | `Protect PDF` |
| 19 | `organize-pdf.html` | `organize_pdf.html` | FastAPI (`/api/pdf/organize-pdf`) | `.pdf,application/pdf` | `Organize PDF` |
| 20 | `pdf-to-pdfa.html` *(note: dropdown uses `convert-pdf-to-pdfa.html`; standard concise slug is `pdf-to-pdfa.html` or `convert-pdf-to-pdfa.html` — must pick ONE canonical and align)* | `convert-pdf-to-pdfa.html`, `convert_pdf_to_pdfa.html`, `pdf_to_pdfa.html` | FastAPI (`/api/pdf/convert-pdf-to-pdfa`) | `.pdf,application/pdf` | `PDF to PDF/A` |
| 21 | `repair-pdf.html` | `repair_pdf.html` | FastAPI (`/api/pdf/repair-pdf`) | `.pdf,application/pdf` | `Repair PDF` |
| 22 | `page-numbers-pdf.html` *(home uses `add-pdf-page-number.html`; dropdown uses `page-numbers-pdf.html`)* | `add-pdf-page-number.html`, `add_pdf_page_number.html`, `page_numbers_pdf.html` | FastAPI (`/api/pdf/page-numbers-pdf`) | `.pdf,application/pdf` | `Page numbers` |
| 23 | `scan-pdf.html` *(Actual UI: Automatic QR Code Scanner for images)* | `scan_pdf.html` | FastAPI (`/api/pdf/scan-pdf`) | `.jpg,.jpeg,.png,image/jpeg,image/png` | `Scan to PDF (Automatic QR Code Scanner)` |
| 24 | `ocr-pdf.html` | `ocr_pdf.html` | FastAPI (`/api/pdf/ocr-pdf`) | `.pdf,application/pdf` | `OCR PDF` |
| 25 | `compare-pdf.html` | `compare_pdf.html` | FastAPI (`/api/pdf/compare-pdf`) | `.pdf,application/pdf` (2 PDFs) | `Compare PDF` |
| 26 | `redact-pdf.html` | `redact_pdf.html` | FastAPI (`/api/pdf/redact-pdf`) | `.pdf,application/pdf` | `Redact PDF` |
| 27 | `crop-pdf.html` | `crop_pdf.html` | Client (`PDFCore` / `PDFLib`) | `.pdf,application/pdf` | `Crop PDF` |

### C. Image Tools Inventory (13 Unique Image Tools, 28 Root Files Including Duplicates)

| # | Canonical URL File | Duplicate / Alias Files | Processing Engine | Accepted Input / Real Formats | Existing H1 |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 28 | `compress-image.html` | `compress_image.html` | Client (`ImageCore.compressImage`) | Browser-supported images (`JPG`, `PNG`, `WebP`, `GIF`, `BMP`, `SVG`) | `Compress IMAGE` |
| 29 | `resize-image.html` | `resize_image.html` | Client (`ImageCore.resizeImage`) | Browser-supported images (`JPG`, `PNG`, `WebP`, `GIF`, `BMP`, `SVG`) | `Resize IMAGE` |
| 30 | `crop-image.html` | `crop_image.html` | Client (`ImageCore.cropImage`) | Browser-supported images (`JPG`, `PNG`, `WebP`, `GIF`, `BMP`) | `Crop IMAGE` |
| 31 | `convert-to-jpg.html` | `convert_to_jpg.html` | Client (`ImageCore.convertFormat`) | Browser-supported images (`PNG`, `WebP`, `GIF`, `BMP`, `SVG` -> `JPG`) | `Convert to JPG` |
| 32 | `convert-from-jpg.html` *(dropdown/home use `jpg-to-image.html`)* | `jpg-to-image.html`, `convert_from_jpg.html`, `jpg_to_image.html` | FastAPI (`/api/convert-from-jpg`) | `JPG`/`image/*` -> `PNG`, `WebP`, `GIF`, `TIFF` | `Convert from JPG` |
| 33 | `photo-editor.html` | `photo_editor.html` | FastAPI (`/api/photo-editor`) | `image/*` (filters, brightness, contrast, saturation, frames, stickers, text) | `Photo Editor` |
| 34 | `upscale-image.html` | `upscale_image.html` | FastAPI (`/api/upscale-image`) | `image/*` (2x / 4x enlargement) | `Upscale Image` |
| 35 | `remove-background.html` | `remove_background.html` | FastAPI (`/api/remove-background`) | `image/*` (transparent PNG cutout) | `Remove Background` |
| 36 | `watermark-image.html` | `watermark_image.html` | FastAPI (`/api/watermark-image`) | `image/*` (text or image watermark, opacity, position) | `Watermark IMAGE` |
| 37 | `meme-generator.html` | `meme_generator.html` | FastAPI (`/api/meme-generator`) | `image/*` + built-in SVG templates (top/bottom captions) | `Meme Generator` |
| 38 | `rotate-image.html` | `rotate_image.html` | Client (`ImageCore.rotateAndFlip`) | `image/*` (90°, 180°, 270°, flip horizontal/vertical) | `Rotate IMAGE` |
| 39 | `html-to-image.html` | `html_to_image.html` | Client (`ImageCore` / `html2canvas`) | `.html,.htm` or HTML/CSS code -> `PNG` or `JPG` | **NONE (Missing `<h1>`)** |
| 40 | `blur-face.html` | `blur_face.html` | Client (`ImageCore.applyRedactions`) | `image/*` (manual rectangular boxes: Gaussian Blur, Pixelate Mosaic, Black Box) | `Blur Face` |

---

## 3. Existing SEO Defects Summary (Baseline Before Implementation)

- `robots.txt`: **Missing**
- `sitemap.xml`: **Missing**
- `<link rel="canonical">`: **Missing on all 93 HTML files**
- `<meta name="robots">`: **Missing on all 93 HTML files**
- Open Graph (`og:*`) & Twitter Card (`twitter:*`): **0 tags on all 93 HTML files**
- JSON-LD Structured Data: **0 blocks on all 93 HTML files**
- Breadcrumbs: **Missing on all 93 HTML files**
- `<h1>` missing: `html-to-image.html` (and `html_to_image.html`)
- `<h2>` missing (skipped `<h1>` -> `<h3>`): `index.html`, `pdf.html`, `img.html`
- Portal Footers (`index.html`, `pdf.html`, `img.html`): **0 internal links**
- Count / Engine Accuracy Errors: `index.html`, `pdf.html`, `img.html`, and shared tool headers claim `"41"` total tools & `"28"` PDF tools (actual: **40 tools = 27 PDF + 13 Image**); `index.html` claims `"Node.js Sharp"` instead of FastAPI/Python + local browser tools; backend-powered PDF/Image pages have copy-pasted footers claiming `"Zero Server Uploads"`.
- Duplicate URL Link Split: Homepage links to `add-pdf-page-number.html` & `pdf-add-watermark.html` & `convert-pdf-to-pdfa.html` vs dropdowns linking `page-numbers-pdf.html` & `watermark-pdf.html` & `convert-pdf-to-pdfa.html`, and homepage `jpg-to-image.html` vs `convert-from-jpg.html`.
