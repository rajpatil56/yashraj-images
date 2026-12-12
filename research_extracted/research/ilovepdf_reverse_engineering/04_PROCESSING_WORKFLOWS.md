# 04 — Processing Logic Reconstruction & Algorithmic Workflows

This document establishes the precise step-by-step processing logic, internal stream transformations, and data workflows required to implement each of the 28 PDF tools in Python.

---

## 1. Tool Processing Logic & Algorithmic Workflows

### 1. Merge PDF Workflow
```
Input: Multiple PDF file paths or byte buffers [file_1, file_2, ... file_N]
Output: Single merged PDF file
```
1. **Validation:** Verify each file contains `%PDF-` header. Check if encrypted; if encrypted, attempt decryption with provided password.
2. **Stream Initialization:** Open an empty target document using `fitz.open()` (PyMuPDF) or `pikepdf.Pdf.new()`.
3. **Document Ingestion:**
   - Iterate through documents in the specified order.
   - For each document, extract the `/Pages` tree.
   - Insert pages into the target document via `target_doc.insert_pdf(src_doc, from_page=start, to_page=end)`.
4. **Outline & Bookmark Tree Preservation:**
   - Read TOC/Outlines from each source document.
   - Offset destination page numbers by the cumulative page count of prior documents:
     $$\text{dest\_page}_{\text{merged}} = \text{dest\_page}_{\text{src}} + \text{cumulative\_page\_count}$$
   - Append adjusted outline nodes to the merged document outline dictionary.
5. **Form Field (AcroForm) Reconciliation:**
   - If multiple documents contain AcroForm fields, detect naming collisions.
   - Rename colliding fields by prefixing the document index (`doc1_FieldName`) to prevent cross-document value synchronization.
6. **Serialization & Optimization:**
   - Save merged document using garbage collection, object deduplication, and stream deflation:
     `doc.save(output_path, garbage=4, deflate=True, clean=True)`.
7. **Recommended Implementation:** **PyMuPDF (`fitz`)** for blazingly fast in-memory page tree concatenation; fallback to **pikepdf** if advanced incremental repair or low-level cross-reference stitching is needed.

---

### 2. Split PDF Workflow
```
Input: Single PDF file path, split configuration (mode, ranges, fixed_interval, merge_after)
Output: Single PDF (if merge_after is True) or list of generated PDFs packaged in a ZIP archive
```
1. **Validation:** Ensure input is valid PDF; determine total page count $P$.
2. **Range Normalization:**
   - Parse range string (e.g., `"1-3, 5, 7-10"`).
   - Convert 1-based page indices to 0-based index tuples: `[(0, 2), (4, 4), (6, 9)]`.
   - Validate that all page indices satisfy $0 \le i < P$.
3. **Decomposition Execution:**
   - **Mode: Custom Ranges:** For each range tuple $(s, e)$, instantiate a new document and insert pages from index $s$ to $e$.
   - **Mode: Fixed Interval ($N$):** Chunk document pages into slices of length $N$: $[0..N-1], [N..2N-1], \dots$
   - **Mode: Burst / Extract Pages:** Create single-page documents for each specified page.
4. **Packaging / Merge-After:**
   - If `merge_after=True`: Concatenate the selected page sub-documents into a single output document.
   - If `merge_after=False`: Save individual sub-documents into a temporary working folder and compress them into a standard `.zip` archive using Python's `zipfile` module with `ZIP_DEFLATED`.
5. **Recommended Implementation:** **PyMuPDF (`fitz`)** due to sub-millisecond page slicing via `doc.select()` and `doc.insert_pdf()`.

---

### 3. Compress PDF Workflow
```
Input: PDF file, compression_level ('extreme', 'recommended', 'low')
Output: Optimized, smaller PDF file
```
1. **Inspection & Strategy Selection:**
   - Open PDF with `pikepdf.Pdf.open()`.
   - Inspect `/XObject` dictionaries for image streams.
   - Determine target image parameters based on `compression_level`:
     - **Extreme:** Max DPI = 72, JPEG quality = 40, grayscale conversion if color count is negligible.
     - **Recommended:** Max DPI = 144, JPEG quality = 72, strip metadata.
     - **Low:** Max DPI = 200, JPEG quality = 85.
