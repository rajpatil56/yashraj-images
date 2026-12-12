# 05 — Processing Engine Research & Dependency Evaluation

This document delivers a comprehensive technical assessment of Python PDF processing libraries, headless CLI binaries, and external conversion engines, providing concrete selection rationales, performance benchmarks, and architectural trade-offs for Yashraj Images.

---

## 1. Comparative Evaluation Matrix

| Technology | Primary Purpose | Best Suited Tools | External Binaries Required? | Memory / CPU Profile | Key Strengths | Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PyMuPDF (`fitz`)** | Fast rendering, page tree editing, redaction, text extraction, visual annotations | Merge, Split, Edit, Rotate, Page Numbers, Watermark, Redact, Crop, PDF to JPG, Compare | None (C++ MuPDF engine compiled as wheel) | Extremely low memory; fastest C-based execution | Sub-millisecond page operations; true irreversible redaction; high-DPI rasterization | Proprietary AGPL / commercial license considerations |
| **pikepdf (`qpdf`)** | Low-level object tree manipulation, structural repair, AES-256 encryption/decryption, linearization | Protect, Unlock, Repair, PDF/A metadata, Stream optimization | None (libqpdf bundled in wheels) | Low memory; streaming C++ bindings | Flawless structural repair; native AES-256 encryption; handles corrupt xref tables | No high-level page rendering or rasterization |
| **pypdf** | Pure-Python basic PDF reading, page merging, simple rotation | Basic PDF inspection, light fallbacks | None (Pure Python) | Moderate; slower on large multi-megabyte files | 100% portable; zero compiled dependencies | 5x-10x slower than PyMuPDF; weak handling of broken or non-standard PDFs |
| **pypdfium2** | Chrome PDFium rendering engine | High-fidelity rasterization and thumbnail generation | None (PDFium binary bundled) | Moderate | Exact match with Google Chrome PDF rendering output | Slower page modification compared to PyMuPDF |
| **pdfplumber** | High-precision table and character layout extraction | PDF to Excel | None (Built on `pdfminer.six`) | Higher memory usage during spatial layout analysis | Industry standard for table detection (lattice & stream algorithms) | Read-only; cannot modify or write PDF documents |
| **Pillow (`PIL`)** | Raster image processing, color space transforms, compression | JPG to PDF, Compress (image downsampling), Scan to PDF | None (C-extensions in wheel) | Low-to-moderate | Fast Lanczos resampling, JPEG quantization, EXIF orientation handling | Image-only; no native PDF page structure awareness |
| **python-docx** | Programmatic generation and manipulation of Word OpenXML (`.docx`) | PDF to Word | None | Very low | Native creation of paragraphs, runs, styles, tables, and sections | Cannot convert Word files to PDF directly |
| **python-pptx** | Programmatic generation of PowerPoint OpenXML (`.pptx`) | PDF to PowerPoint | None | Very low | Clean slide, shape, and text box layout creation | Cannot render PPTX to PDF |
| **openpyxl** | Programmatic generation of Excel OpenXML (`.xlsx`) | PDF to Excel | None | Low | Native creation of multi-sheet workbooks, cell formatting, numeric typing | Write-only for spreadsheets; no PDF rendering |
| **LibreOffice Headless** | Universal office document rendering engine | Word to PDF, PowerPoint to PDF, Excel to PDF | **Yes** (`soffice` binary) | High (~100-250 MB per worker process) | Gold standard for rendering fidelity of DOCX, PPTX, XLSX to PDF | Heavy binary footprint; requires process isolation / pool recycling |
| **Tesseract OCR** | Optical character recognition engine | OCR PDF, PDF to Word (scanned mode) | **Yes** (`tesseract` binary + language traineddata) | CPU intensive; scales with image DPI | Supports 100+ languages; neural network LSTM models | Scanned images must be pre-processed (deskewed, high contrast) |
| **OCRmyPDF** | Automated searchable PDF/A pipeline combining Tesseract and QPDF | OCR PDF, Scan to PDF | **Yes** (Tesseract, Ghostscript, Unpaper) | CPU intensive | Injects invisible, perfectly aligned text layer without recompressing images | Slower for high-page documents (requires async task queue) |
| **Ghostscript (`gs`)** | Enterprise PostScript / PDF interpreter | Compress PDF, PDF to PDF/A | **Yes** (`gs` binary) | Moderate to high | Industry standard for strict ISO PDF/A compliance and aggressive downsampling | Complex CLI parameter flags; strict security sandbox needed |
| **veraPDF** | Official industry-standard PDF/A validation engine | PDF to PDF/A validation | **Yes** (Java JRE + veraPDF CLI) | High (JVM startup overhead) | Conformance validation accepted by archives and legal authorities | Java dependency makes it suitable as optional verifier rather than primary processor |
| **pyHanko** | Cryptographic PDF signature engine (PAdES, PKCS#7, RFC 3161) | Sign PDF | None (Uses Python `cryptography`) | Low | Full compliance with PAdES-B-LT and ISO 32000 digital signature standards | Requires valid X.509 cryptographic certificates for digital mode |
| **Playwright** | Headless browser automation (Chromium) | HTML to PDF | **Yes** (Chromium browser binary) | High (~150 MB per browser context) | 100% faithful modern CSS3/HTML5/JavaScript rendering | Requires browser process management and timeout handling |

---

## 2. Deep Dive: Library Capabilities & Justification

### 2.1. PyMuPDF (`fitz`) — Core High-Speed PDF Workhorse
- **What it does:** High-performance Python binding for MuPDF, Artifex's lightweight PDF, XPS, and eBook rendering engine.
- **Why it is suitable:** PyMuPDF operates directly on C memory buffers, executing page insertions, removals, text searches, and image renders up to **10x to 50x faster** than pure Python libraries. It provides native support for true redactions (`page.apply_redactions()`), which physically strips character glyphs from the document stream rather than merely drawing a visual black box.
- **Limitations:** Cannot handle certain obscure corrupt xref tables as robustly as QPDF.
- **Installation:** `pip install PyMuPDF`.

### 2.2. pikepdf — Structural Integrity & Cryptographic Security
- **What it does:** Python wrapper for QPDF, a C++ library specialized in low-level structural transformation of PDF files.
- **Why it is suitable:** QPDF is the industry standard for repairing broken PDF syntax, recovering truncated files, linearizing PDFs for Fast Web View, and applying or stripping AES-256 encryption. pikepdf exposes PDF object trees as native Python dictionaries and arrays (`doc.Root`, `doc.pages`), making direct manipulation of dictionary keys (like `/Rotate`, `/Encrypt`, `/CropBox`) clean and safe.
- **Installation:** `pip install pikepdf`.

### 2.3. LibreOffice Headless — Universal Office Converter
- **What it does:** Executes LibreOffice without a graphical user interface to convert complex office documents (DOC, DOCX, PPT, PPTX, XLS, XLSX, RTF, ODT) into PDF.
- **Why it is suitable:** Replicating the Microsoft Office layout engine in Python is virtually impossible due to proprietary font-kerning, pagination rules, table layouts, and embedded charts. Headless LibreOffice provides the closest open-source approximation to native Microsoft Office rendering.
- **Operational Requirement:** Must run with isolated user profile directories (`-env:UserInstallation=file:///tmp/libreoffice_profile_UUID`) to prevent process deadlocks when running concurrent Celery tasks.

### 2.4. OCRmyPDF & Tesseract — Searchable PDF Generator
- **What it does:** Inspects PDF pages, extracts images, performs OCR via Tesseract, and synthesizes an invisible text layer (Render Mode 3) directly over the original raster scan.
- **Why it is suitable:** Unlike crude OCR tools that convert entire PDFs to plain text or rebuild poor-quality documents, OCRmyPDF preserves the exact visual appearance of the original scan while making every single word selectable, searchable, and copy-pasteable.
- **Installation:** `pip install ocrmypdf` + system `tesseract-ocr` package.

### 2.5. Playwright — Modern Web Engine for HTML to PDF
- **What it does:** Controls a headless Chromium browser instance to load web URLs or HTML strings, execute modern client-side JavaScript, and export pages to PDF.
- **Why it is suitable:** Legacy HTML-to-PDF tools (like `wkhtmltopdf` or `weasyprint`) fail on modern single-page applications (React, Vue, Angular), CSS Flexbox/Grid, and modern web fonts. Playwright runs real Chromium, ensuring 100% visual parity with desktop browsers.
- **Installation:** `pip install playwright && playwright install chromium`.
