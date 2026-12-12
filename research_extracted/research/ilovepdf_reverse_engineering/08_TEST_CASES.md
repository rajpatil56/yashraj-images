# 08 — Quality Assurance, Test Cases & Edge-Case Matrix

This document provides a comprehensive test suite specification to validate the functional accuracy, performance, and security of all 28 PDF tools.

---

## 1. Test Categories & Test Harness Strategy

Testing is structured into four distinct tiers:
1. **Unit Tests (Core Engines):** Direct validation of PyMuPDF, pikepdf, and conversion functions on isolated in-memory or fixture files.
2. **Integration Tests (API & Queue):** End-to-end testing of FastAPI routes, Celery task workers, Redis status updates, and download responses.
3. **Security & Boundary Tests:** Testing with malformed files, malicious PDFs, zip bombs, traversal strings, and oversized payloads.
4. **Fidelity & Regression Benchmarks:** Comparing visual raster similarity, text extraction accuracy, and font preservation against baseline outputs.

---

## 2. Standard Fixture Dataset Matrix

The test suite must maintain standardized fixtures in `tests/fixtures/`:
- `clean_sample.pdf`: Standard 5-page digital PDF with mixed text, vector shapes, and RGB images.
- `multipage_100p.pdf`: 100-page document for benchmarking pagination and memory usage.
- `encrypted_user_pwd.pdf`: AES-256 encrypted with User password `"secret123"`.
- `encrypted_owner_pwd.pdf`: Restricted with Owner password `"admin123"`, no User password.
- `scanned_image_only.pdf`: 300 DPI raster scan of printed text with zero digital character spans.
- `corrupted_xref.pdf`: PDF with truncated cross-reference table and missing trailer dictionary.
- `zero_byte.pdf`: Empty 0-byte file.
- `sample_word.docx`: Microsoft Word file with tables, headers, and bulleted lists.
- `sample_presentation.pptx`: 10-slide PowerPoint deck with widescreen layout.
- `sample_sheet.xlsx`: Multi-sheet workbook with formulas, numeric formatting, and gridlines.
- `mixed_orientations.pdf`: Document containing Pages 1-2 Portrait, Page 3 Landscape, Page 4 Inverted.

---

## 3. Comprehensive Tool Test Matrix

