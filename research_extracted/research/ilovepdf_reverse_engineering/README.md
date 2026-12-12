# iLovePDF Functional & Technical Architecture Reverse Engineering Analysis
## Comprehensive Architecture, Functional Logic, API Protocol & Reconstruction Blueprint for Yashraj Images

---

### Executive Overview

This repository contains the complete reverse engineering analysis and backend architectural blueprint of **iLovePDF** (https://www.ilovepdf.com/), produced for the development of equivalent server-side processing capabilities for **Yashraj Images**.

The existing Yashraj Images architecture already features:
- A completed, production-ready frontend (HTML5, responsive CSS3, vanilla JavaScript).
- 28 targeted PDF tools.
- A modern Python **FastAPI** backend with asynchronous request routing.
- Worker execution powered by **Celery** and **Redis**.
- Core PDF processing dependencies including **PyMuPDF (`fitz`)**, **pikepdf**, and complementary libraries.

This documentation suite serves as an exhaustive, self-contained implementation manual. Any AI coding agent or software engineer can implement, validate, and maintain 100% equivalent server-side functionality for all 28 PDF tools without needing to inspect or probe the reference website.

---

### Deliverables Directory Structure

```
C:\Users\RAJ PATIL\Downloads\research\ilovepdf_reverse_engineering\
│
├── README.md                              <- Project overview, directory layout, and executive summary
├── 01_TOOL_INVENTORY.md                   <- Comprehensive taxonomy of all tools, categorized by functional domain
├── 02_TOOL_FUNCTIONAL_ANALYSIS.md         <- Detailed functional parameters, defaults, and page selection logic
├── 03_API_AND_NETWORK_ANALYSIS.md         <- Wire-level protocol, HTTP endpoints, headers, payload formats, and polling
├── 04_PROCESSING_WORKFLOWS.md             <- Step-by-step algorithms, stream processing pipelines, and data transformations
├── 05_PROCESSING_ENGINE_RESEARCH.md       <- Comparative evaluation of Python PDF libraries, external binaries, and trade-offs
├── 06_BACKEND_ARCHITECTURE.md             <- FastAPI + Celery + Redis architecture, storage lifecycles, and queue topology
├── 07_VALIDATION_AND_ERROR_HANDLING.md    <- Input validation matrix, security sandboxing, magic-byte checks, and error codes
├── 08_TEST_CASES.md                       <- Unit and integration test scenarios across standard, corrupt, and edge-case inputs
├── 09_OUTPUT_COMPARISON.md                <- Empirical performance metrics, compression ratios, and fidelity benchmarks
├── 10_FASTAPI_IMPLEMENTATION_BLUEPRINT.md <- Production-ready FastAPI routers, Celery task workers, and Pydantic schemas
│
└── tools/                                 <- Dedicated technical specification for each of the 28 PDF tools
    ├── merge_pdf.md                       <- Multi-document concatenation, bookmark preservation, outline merging
    ├── split_pdf.md                       <- Range extraction, burst splitting, fixed interval splitting, merge-after
    ├── compress_pdf.md                    <- Extreme/recommended/low compression, raster downsampling, font un-embedding
    ├── pdf_to_word.md                     <- PDF text & table layout reconstruction to DOCX (pure text & OCR modes)
    ├── word_to_pdf.md                     <- Headless LibreOffice conversion of DOC/DOCX to standardized PDF
    ├── pdf_to_powerpoint.md               <- Slide-based layout parsing to PPTX presentations
    ├── powerpoint_to_pdf.md               <- PPT/PPTX slide rendering to PDF via headless LibreOffice
    ├── pdf_to_excel.md                    <- Tabular data extraction, column alignment, and export to XLSX
    ├── excel_to_pdf.md                    <- Multi-sheet XLS/XLSX rendering with print-area fidelity to PDF
    ├── edit_pdf.md                        <- Visual annotation burn-in: text elements, vector shapes, image stamps
    ├── pdf_to_jpg.md                      <- High-DPI rasterization of pages and embedded image extraction
    ├── jpg_to_pdf.md                      <- Image sequence to PDF with margin, orientation, and page size controls
    ├── sign_pdf.md                        <- Self-signing (visual stamps) and cryptographic digital signatures (PAdES)
    ├── watermark_pdf.md                   <- Text/image watermarking, opacity, rotation, pagination, and z-ordering
    ├── rotate_pdf.md                      <- Visual rotation metadata adjustment (0°, 90°, 180°, 270°) per page
    ├── html_to_pdf.md                     <- Headless Chromium rendering of web pages with CSS media control
    ├── unlock_pdf.md                      <- Password removal, standard 40/128/256-bit RC4 and AES decryption
    ├── protect_pdf.md                     <- User/Owner password encryption with AES-256 and granular permission flags
    ├── organize_pdf.md                    <- Page reordering, rotation, deletion, and cross-file page interleaving
    ├── pdf_to_pdfa.md                     <- ISO 19005-1/2/3 conversion (PDF/A-1b, PDF/A-2b) and color profile compliance
    ├── repair_pdf.md                      <- Corrupt cross-reference table rebuild, stream recovery, and PDF syntax repair
    ├── page_numbers.md                    <- Dynamic page numbering with custom typography, positioning, and templates
    ├── scan_pdf.md                        <- Mobile capture / camera image enhancement and PDF bundling
    ├── ocr_pdf.md                         <- Tesseract OCR text layer injection producing searchable sandwich PDFs
    ├── compare_pdf.md                     <- Visual pixel-diff raster comparison and structural text diff analysis
    ├── redact_pdf.md                      <- True irreversible sanitization: text removal, image clipping, metadata wipe
    ├── crop_pdf.md                        <- Visual CropBox, BleedBox, and TrimBox recalculation
    └── pdf_forms.md                       <- AcroForm field detection, interactive filling, and static flattening
```

---

### Key Technical Findings

1. **Decoupled Asynchronous Processing Pipeline:**
   iLovePDF employs a strictly separated microservices architecture. Web clients authenticate via signed JWT tokens, establish tasks via a central coordination service, upload files to distributed edge workers (`api1-c-in.ilovepdf.com`, etc.), trigger batch processing asynchronously, and poll task status before retrieving the processed download.

2. **Dual Execution Models:**
   - **One-Step Execution (`/v1/run`):** Direct upload-process-download cycle used for light, single-file workflows.
   - **Chained Workflow Execution (`/v1/start` -> `/v1/upload` -> `/v1/process` -> `/v1/task/{id}` -> `/v1/download`):** Full multi-file task lifecycle with progress feedback, previews, and subsequent chained operations (`/v1/task/next`).

3. **Engine Strategy for Yashraj Images:**
   - **PyMuPDF (`fitz`):** Selected for high-speed page extraction, splitting, reordering, rasterization (PDF to JPG), visual watermarking, rotation, page numbering, redaction, cropping, and PDF comparison.
   - **pikepdf (`qpdf`):** Selected for low-level structural manipulation, merging complex outline trees, AES-256 encryption/decryption, repairing broken xref tables, linearizing for Fast Web View, and lossless stream optimization.
   - **LibreOffice Headless / unoconv:** Selected for document format conversions (DOCX/PPTX/XLSX to PDF).
   - **pdfplumber + openpyxl:** Selected for table extraction and PDF to Excel conversion.
   - **pdf2docx:** Selected for layout-preserving PDF to DOCX reconstruction.
   - **OCRmyPDF + Tesseract:** Selected for searchable PDF/A generation and multilingual OCR.
   - **pyHanko + cryptography:** Selected for digital signatures complying with PAdES-B-LT / ISO 32000.
   - **Playwright / WeasyPrint:** Selected for high-fidelity HTML-to-PDF rendering.

4. **Security & Sandbox Isolation:**
   All uploaded files must undergo strict MIME type verification, magic-byte sniffing (`%PDF-`, `PK\x03\x04`), path sanitization via UUID-based temporary directory allocation, CPU/memory limits per worker process, and scheduled background cleanup.
