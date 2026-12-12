# 01 — Comprehensive PDF Tool Inventory & Categorization

This document provides the complete, authoritative inventory of all PDF tools available on iLovePDF (https://www.ilovepdf.com/), reverse-engineered from live web bundles, server-side configuration objects (`ilovepdfConfig`), and official API endpoint definitions.

---

## 1. Domain Categorization

The tools are grouped into seven distinct functional domains:

| Category | Domain Focus | Tools Included |
| :--- | :--- | :--- |
| **1. Organize PDF** | Document structure, page sequencing, concatenation, and extraction | Merge PDF, Split PDF, Organize PDF, Scan to PDF |
| **2. Optimize PDF** | File size reduction, structural repair, and optical character recognition | Compress PDF, Repair PDF, OCR PDF |
| **3. Convert PDF (To PDF)** | Transforming external formats (Office, raster images, markup) into standard PDF | Word to PDF, PowerPoint to PDF, Excel to PDF, JPG to PDF, HTML to PDF |
| **4. Convert PDF (From PDF)** | Exporting PDF content into editable Office documents, raster images, and ISO formats | PDF to Word, PDF to PowerPoint, PDF to Excel, PDF to JPG, PDF to PDF/A |
| **5. Edit PDF** | Visual modifications, content stamping, geometry adjustments, and sanitization | Edit PDF, Rotate PDF, Add Page Numbers, Add Watermark, Crop PDF, Redact PDF |
| **6. PDF Security** | Cryptographic controls, permission management, electronic and digital signatures | Unlock PDF, Protect PDF, Sign PDF |
| **7. PDF Intelligence & Forms** | Automated document comparison, form detection/filling, AI text analysis | Compare PDF, PDF Forms, AI Summarizer, PDF to Markdown, Translate PDF |

---

## 2. Complete 28 Target Tools Master Inventory

The following master matrix defines all 28 tools required for Yashraj Images, mapped to their internal iLovePDF identifiers, limits, formats, and objectives:

| # | Tool Name | Web URL Slug | Backend `tool` | Backend `subtool` | Accepted Input Formats | Generated Output Format | Free Limit (Files) | Free Limit (MB) | Processing Objective |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **Merge PDF** | `/merge_pdf` | `merge` | `null` | `.pdf` | `.pdf` | 25 files | 100 MB | Concatenate multiple PDF files into a single ordered document with merged bookmarks and cross-references. |
| **2** | **Split PDF** | `/split_pdf` | `split` | `null` | `.pdf` | `.pdf`, `.zip` | 1 file | 100 MB | Decompose a PDF into multiple documents using custom page ranges, fixed intervals, or individual page bursts. |
| **3** | **Compress PDF** | `/compress_pdf` | `compress` | `null` | `.pdf` | `.pdf` | 2 files | 200 MB | Downsample embedded raster images, un-embed non-standard fonts, and strip duplicate stream dictionaries to minimize file size. |
| **4** | **PDF to Word** | `/pdf_to_word` | `pdfoffice` | `pdfword` | `.pdf` | `.docx` | 1 file | 15 MB | Parse text blocks, column flows, tables, and vector graphics to reconstruct an editable Microsoft Word document. |
| **5** | **Word to PDF** | `/word_to_pdf` | `officepdf` | `wordpdf` | `.doc`, `.docx` | `.pdf` | 1 file | 15 MB | Render Microsoft Word files into standardized PDF documents preserving layout, typography, and line breaks. |
| **6** | **PDF to PowerPoint** | `/pdf_to_powerpoint` | `pdfoffice` | `pdfpowerpoint` | `.pdf` | `.pptx` | 1 file | 15 MB | Transform PDF pages into structured Microsoft PowerPoint presentation slides with preserved text boxes and image shapes. |
| **7** | **PowerPoint to PDF** | `/powerpoint_to_pdf` | `officepdf` | `powerpointpdf` | `.ppt`, `.pptx` | `.pdf` | 1 file | 15 MB | Render slide decks into paginated PDF documents with high graphical fidelity. |
| **8** | **PDF to Excel** | `/pdf_to_excel` | `pdfoffice` | `pdfexcel` | `.pdf` | `.xlsx` | 1 file | 15 MB (300 pgs) | Detect table bounding boxes, extract tabular cell matrices, and populate multi-sheet Excel workbooks. |
| **9** | **Excel to PDF** | `/excel_to_pdf` | `officepdf` | `excelpdf` | `.xls`, `.xlsx` | `.pdf` | 1 file | 15 MB | Render spreadsheet worksheets and tables into printable PDF pages respecting defined print areas. |
| **10** | **Edit PDF** | `/edit-pdf` | `editpdf` | `editpdf` | `.pdf` | `.pdf` | 1 file | 100 MB | Burn user-defined client annotations (custom text, vector shapes, imported PNG/JPEG stamps, freehand sketches) into PDF content streams. |
| **11** | **PDF to JPG** | `/pdf_to_jpg` | `pdfjpg` | `null` | `.pdf` | `.jpg`, `.zip` | 2 files | 25 MB | Rasterize PDF pages into high-resolution JPEG images or extract all raw embedded raster image streams directly. |
| **12** | **JPG to PDF** | `/jpg_to_pdf` | `imagepdf` | `null` | `.jpg`, `.jpeg`, `.png`, `.bmp`, `.tiff` | `.pdf` | 20 files | 40 MB | Compile an ordered sequence of raster images into a standardized PDF with custom margins, orientations, and canvas dimensions. |
| **13** | **Sign PDF** | `/sign-pdf` | `sign` | `sign` | `.pdf` | `.pdf` | 3 files | 50 MB | Apply visual signature glyphs, initial stamps, timestamps, and optional cryptographic X.509 digital certificates (PAdES). |
| **14** | **Watermark PDF** | `/pdf_add_watermark` | `watermark` | `null` | `.pdf` | `.pdf` | 2 files | 100 MB | Overlay or underlay text strings or transparent image stamps across specific pages with defined opacity, angle, and z-index. |
| **15** | **Rotate PDF** | `/rotate_pdf` | `rotate` | `null` | `.pdf` | `.pdf` | 20 files | 100 MB | Modify `/Rotate` dictionary keys (0, 90, 180, 270 degrees) across all pages or selected individual page indices. |
| **16** | **HTML to PDF** | `/html-to-pdf` | `htmlpdf` | `htmlpdf` | URL / raw HTML | `.pdf` | 1 URL | N/A | Render live web URLs or raw HTML markup using headless browser rendering engines into printable or continuous PDF sheets. |
| **17** | **Unlock PDF** | `/unlock_pdf` | `unlock` | `null` | `.pdf` | `.pdf` | 2 files | 100 MB | Strip Owner restrictions without passwords or decrypt User-password protected PDFs when provided with valid credentials. |
| **18** | **Protect PDF** | `/protect-pdf` | `protect` | `null` | `.pdf` | `.pdf` | 2 files | 100 MB | Encrypt PDF files using Standard Security Handler with AES-256 encryption, applying user and owner passwords and permission flags. |
| **19** | **Organize PDF** | `/organize-pdf` | `organize` | `organize` | `.pdf` | `.pdf` | 5 files | 100 MB | Provide full visual page manipulation: interactive re-ordering, individual page rotation, page deletion, and multi-file merging. |
| **20** | **PDF to PDF/A** | `/convert-pdf-to-pdfa` | `pdfa` | `null` | `.pdf` | `.pdf` | 1 file | 100 MB | Convert standard PDFs into ISO 19005 compliant archiving documents (PDF/A-1b, PDF/A-2b), embedding color profiles and fonts. |
| **21** | **Repair PDF** | `/repair-pdf` | `repair` | `null` | `.pdf` | `.pdf` | 1 file | 100 MB | Parse malformed PDF bytes, reconstruct damaged or missing cross-reference tables (`xref`), and recover intact object streams. |
| **22** | **Page Numbers** | `/add_pdf_page_number` | `pagenumber` | `null` | `.pdf` | `.pdf` | 2 files | 100 MB | Inject dynamic page number text (`Page {n} of {p}`) with fine positioning, font selection, margins, and facing-page offsets. |
| **23** | **Scan to PDF** | `/scan-pdf` | `scan` | `null` | Images from device camera / mobile | `.pdf` | 20 files | 40 MB | Capture mobile camera images, apply perspective correction, contrast enhancement, binarization, and bundle into clean PDF files. |
| **24** | **OCR PDF** | `/ocr-pdf` | `pdfoffice` | `pdfocr` | `.pdf` | `.pdf` | 1 file | 15 MB (50 pgs) | Perform optical character recognition on scanned pages to synthesize invisible, searchable text layers positioned over raster scans. |
| **25** | **Compare PDF** | `/compare-pdf` | `pdfcompare` | `null` | 2 `.pdf` files | `.pdf` (diff report) | 2 files | 100 MB | Perform automated visual and textual diff analysis between two document revisions, highlighting additions, deletions, and layout shifts. |
| **26** | **Redact PDF** | `/redact-pdf` | `redact` | `redact` | `.pdf` | `.pdf` | 1 file | 400 MB | Permanently eradicate sensitive textual content, metadata, vector paths, and raster regions, replacing them with opaque redaction blocks. |
| **27** | **Crop PDF** | `/crop-pdf` | `pdfcrop` | `null` | `.pdf` | `.pdf` | 1 file | 100 MB | Adjust document `/CropBox`, `/MediaBox`, and `/TrimBox` dimensions to remove margins or isolate specific visual regions. |
| **28** | **PDF Forms** | `/pdf-forms` | `formfiller` | `null` | `.pdf` | `.pdf` | 1 file | 15 MB | Detect AcroForm / XFA form fields, populate interactive text/checkbox/choice fields, and optionally flatten fields into non-editable content. |

---

## 3. Supplementary Tools Observed on iLovePDF Platform

In addition to the 28 core target tools, the iLovePDF ecosystem includes specialized intelligence and utility tools:

1. **AI PDF Summarizer (`/pdf-summarize`):**
   - Backend tool: `summarize`
   - Purpose: Extracts textual content from uploaded PDFs and sends parsed text to an LLM provider to generate bulleted summaries, abstracts, and key takeaway points.
   - Limits: 50 MB, 4 files, 25,000 words max.

2. **PDF to Markdown (`/pdf-to-markdown`):**
   - Backend tool: `pdfmarkdown`
   - Purpose: Extracts structural text elements (headings `#`, lists `-`, markdown tables, blockquotes, code blocks) for ingestion by LLMs and knowledge bases.
   - Limits: 15 MB, 1 file, 30 pages max.

3. **Translate PDF (`/translate-pdf`):**
   - Backend tool: `translate`
   - Purpose: Translates document textual streams while strictly preserving existing font sizes, font weights, line wrapping, and image placements.
   - Limits: 15 MB, 1 file, 30 pages max.

4. **Extract Pages (`/split_pdf#split,extract`):**
   - Backend tool: `split` (with mode `extract`)
   - Purpose: Specific sub-functionality of the Split tool allowing users to pick discrete page numbers (e.g. `1, 4, 7-10`) and export either individual files or a single combined file.

5. **Remove Pages (`/remove-pages`):**
   - Backend tool: `organize`
   - Purpose: Fast UI shortcut to upload a PDF, click trash icons on selected pages, and download the resulting pruned PDF.