| Test ID | Target Tool | Test Objective | Input Configuration | Expected Output & Assertions |
| :--- | :--- | :--- | :--- | :--- |
| `TC-MRG-01` | Merge PDF | Basic multi-document concatenation | 3 valid PDFs (5, 10, 15 pages) | Generated PDF has exactly 30 pages. Bookmarks from all 3 files preserved with correct offsets. |
| `TC-MRG-02` | Merge PDF | Password-protected file in batch | 1 unencrypted PDF + 1 encrypted PDF (without password) | Immediate failure with `PASSWORD_REQUIRED` error; no partial file generated. |
| `TC-MRG-03` | Merge PDF | Duplicate form field collisions | 2 PDF forms with identical field name `"client_name"` | Fields renamed (`doc1_client_name`, `doc2_client_name`); values remain independent. |
| `TC-SPL-01` | Split PDF | Custom page ranges | 10-page PDF; ranges: `"1-3, 7-10"` | 2 separate PDF files generated (3 pages and 4 pages). Packaged into valid `.zip`. |
| `TC-SPL-02` | Split PDF | Split with merge_after | 10-page PDF; ranges: `"1-2, 5, 9-10"`, `merge_after=True` | Single output PDF generated containing exactly 5 pages in specified order. |
| `TC-SPL-03` | Split PDF | Out of bounds page index | 5-page PDF; range: `"1-10"` | Returns `PAGE_RANGE_OUT_OF_BOUNDS` (422 Unprocessable Entity). |
| `TC-CMP-01` | Compress PDF | Recommended compression | 20 MB PDF containing 300 DPI uncompressed images | File size reduced by $\ge 50\%$; text remains 100% crisp; images resampled to ~144 DPI. |
| `TC-CMP-02` | Compress PDF | Already optimized file | Pre-compressed 200 KB digital vector PDF | File returned without corruption; response indicates minimal/no reduction achieved. |
| `TC-P2W-01` | PDF to Word | Layout and table reconstruction | PDF containing 2-column text and a 4x5 data table | Output `.docx` opens in Word without XML error; table contains 4 rows and 5 columns. |
| `TC-P2W-02` | PDF to Word | Scanned PDF in standard mode | Scanned raster PDF with `ocr=0` | System auto-detects low text density and either triggers OCR fallback or notifies user. |
| `TC-W2P-01` | Word to PDF | Document rendering fidelity | Complex `.docx` with custom margins and bullet points | Output `.pdf` page count matches source; formatting perfectly preserved. |
| `TC-P2E-01` | PDF to Excel | Multi-page tabular extraction | Financial statement PDF with tables across 3 pages | Output `.xlsx` contains all rows; numbers formatted as numeric cells (not string literals). |
| `TC-EDT-01` | Edit PDF | Annotation burn-in | 1-page PDF; text element `"APPROVED"` at $(100, 200)$ | Modified PDF displays `"APPROVED"` at exact position; text cannot be selected independently if burned. |
| `TC-P2J-01` | PDF to JPG | Page rendering at 150 DPI | 3-page PDF | Output `.zip` contains 3 `.jpg` files; image dimensions match $(W \times 150/72, H \times 150/72)$. |
| `TC-J2P-01` | JPG to PDF | Image compilation with auto-orient | 5 images of varying aspect ratios, `orientation="auto"` | 5-page PDF; each page orientation automatically matches the image's natural aspect ratio. |
| `TC-SGN-01` | Sign PDF | Visual signature stamp | 2-page PDF; PNG signature placed on page 2 | Signature appears on page 2 with transparent background; existing document text untouched. |
| `TC-SGN-02` | Sign PDF | Cryptographic digital signature | Valid X.509 PKCS#12 certificate + private key | Signature validation in Adobe Acrobat reports "Signed and all signatures are valid" (PAdES). |
| `TC-WTM-01` | Watermark PDF | Semi-transparent diagonal text | 5-page PDF; text `"CONFIDENTIAL"`, opacity $30\%$, angle $45^\circ$ | Watermark visible across all pages behind or above text according to `layer` setting. |
| `TC-ROT-01` | Rotate PDF | Per-page rotation | 3-page PDF; page 1: $90^\circ$, page 2: $180^\circ$, page 3: $0^\circ$ | Page 1 `/Rotate` is 90; page 2 `/Rotate` is 180; page 3 `/Rotate` is 0. Operation time $< 20\text{ ms}$. |
| `TC-HTP-01` | HTML to PDF | Modern web page with CSS grid | Live public URL (e.g. `https://example.com`) | Generates clean A4 PDF; styles, colors, and layout match desktop browser view. |
| `TC-UNL-01` | Unlock PDF | Owner-restricted PDF | PDF with printing and copying disabled (Owner password) | Output PDF has all permissions unlocked; no password prompt on open. |
| `TC-PRT-01` | Protect PDF | AES-256 password encryption | Standard PDF; password `"MyPassword@2026"` | Output PDF prompts for password in all PDF viewers; opens only with correct password. |
| `TC-ORG-01` | Organize PDF | Page deletion and re-ordering | 5-page PDF; reorder: `[5, 4, 1]`, delete pages 2 and 3 | Output PDF has exactly 3 pages; page 1 is original page 5; page 2 is original page 4. |
| `TC-PDA-01` | PDF to PDF/A | ISO 19005-2b compliance | Standard PDF 1.6 | Conformance validation confirms embedded fonts, sRGB color profile, and PDF/A-2b XMP header. |
| `TC-REP-01` | Repair PDF | Truncated xref table | PDF file missing final 500 bytes and `startxref` marker | Engine reconstructs xref table; salvages all readable pages without crash. |
| `TC-NUM-01` | Page Numbers | Template `"Page {n} of {p}"` | 10-page PDF; `starting_number=1`, `first_cover=True` | Page 1 has no number; page 2 displays `"Page 2 of 10"`; page 10 displays `"Page 10 of 10"`. |
| `TC-OCR-01` | OCR PDF | Scanned document OCR | Image-only scanned invoice (300 DPI) | Resulting PDF allows highlighting, selecting, and copying text; original scan appearance preserved. |
| `TC-CMP-03` | Compare PDF | Visual revision diff | Version 1 (original) vs Version 2 (one paragraph edited) | Diff report highlights deleted text in red and inserted text in green. |
| `TC-RED-01` | Redact PDF | Permanent text redaction | PDF containing `"CONFIDENTIAL_DATA"` | Text completely purged from stream; string search in raw bytes yields 0 results. Black box overlay drawn. |
| `TC-CRP-01` | Crop PDF | Margin trimming | 1-page PDF; crop box $50\text{ pt}$ inset from each border | `/CropBox` updated; viewer displays cropped area only; layout intact. |
| `TC-FRM-01` | PDF Forms | AcroForm field population | Interactive W-9 form; populate `"first_name": "John"` | Form field populated; value visible in reader; form remains interactive (or flattened if chosen). |

---

## 4. Edge Cases & Hostile Input Defenses

1. **Zero-Byte File:** Uploading an empty 0-byte file immediately aborts at Stage 1 validation with `INVALID_FILE_TYPE` (HTTP 415), preventing zero-division errors in parsers.
2. **Zip Bomb Attack (in Office conversions):** A 100 KB DOCX expanding to 50 GB uncompressed: FastAPI enforces a strict decompression ratio ceiling of $100:1$. If uncompressed bytes exceed 250 MB, the task is terminated immediately.
3. **Infinite Page Range Recursion:** Ranges like `1-999999999` on a 5-page PDF are rejected before memory allocation.
4. **Font Bomb / Corrupt PostScript Streams:** PDF documents containing circular font references or malformed CFF tables are sandboxed inside isolated worker processes with memory limits, preventing crashes from impacting other tasks.