2. **Raster Stream Downsampling:**
   - Iterate over all `/XObject` items where `/Subtype == '/Image'`.
   - If image resolution exceeds target DPI:
     - Decode raw raster bytes into a PIL `Image`.
     - Calculate scaling factor: $\text{scale} = \text{target\_dpi} / \text{original\_dpi}$.
     - Resample image using Lanczos filtering (`Image.Resampling.LANCZOS`).
     - Re-encode to JPEG (for RGB/Grayscale) or CCITTFaxDecode (monochrome).
     - Replace stream bytes and update `/Width`, `/Height`, and `/Filter` keys in the PDF image dictionary.
3. **Font & Stream Optimization:**
   - Strip unreferenced objects and orphaned streams.
   - Compress all uncompressed streams with FlateDecode.
   - If extreme: Strip embedded font programs where standard 14 PostScript font metrics match.
4. **Serialization:**
   - Save via `pikepdf` with `recompress_flate=True`, `object_stream_mode=pikepdf.ObjectStreamMode.generate`.
5. **Recommended Implementation:** Hybrid pipeline: **pikepdf** for stream dictionary manipulation + **Pillow** for image downsampling; or **Ghostscript (`gs -sDEVICE=pdfwrite -dPDFSETTINGS=/screen|/ebook|/printer`)** for high-volume enterprise throughput.

---

### 4. PDF to Word Workflow (`pdf_to_word`)
```
Input: PDF file, ocr flag (0 or 1)
Output: Microsoft Word document (.docx)
```
1. **Pre-flight & Mode Detection:**
   - Inspect document for text density. If character count per page $< 50$ and `ocr=0`, auto-flag for OCR fallback.
2. **Structural Element Parsing:**
   - If `ocr=0`: Utilize `pdf2docx.Converter`.
   - Parse character bounding boxes, font attributes (size, weight, italic, color).
   - Group characters into words, lines, and paragraph blocks based on horizontal baseline proximity and inter-word whitespace.
   - Detect table bounding boxes using horizontal and vertical ruling lines. Construct a cell grid matrix and extract text within each cell.
   - Extract inline and floating images; calculate placement coordinates.
3. **Word OpenXML Synthesis:**
   - Generate standard Word document structure (`<w:document>`).
   - Map text blocks into Word paragraphs (`<w:p>`) and text runs (`<w:r>`).
   - Map tables into Word tables (`<w:tbl>`) with explicit column widths and cell borders.
   - Embed extracted images into `word/media/` and link via `<w:drawing>`.
4. **OCR Fallback (ocr=1):**
   - Rasterize pages at 300 DPI.
   - Run Tesseract OCR with HOCR or layout analysis output (`pytesseract.image_to_data`).
   - Synthesize paragraphs using detected text box geometries.
5. **Recommended Implementation:** **`pdf2docx`** for native digital PDFs; **`pytesseract` + `python-docx`** for OCR mode.

---

### 5. Word to PDF Workflow (`word_to_pdf`)
```
Input: Microsoft Word file (.doc, .docx)
Output: Standard PDF document (.pdf)
```
1. **Sanitization:** Check file magic bytes (`PK\x03\x04` for DOCX, `\xD0\xCF\x11\xE0` for legacy DOC).
2. **Headless Office Conversion:**
   - Invoke headless LibreOffice in an isolated sandbox:
     ```bash
     soffice --headless --convert-to pdf --outdir /tmp/workspace /tmp/workspace/document.docx
     ```
3. **Post-Processing & Linearization:**
   - Read generated PDF. Ensure all fonts and margins match the source layout.
   - Linearize output for fast web viewing via `qpdf --linearize`.
4. **Recommended Implementation:** **LibreOffice Headless** managed via subprocess or python wrapper (`unoconv` / `docx2pdf` on Windows).

---

### 6. PDF to PowerPoint Workflow (`pdf_to_powerpoint`)
```
Input: PDF file
Output: Microsoft PowerPoint presentation (.pptx)
```
1. **Slide Initialization:**
   - Determine PDF page aspect ratio (4:3 or 16:9).
   - Instantiate a new presentation via `python-pptx` with matching slide dimensions (`prs.slide_width`, `prs.slide_height`).
2. **Page Content Extraction (per page):**
   - Render page vector/raster background or extract background image.
   - Add slide using blank layout.
   - Place background graphic or set background fill.
   - Extract text spans with coordinates: `page.get_text("blocks")` via PyMuPDF.
   - For each block, add a text box shape (`slide.shapes.add_textbox(left, top, width, height)`).
   - Format text runs with matched font size, bold/italic styles, and RGB color.
3. **Serialization:** Save `.pptx` presentation.
4. **Recommended Implementation:** **PyMuPDF (`fitz`)** for coordinate extraction + **`python-pptx`** for slide assembly.

---

### 7. PowerPoint to PDF Workflow (`powerpoint_to_pdf`)
```
Input: PowerPoint file (.ppt, .pptx)
Output: Standard PDF document (.pdf)
```
1. **Validation:** Check PPT/PPTX structure.
2. **Headless Execution:**
   - Execute `soffice --headless --convert-to pdf:impress_pdf_Export document.pptx`.
3. **Validation:** Verify page count matches slide count.
4. **Recommended Implementation:** **LibreOffice Headless**.

---

### 8. PDF to Excel Workflow (`pdf_to_excel`)
```
Input: PDF file, ocr flag (0 or 1)
Output: Microsoft Excel workbook (.xlsx)
```
1. **Table Detection:**
   - Open PDF with `pdfplumber`.
   - For each page, invoke `page.extract_tables()`.
   - Algorithm analyzes horizontal and vertical lines (lattice mode) or word alignments (stream mode).
2. **Cell Normalization:**
   - Clean extracted text strings: strip trailing whitespace, normalize linebreaks within cells.
   - Type inference: Parse numeric values (`1,234.56` -> float), percentages (`45%` -> float 0.45), dates (`YYYY-MM-DD`).
3. **Workbook Generation:**
   - Instantiate `openpyxl.Workbook()`.
   - Create worksheets per table or per PDF page.
   - Populate cells with typed values, apply basic borders and header styling.
4. **Recommended Implementation:** **`pdfplumber`** for table extraction + **`openpyxl`** for XLSX serialization.

---

### 9. Excel to PDF Workflow (`excel_to_pdf`)
```
Input: Excel workbook (.xls, .xlsx)
Output: Standard PDF document (.pdf)
```
1. **Validation:** Verify Excel workbook format.
2. **Headless Execution:**
   - Execute `soffice --headless --convert-to pdf:calc_pdf_Export --outdir /tmp spreadsheet.xlsx`.
   - Calc renders sheets respecting defined print areas, column widths, and pagination settings.
3. **Recommended Implementation:** **LibreOffice Headless**.

---

### 10. Edit PDF Workflow (`edit_pdf`)
```
Input: Original PDF file, JSON array of canvas annotation elements
Output: Modified PDF with burned-in content
```
1. **Coordinate Space Mapping:**
   - Web canvas coordinates: origin $(0,0)$ at top-left, scaled by client viewport zoom factor $Z$.
   - PDF coordinate space: origin $(0,0)$ at bottom-left, units in points ($1/72$ inch).
   - Transform formula:
     $$x_{\text{pdf}} = x_{\text{canvas}} \times \frac{\text{page\_width}}{\text{canvas\_width}}$$
     $$y_{\text{pdf}} = \left(\text{canvas\_height} - y_{\text{canvas}} - \text{height}_{\text{element}}\right) \times \frac{\text{page\_height}}{\text{canvas\_height}}$$
2. **Element Injection via PyMuPDF:**
   - **Text:** `page.insert_text((x, y), text, fontsize=size, fontname="helv", color=rgb)`.
   - **Shapes (Rectangles, Ellipses):** `shape = page.new_shape()`; `shape.draw_rect(rect)`; `shape.finish(fill=fill_color, color=stroke_color, width=stroke_width)`; `shape.commit()`.
   - **Images:** `page.insert_image(rect, filename=image_path)`.
   - **Freehand Drawings:** Vector polyline sequences drawn via `shape.draw_polyline(points)`.
3. **Stream Burn-in:** Commit changes to the page's `/Contents` stream so that annotations become permanent, non-detachable elements.
4. **Recommended Implementation:** **PyMuPDF (`fitz`)**.

---

### 11. PDF to JPG Workflow (`pdf_to_jpg`)
```
Input: PDF file, mode ('pages' or 'extract'), dpi (default 150)
Output: Single JPG or ZIP of JPG images
```
1. **Mode 1: Pages (Rasterization):**
   - Open PDF with `fitz.open()`.
   - Calculate zoom matrix: $\text{scale} = \text{dpi} / 72$. `mat = fitz.Matrix(scale, scale)`.
   - For each page:
     - Render pixmap: `pix = page.get_pixmap(matrix=mat, alpha=False)`.
     - Save as JPEG: `pix.save(f"page_{i+1}.jpg")`.
2. **Mode 2: Extract (Raw Embedded Images):**
   - Inspect page `/XObject` dictionaries for `/Subtype /Image`.
   - Extract raw byte streams directly without decompression/recompression artifacts:
     `image = doc.extract_image(xref)`.
   - Write out raw image binary with original extension (`.png`, `.jpeg`, `.tiff`).
3. **Output Packaging:** If page count $> 1$, package images into `.zip`.
4. **Recommended Implementation:** **PyMuPDF (`fitz`)**.

---

### 12. JPG to PDF Workflow (`jpg_to_pdf`)
```
Input: List of image files, orientation ('portrait'/'landscape'/'auto'), pagesize ('A4'/'fit'/'letter'), margin (0, 20, 40)
Output: Combined PDF document
```
1. **Canvas Dimension Calculation:**
   - Standard A4 points: $595.28 \times 841.89$ pt.
   - Letter points: $612 \times 792$ pt.
   - If `pagesize='fit'`: Page points equal image pixel dimensions divided by resolution.
2. **Image Sizing & Placement:**
   - For each image, determine width $W_{\text{img}}$ and height $H_{\text{img}}$.
   - Compute available page area:
     $$W_{\text{avail}} = W_{\text{page}} - 2 \times \text{margin}, \quad H_{\text{avail}} = H_{\text{page}} - 2 \times \text{margin}$$
   - Calculate uniform aspect-ratio scale:
     $$s = \min\left(\frac{W_{\text{avail}}}{W_{\text{img}}}, \frac{H_{\text{avail}}}{H_{\text{img}}}\right)$$
   - Calculate centered bounding rectangle coordinates.
3. **PDF Generation:**
   - Insert page into `fitz.open()`.
   - Draw image stream into the calculated bounding box: `page.insert_image(rect, filename=img_path)`.
4. **Recommended Implementation:** **Pillow (`PIL.Image`)** + **PyMuPDF (`fitz`)**.

---

### 13. Sign PDF Workflow (`sign_pdf`)
```
Input: PDF file, signature parameters (visual stamp, signer metadata, optional X.509 cert)
Output: Digitally or electronically signed PDF
```
1. **Visual Electronic Signature:**
   - Convert signature drawing/image to transparent PNG.
   - Insert signature image at user-specified coordinates `(x, y)` on target page.
2. **Cryptographic Digital Signature (PAdES):**
   - Load signing certificate (PKCS#12 or PEM private key + X.509 certificate chain).
   - Create incremental update revision (ensures original document remains tamper-evident).
   - Construct `/ByteRange` dictionary allocating a hole for the DER-encoded PKCS#7 / CMS signature token.
   - Compute SHA-256 hash across document bytes excluding the signature hole.
   - Sign hash with private key, embed timestamp token (RFC 3161), and inject signature into the byte stream.
3. **Recommended Implementation:** **PyMuPDF** for visual stamp placement; **`pyHanko`** for standards-compliant cryptographic PAdES digital signing.

---

### 14. Watermark PDF Workflow (`watermark_pdf`)
```
Input: PDF file, watermark settings (text/image, position, opacity, rotation, layer)
Output: Watermarked PDF
```
1. **Target Coordinate Calculation:**
   - Nine-grid alignment: Top-Left, Top-Center, Top-Right, Center-Left, Center, Center-Right, Bottom-Left, Bottom-Center, Bottom-Right.
   - Adjust position using `horizontal_adjustment` and `vertical_adjustment` points.
2. **Text Watermark Rendering:**
   - Configure opacity using PDF Extended Graphic State (`/ExtGState` with `/ca` or `/CA`).
   - Draw rotated text run using `page.insert_text(point, text, fontsize=size, rotate=angle, color=color, fill_opacity=opacity)`.
   - If `mosaic=True`: Repeat text across a 3x3 diagonal grid.
3. **Image Watermark Rendering:**
   - Draw image with opacity state into target rectangle.
4. **Layer Ordering:**
   - If `layer='above'`: Append graphics operators to the end of the page `/Contents` stream.
   - If `layer='below'`: Prepend graphics operators before existing content streams.
5. **Recommended Implementation:** **PyMuPDF (`fitz`)**.

---

### 15. Rotate PDF Workflow (`rotate_pdf`)
```
Input: PDF file, rotation specification (global angle or per-page map)
Output: Rotated PDF
```
1. **Page Tree Traversal:**
   - Open PDF with `pikepdf.Pdf.open()` or `fitz.open()`.
   - For each targeted page index:
     - Read current rotation angle: $\theta_{\text{curr}} = \text{page.rotation}$.
     - Add requested rotation $\theta_{\text{req}} \in \{90, 180, 270\}$.
     - Set new angle: $\theta_{\text{new}} = (\theta_{\text{curr}} + \theta_{\text{req}}) \pmod{360}$.
     - Update page dictionary key `/Rotate = \theta_{\text{new}}`.
2. **Fast In-Place Save:** Document structure and streams are untouched; only integer dictionary keys are modified, completing in $< 10\text{ ms}$.
3. **Recommended Implementation:** **PyMuPDF (`fitz`)** or **pikepdf**.

---

### 16. HTML to PDF Workflow (`html_to_pdf`)
```
Input: URL string or raw HTML, options (view_width, page_size, orientation, single_page)
Output: High-fidelity PDF
```
1. **Browser Session Allocation:**
   - Launch headless Chromium via Playwright:
     `browser = await playwright.chromium.launch(headless=True)`.
   - Create isolated context with specified viewport: `viewport={'width': view_width, 'height': 800}`.
2. **Page Navigation & Sanitization:**
   - Navigate to URL: `await page.goto(url, wait_until='networkidle')`.
   - If `block_ads`: Intercept and abort requests matching ad/tracker patterns.
   - If `remove_popups`: Inject JavaScript to remove modal backdrops, cookie banners, and sticky popups:
     ```javascript
     document.querySelectorAll('[class*="cookie"], [class*="modal"], [id*="banner"]').forEach(el => el.remove());
     ```
3. **PDF Generation:**
   - If `single_page=True`: Measure scroll height `h = document.body.scrollHeight`. Generate PDF with custom dimensions `width=view_width, height=h`.
   - If standard paginated: Generate PDF with `format=page_size`, `landscape=(orientation=='landscape')`, `print_background=True`.
4. **Recommended Implementation:** **Playwright (Python)**.

---

### 17. Unlock PDF Workflow (`unlock_pdf`)
```
Input: Encrypted PDF file, optional password string
Output: Unencrypted, restriction-free PDF
```
1. **Inspection:**
   - Open with `pikepdf.Pdf.open(input_path, password=password)`.
   - If only restricted by Owner password, `pikepdf` automatically decrypts the document using an empty password.
   - If User encrypted and password is valid, document streams are decrypted.
2. **Decryption Serialization:**
   - Save document via `doc.save(output_path)`.
   - The `/Encrypt` dictionary is omitted from the PDF trailer, permanently removing all access restrictions and password prompts.
3. **Recommended Implementation:** **pikepdf (`qpdf`)**.

---

### 18. Protect PDF Workflow (`protect_pdf`)
```
Input: PDF file, user_password, owner_password, permission flags
Output: AES-256 encrypted PDF
```
1. **Encryption Configuration:**
   - Define standard permissions: `pikepdf.Permissions(accessibility=True, extract=False, print_highres=True)`.
   - Instantiate AES-256 encryption handler:
     ```python
     encryption = pikepdf.Encryption(
         user=user_pwd,
         owner=owner_pwd,
         allow=permissions,
         aes=True,
         R=6  # PDF 1.7 / 2.0 AES-256
     )
     ```
2. **Serialization:** Save document with encryption handler: `doc.save(output_path, encryption=encryption)`.
3. **Recommended Implementation:** **pikepdf (`qpdf`)**.

---

### 19. Organize PDF Workflow (`organize_pdf`)
```
Input: One or more PDF files, JSON array of page layout operations [{file_idx, page_idx, rotation}]
Output: Re-ordered and sanitized PDF
```
1. **Source Document Preparation:** Open all source documents in an indexed dictionary.
2. **Target Assembly:**
   - Create new empty target document.
   - For each operation in the page array:
     - Copy source page from document `file_idx` at `page_idx`.
     - Apply rotation $\theta$.
     - Insert into target document.
3. **Serialization:** Save with garbage collection and stream deduplication.
4. **Recommended Implementation:** **PyMuPDF (`fitz`)**.

---

### 20. PDF to PDF/A Workflow (`pdf_to_pdfa`)
```
Input: Standard PDF file, conformance ('pdfa-1b', 'pdfa-2b')
Output: ISO 19005 compliant PDF/A file
```
1. **Ghostscript Conversion Pipeline:**
   - Use Ghostscript with the `pdfwrite` device and `PDFA-2` definition:
     ```bash
     gs -dPDFA=2 -dBATCH -dNOPAUSE -dNOOUTERSAVE \
        -sProcessColorModel=DeviceRGB \
        -sDEVICE=pdfwrite \
        -sPDFACompatibilityPolicy=1 \
        -sOutputFile=output.pdf \
        PDFA_def.ps input.pdf
     ```
2. **Compliance Verification:**
   - Embeds standard sRGB ICC profile.
   - Embeds font programs for all text glyphs.
   - Generates conforming XMP metadata.
3. **Recommended Implementation:** **Ghostscript** or **OCRmyPDF (with `--pdfa-image-compression`)**.

---

### 21. Repair PDF Workflow (`repair_pdf`)
```
Input: Damaged, corrupt, or truncated PDF file
Output: Repaired, structurally valid PDF
```
1. **QPDF Structural Repair:**
   - Run `qpdf` salvage engine:
     ```bash
     qpdf --repair-file corrupt.pdf repaired.pdf
     ```
   - Scans byte stream, locates object boundaries (`\d+ \d+ obj`), reconstructs corrupted `/Pages` tree, and generates a clean xref table.
2. **PyMuPDF Fallback:**
   - If QPDF fails, attempt stream salvage via `fitz.open("pdf", corrupt_bytes)`. PyMuPDF parses partial stream contents and rewrites trailer dictionaries.
3. **Recommended Implementation:** **pikepdf / qpdf** primary; **PyMuPDF** fallback.

---

### 22. Page Numbers Workflow (`page_numbers`)
```
Input: PDF file, template text ('{n}', 'Page {n} of {p}'), positioning, margin, font settings
Output: Numbered PDF
```
1. **Total Page Count:** Determine total pages $P$.
2. **Page Iteration:**
   - For page index $i \in [0, P-1]$:
     - Current page number $n = i + \text{starting\_number}$.
     - Skip if `first_cover=True` and $i == 0$.
     - Synthesize string: template.replace("{n}", str(n)).replace("{p}", str(P)).
     - Determine coordinate position $(x, y)$ based on `vertical_position` (top/bottom) and `horizontal_position` (left/center/right).
     - If `facing_pages=True` and $i$ is odd: alternate margin position for booklet printing.
     - Stamp text: `page.insert_text(point, text, fontname="helv", fontsize=size, color=color)`.
3. **Recommended Implementation:** **PyMuPDF (`fitz`)**.

---

### 23. Scan to PDF Workflow (`scan_pdf`)
```
Input: Mobile or webcam photos of documents
Output: Clean, straightened, contrast-enhanced PDF
```
1. **Image Pre-processing:**
   - Load image via OpenCV (`cv2`).
   - Convert to grayscale, apply Gaussian blur, detect edges via Canny (`cv2.Canny`).
2. **Document Contour Detection & Dewarping:**
   - Find largest 4-point contour (`cv2.findContours`).
   - Compute perspective transform matrix (`cv2.getPerspectiveTransform`) to unwarp perspective distortion.
3. **Adaptive Contrast Enhancement:**
   - Apply adaptive thresholding (`cv2.adaptiveThreshold`) or fast bilateral filtering to clean background shadow and whiten paper.
4. **PDF Assembly:** Save processed image frames into A4 PDF pages.
5. **Recommended Implementation:** **OpenCV (`cv2`)** + **Pillow** + **PyMuPDF**.

---

### 24. OCR PDF Workflow (`ocr_pdf`)
```
Input: Scanned / image-only PDF file, languages ['eng', ...]
Output: Searchable sandwich PDF (original image + invisible text layer)
```
1. **OCRmyPDF Pipeline:**
   - Execute OCRmyPDF engine:
     ```bash
     ocrmypdf -l eng+hin --deskew --clean --output-type pdfa input.pdf output_searchable.pdf
     ```
2. **Internal Operation:**
   - Decomposes PDF pages into high-resolution images.
   - Executes Tesseract OCR with LSTM neural net models.
   - Injects invisible text glyphs directly above the underlying scan image matching font size and line baseline.
3. **Recommended Implementation:** **`ocrmypdf`** (Python wrapper around Tesseract and QPDF).

---

### 25. Compare PDF Workflow (`compare_pdf`)
```
Input: Document A (original.pdf) and Document B (modified.pdf)
Output: Visual and textual comparison report PDF
```
1. **Textual Diff Analysis:**
   - Extract text spans from both documents: `doc_a.get_text("words")`, `doc_b.get_text("words")`.
   - Run diff algorithm (Python `difflib.SequenceMatcher`) to classify words into Added, Removed, or Unchanged.
2. **Visual Pixel Diff Analysis:**
   - Rasterize paired pages at 150 DPI to numpy pixel arrays.
   - Calculate absolute difference: $\text{diff} = |\text{img}_A - \text{img}_B|$.
   - Highlight deletions with red translucent overlay; highlight additions with green overlay.
3. **Report Compilation:** Output side-by-side or overlay comparison document.
4. **Recommended Implementation:** **PyMuPDF (`fitz`)** + **Pillow / OpenCV** + **`difflib`**.

---

### 26. Redact PDF Workflow (`redact_pdf`)
```
Input: PDF file, redaction coordinates or search queries/regex
Output: Irreversibly redacted PDF
```
1. **Target Identification:**
   - Manual: Use client-supplied coordinates `(x, y, w, h)`.
   - Text Search / Regex: Locate coordinates via `page.search_for(term)`.
   - Smart Redaction: Match regex patterns for SSN (`\d{3}-\d{2}-\d{4}`), email (`[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+`), credit cards.
2. **True Redaction Execution:**
   - Add redaction annotation: `annot = page.add_redact_annot(rect, fill=(0, 0, 0))`.
   - Apply redactions: `page.apply_redactions()`.
   - PyMuPDF permanently clips and removes underlying text characters, vector strokes, and raster pixels within the bounding box. Text cannot be recovered by copy-paste or stream decompression.
3. **Metadata Sanitization:** Wipe document Info dictionary and XML metadata.
4. **Recommended Implementation:** **PyMuPDF (`fitz`)**.

---

### 27. Crop PDF Workflow (`crop_pdf`)
```
Input: PDF file, crop coordinates {x, y, width, height}, page_mode ('all' or 'current')
Output: Cropped PDF
```
1. **Coordinate Validation:** Ensure crop box lies within current `/MediaBox`.
2. **CropBox Assignment:**
   - Open with `fitz.open()`.
   - For targeted pages: `page.set_cropbox(fitz.Rect(x, y, x + width, y + height))`.
3. **Serialization:** Save modified PDF.
4. **Recommended Implementation:** **PyMuPDF (`fitz`)**.

---

### 28. PDF Forms Workflow (`pdf_forms`)
```
Input: PDF file with interactive form fields, field values dictionary
Output: Populated interactive PDF or flattened static PDF
```
1. **Field Discovery & Matching:**
   - Iterate through document interactive widgets via `page.widgets()`.
   - Match widget field names against the submitted dictionary keys.
2. **Value Assignment:**
   - Text fields: `widget.field_value = "Value"`.
   - Checkboxes: `widget.field_value = True / False`.
   - Radio buttons: Set active choice value.
   - Call `widget.update()` to regenerate standard appearance streams (`/AP`).
3. **Flattening (if requested):**
   - If flattening is enabled, convert widget appearances into static vector page content and purge `/AcroForm` catalog entries.
4. **Recommended Implementation:** **PyMuPDF (`fitz`)** or **pikepdf**.
