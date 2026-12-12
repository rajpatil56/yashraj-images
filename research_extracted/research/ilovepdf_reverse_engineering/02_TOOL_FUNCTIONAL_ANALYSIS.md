# 02 — Tool Functional Analysis & Behavioral Specifications

This document defines the functional behavior, user-facing parameter specifications, defaults, page selection mechanics, validation constraints, and edge-case handling for all 28 PDF tools.

---

## 1. Unified Architectural Patterns Across All Tools

Across the entire suite, iLovePDF enforces consistent functional behaviors:

1. **Client-Side File Discovery & Pre-flight:**
   - On file selection via Plupload (file picker or HTML5 drag-and-drop), the browser immediately checks MIME types and extensions.
   - For multi-file tools (Merge, JPG to PDF, Rotate), thumbnails are rendered asynchronously in-browser using a client-side Web Worker running a stripped version of `pdf.js`.
   - File order can be modified dynamically via dragging cards in the UI.

2. **File Packaging Logic (`output_filename` vs `packaged_filename`):**
   - **Single Output Document:** When the result of a tool is a single file, it is named using the pattern `{output_filename}.pdf` (defaulting to `{filename}_{tool_suffix}.pdf`).
   - **Multi-File Archive:** When a tool generates multiple files (e.g. Split to separate pages, PDF to JPG where multiple pages become images), files are automatically compressed on the server into a standard ZIP archive named `{packaged_filename}.zip`.

3. **Page Range Syntax Rules:**
   - Supported range strings: `"all"`, `"1"`, `"1-5"`, `"1,3,5"`, `"1-3,5-7,10"`, or inverted selection `"2-end"`.
   - Page indices are strictly 1-based in user interfaces and converted to 0-based integers in backend processing engines.

---

## 2. Deep Functional Analysis by Tool

### 1. Merge PDF
- **Purpose:** Combines multiple distinct PDF documents into a single unified PDF file.
- **Accepted Inputs:** `.pdf` (MIME: `application/pdf`). Minimum 2 files, maximum 25 files (free tier). Max total size: 100 MB.
- **Output:** A single `.pdf` named `ilovepdf_merged.pdf` (or custom name).
- **User Settings:**
  - File order (draggable card sequence).
  - Optional individual file page ranges (e.g., File 1: pages 1-3, File 2: all).
- **Default Parameters:** `{"output_filename": "ilovepdf_merged"}`.
- **Validation Rules:**
  - Every uploaded file must start with `%PDF-` magic bytes.
  - Files cannot be encrypted with an unknown User password.
  - If a file is password-protected, the UI triggers an inline modal requesting the password prior to processing.
- **Processing Sequence:**
  1. Open each PDF in specified order.
  2. Validate encryption status; decrypt using supplied passwords if needed.
  3. Traverse page trees; copy page dictionaries and content streams.
  4. Merge Document Outlines (bookmarks), recalculating destination pointers to avoid invalid page jumps.
  5. Merge Form Fields (AcroForm), deduplicating field names if collisions occur (e.g. appending `_1`, `_2`).
  6. Rebuild unified cross-reference table (`xref`) and save optimized PDF.
- **Edge Cases:**
  - One input has mixed portrait and landscape pages: All page orientations and MediaBoxes must be preserved as-is.
  - Merging documents with conflicting PDF versions (e.g., PDF 1.4 and PDF 1.7): Output PDF version is elevated to the highest version present.
  - Circular or deeply nested outline structures: Handled cleanly without recursion limits.

---

### 2. Split PDF
- **Purpose:** Deconstructs a single PDF file into smaller individual files or extracts selected page sets.
- **Accepted Inputs:** 1 `.pdf` file up to 100 MB.
- **Output:** Either a single `.pdf` (if extracting to one file) or a `.zip` archive containing multiple `.pdf` files.
- **Modes & Settings:**
  1. **Split by Range (Custom Ranges):** User defines one or more ranges (e.g., Range 1: 1-5, Range 2: 6-10).
     - Option: `merge_after_ranges` (Boolean) — if `true`, all ranges are concatenated into one downloadable PDF.
  2. **Split by Fixed Range:** Splits the document at every $N$ pages (e.g., every 2 pages produces files with pages 1-2, 3-4, 5-6).
  3. **Extract Pages:** User selects individual pages (e.g., pages 1, 3, 5).
     - Option: `merge_after_extract` — extracts into one combined PDF or multiple single-page PDFs.
  4. **Remove Pages:** Shortcut mode that extracts all pages *except* the selected pages.
- **Default Parameters:**
  `{"split_mode": "ranges", "fixed_range": 1, "merge_after_ranges": false, "output_filename": "{filename}", "packaged_filename": "ilovepdf_split"}`.
- **Validation Rules:** Range indices must be $\ge 1$ and $\le \text{total\_pages}$. Ranges must not have syntax errors.
- **Edge Cases:** Single-page PDF input (splitting disabled or no-op); out-of-order ranges (e.g., `5-2` rejected or normalized to `2-5`).

---

### 3. Compress PDF
- **Purpose:** Minimizes the byte size of a PDF while maintaining legible text and graphics.
- **Accepted Inputs:** Up to 2 `.pdf` files, max 200 MB total.
- **Output:** Compressed `.pdf` file(s).
- **User Settings (`compression_level`):**
  1. **Extreme Compression:** High compression, lower visual quality. Downsamples color/grayscale images to 72 DPI (JPEG quality ~30-40). Re-encodes monochrome images using JBIG2/CCITT Group 4. Flattens transparency and strips embedded fonts where standard system fonts match.
  2. **Recommended Compression (Default):** Optimal balance. Downsamples color/grayscale images to 144–150 DPI (JPEG quality ~70-75). Strips metadata, unreferenced objects, thumbnails, and private application data. Compresses content streams with FlateDecode.
  3. **Low Compression:** Minimal compression, highest quality. Downsamples only images exceeding 300 DPI to 200–240 DPI (JPEG quality ~85-90). Preserves all embedded font subsets and metadata.
- **Default Parameters:** `{"compression_level": "recommended", "output_filename": "{filename}_compressed", "packaged_filename": "ilovepdf_compressed"}`.
- **Validation Rules:** Document must not be encrypted (or must be decrypted prior to compression). Files that are already optimally compressed return a notification indicating no further reduction was possible without quality degradation.

---

### 4. PDF to Word (`pdf_to_word`)
- **Purpose:** Converts PDF documents into editable Microsoft Word documents (`.docx`).
- **Accepted Inputs:** 1 `.pdf` file up to 15 MB.
- **Output:** 1 `.docx` document.
- **Settings:**
  - `convert_to`: `"docx"` (default).
  - `ocr`: `0` (Standard digital PDF conversion) or `1` (OCR mode for scanned documents).
- **Processing Sequence:**
  1. Detect if the PDF contains selectable text or pure raster images.
  2. In Standard Mode: Extract font metrics, character spans, bounding boxes, line baselines, and paragraph boundaries.
  3. Detect multi-column text layouts, headers, footers, and table boundaries.
  4. Synthesize native Word OpenXML elements (`<w:p>`, `<w:r>`, `<w:tbl>`, `<w:drawing>`).
  5. In OCR Mode: Rasterize pages at 300 DPI, run Tesseract OCR engine, detect word bounding boxes, and reconstruct Word paragraphs.
- **Output Quality:** High typography matching, editable tables with preserved cell borders, and inline graphics.

---

### 5. Word to PDF (`word_to_pdf`)
- **Purpose:** Converts Microsoft Word files into standardized PDF documents.
- **Accepted Inputs:** `.doc`, `.docx` files up to 15 MB.
- **Output:** 1 `.pdf` document.
- **Settings:** Default output filename `{filename}.pdf`.
- **Processing Engine:** Headless LibreOffice (`soffice --headless --convert-to pdf`).
- **Validation Rules:** Verified Microsoft Office Compound File Binary (DOC) or ZIP/OpenXML package (DOCX) containing `word/document.xml`.
- **Edge Cases:** Documents with embedded macros (macros ignored), custom third-party fonts (fallback to system metric-compatible fonts such as Liberation Serif / DejaVu Sans).

---

### 6. PDF to PowerPoint (`pdf_to_powerpoint`)
- **Purpose:** Converts PDF slides or pages into editable Microsoft PowerPoint presentations (`.pptx`).
- **Accepted Inputs:** 1 `.pdf` file up to 15 MB.
- **Output:** 1 `.pptx` presentation.
- **Settings:** `{"convert_to": "pptx", "ocr": 0, "output_filename": "{filename}"}`.
- **Processing Sequence:**
  1. Map each PDF page to an individual PowerPoint slide layout.
  2. Extract background raster images and place them as slide backgrounds or locked background shapes.
  3. Group text runs into structured text frames (`<p:sp>`) preserving font size, color, and approximate font family.
  4. Map PDF vector drawings into PPTX shapes.

---

### 7. PowerPoint to PDF (`powerpoint_to_pdf`)
- **Purpose:** Converts PowerPoint presentations into printable, non-editable PDF files.
- **Accepted Inputs:** `.ppt`, `.pptx` files up to 15 MB.
- **Output:** 1 `.pdf` file.
- **Processing Engine:** Headless LibreOffice converting Presentation ML to PDF.
- **Validation Rules:** Must validate PPTX package structure containing `ppt/presentation.xml`.

---

### 8. PDF to Excel (`pdf_to_excel`)
- **Purpose:** Extracts data tables from PDF documents and exports them into structured Excel workbooks (`.xlsx`).
- **Accepted Inputs:** 1 `.pdf` file up to 15 MB (max 300 pages).
- **Output:** 1 `.xlsx` workbook.
- **Settings:** `{"convert_to": "xlsx", "ocr": 0, "output_filename": "{filename}"}`.
- **Processing Sequence:**
  1. Identify table structures on each page using vector line intersections (explicit grid tables) or whitespace projection profiles (stream tables without borders).
  2. Extract text items within cell coordinates.
  3. Normalize cell values: cast numbers, percentages, and ISO dates to native Excel types.
  4. Write worksheets corresponding to PDF pages or detected distinct tables.

---

### 9. Excel to PDF (`excel_to_pdf`)
- **Purpose:** Renders Excel spreadsheets into paginated PDF documents.
- **Accepted Inputs:** `.xls`, `.xlsx` files up to 15 MB.
- **Output:** 1 `.pdf` file.
- **Processing Engine:** Headless LibreOffice Calc rendering with automatic page-break calculation and sheet scaling.

---

### 10. Edit PDF (`edit_pdf`)
- **Purpose:** Allows users to add text boxes, images, shapes, and freehand drawings on top of existing PDF pages.
- **Accepted Inputs:** 1 `.pdf` file up to 100 MB.
- **Output:** 1 modified `.pdf` file.
- **User Settings & Element Payload:**
  - Client sends JSON array of canvas annotation objects:
    ```json
    [
      {
        "type": "text",
        "page": 1,
        "x": 120.5,
        "y": 300.0,
        "width": 200,
        "height": 40,
        "text": "Approved",
        "fontSize": 18,
        "fontFamily": "Helvetica",
        "color": "#FF0000",
        "opacity": 1.0,
        "rotation": 0
      },
      {
        "type": "image",
        "page": 1,
        "x": 50,
        "y": 50,
        "width": 100,
        "height": 100,
        "server_filename": "upload_stamp_123.png"
      },
      {
        "type": "shape",
        "page": 2,
        "shape": "rectangle",
        "x": 100,
        "y": 200,
        "width": 300,
        "height": 150,
        "strokeColor": "#0000FF",
        "strokeWidth": 2,
        "fillColor": "#E0E0FF",
        "opacity": 0.5
      }
    ]
    ```
- **Processing Sequence:**
  1. Open target PDF.
  2. For each annotation element, calculate exact PDF point coordinates ($72\text{ pt/inch}$, origin at bottom-left vs web canvas top-left).
  3. Draw text, insert image XObjects, or construct vector paths into the page's `/Contents` stream.
  4. Save updated PDF without corrupting existing text or fonts.

---

### 11. PDF to JPG (`pdf_to_jpg`)
- **Purpose:** Converts PDF pages to JPG images or extracts all embedded images from the PDF.
- **Accepted Inputs:** Up to 2 `.pdf` files, max 25 MB total.
- **Output:** `.jpg` (if single page) or `.zip` containing all JPG images.
- **Modes:**
  1. `pdfjpg_mode: "pages"` (Default): Renders every page as an individual raster image at specified DPI (default 150 DPI; high quality 300 DPI).
  2. `pdfjpg_mode: "extract"`: Scans PDF page `/Resources /XObject` dictionaries for subtypes `/Image` and extracts the raw raster streams directly without re-rasterizing the page canvas.
- **Default Parameters:** `{"pdfjpg_mode": "pages", "dpi": "150", "output_filename": "{filename}_page", "packaged_filename": "ilovepdf_pages-to-jpg"}`.

---

### 12. JPG to PDF (`jpg_to_pdf`)
- **Purpose:** Combines one or multiple images into a structured PDF document.
- **Accepted Inputs:** Up to 20 image files (`.jpg`, `.jpeg`, `.png`, `.bmp`, `.tiff`), max 40 MB total.
- **Output:** 1 `.pdf` document.
- **User Settings:**
  - `orientation`: `"portrait"` (default) or `"landscape"` or `"auto"` (matches image aspect ratio).
  - `pagesize`: `"A4"` (default), `"fit"` (page size exactly equals image dimensions), or `"letter"`.
  - `margin`: `0` (no margin), `20` (small margin), or `40` (large margin).
  - `merge_after`: `true` (bundles all images into one PDF) or `false` (creates separate PDFs in a ZIP).
- **Default Parameters:** `{"orientation": "portrait", "pagesize": "A4", "margin": 0, "merge_after": true, "output_filename": "{filename}", "packaged_filename": "ilovepdf_jpg-to-pdf"}`.

---

### 13. Sign PDF (`sign_pdf`)
- **Purpose:** Provides electronic signatures (visual stamp of signature/initials) and cryptographic digital signatures.
- **Accepted Inputs:** Up to 3 `.pdf` files, max 50 MB total.
- **Output:** 1 signed `.pdf` file with optional audit trail certificate.
- **Modes:**
  1. **Self-Sign:** User draws, types, or uploads signature/initials/date stamp. The visual stamp is placed on selected coordinates.
  2. **Digital Certificate Signing:** The PDF is hashed and digitally signed using an X.509 private key certificate conforming to PAdES-B-LT, embedding cryptographic timestamps and revocation checks (OCSP/CRL).
- **Settings:** Coordinates `[x, y, page]`, signer identity string, visual signature graphic.

---

### 14. Watermark PDF (`watermark_pdf`)
- **Purpose:** Applies a persistent text or image watermark over or behind PDF pages.
- **Accepted Inputs:** Up to 2 `.pdf` files, max 100 MB total.
- **Output:** 1 watermarked `.pdf`.
- **User Settings:**
  - `mode`: `"text"` or `"image"`.
  - `text`: Text string (default `"iLovePDF"`).
  - `image_url` / `server_filename`: Image file reference.
  - `pages`: `"all"` or custom page ranges (e.g. `"1-3,5"`).
  - `vertical_position`: `"top"`, `"center"`, `"bottom"`.
  - `horizontal_position`: `"left"`, `"center"`, `"right"`.
  - `vertical_position_adjustment` / `horizontal_position_adjustment`: Numeric offset points.
  - `mosaic`: Boolean (if `true`, repeats watermark across a 3x3 diagonal grid on each page).
  - `rotation`: Angle in degrees (`0`, `45`, `90`, `180`, `270`, `315`).
  - `font_family`: Font name (default `"Arial Unicode MS"`).
  - `font_size`: Point size (default `"14"`).
  - `font_color`: Hex code (default `"#000000"`).
  - `transparency`: Percentage (`10%` to `100%`, default `"100%"`).
  - `layer`: `"above"` (foreground overlay) or `"below"` (background underlay behind text).
- **Default Parameters:** `{"mode": "image", "pages": "all", "vertical_position": "bottom", "horizontal_position": "center", "mosaic": false, "rotation": 0, "font_size": "14", "font_color": "#000000", "transparency": "100", "layer": "above", "output_filename": "{filename}_watermark", "packaged_filename": "ilovepdf_watermark"}`.

---

### 15. Rotate PDF (`rotate_pdf`)
- **Purpose:** Permanently rotates PDF pages in increments of 90 degrees.
- **Accepted Inputs:** Up to 20 `.pdf` files, max 100 MB total.
- **Output:** 1 rotated `.pdf` (or multiple files in ZIP).
- **User Settings:**
  - Global rotation: All pages rotated by $90^\circ$, $180^\circ$, or $270^\circ$ clockwise.
  - Per-page rotation: Array of individual page angles (e.g. page 1: 90, page 2: 0, page 3: 180).
- **Default Parameters:** `{"output_filename": "{filename}_rotated", "packaged_filename": "ilovepdf_rotated"}`.
- **Implementation Note:** Modifies the `/Rotate` integer attribute of each target page dictionary. Existing values are added modulo 360: $\text{new\_angle} = (\text{existing\_angle} + \text{requested\_angle}) \pmod{360}$.

---

### 16. HTML to PDF (`html_to_pdf`)
- **Purpose:** Converts a live webpage URL or raw HTML code into a formatted PDF document.
- **Accepted Inputs:** Valid HTTP/HTTPS URL string or HTML file upload.
- **Output:** 1 `.pdf` document.
- **User Settings:**
  - `url`: Target web address.
  - `view_width`: Viewport width in pixels (`1280` desktop, `1920` full HD, `375` mobile).
  - `page_size`: `"A4"`, `"Letter"`.
  - `page_orientation`: `"portrait"` or `"landscape"`.
  - `page_margin`: Margin size in mm/pt (`0`, `20`, `40`).
  - `single_page`: Boolean (if `true`, captures the entire scrollable height as a single continuous non-paginated PDF page).
  - `block_ads`: Boolean (blocks known ad tracking scripts before capture).
  - `remove_popups`: Boolean (injects DOM rules to hide cookie consent modals and sticky banners).
- **Processing Engine:** Headless Chromium via Playwright / Puppeteer with CSS `@media print` or `@media screen` rendering.

---

### 17. Unlock PDF (`unlock_pdf`)
- **Purpose:** Removes Owner restrictions (printing, copying, form-filling limits) and User encryption.
- **Accepted Inputs:** Up to 2 `.pdf` files, max 100 MB total.
- **Output:** Decrypted `.pdf` without password prompts or permission restrictions.
- **User Settings:**
  - `password`: Optional password string (required only if User-password protected; blank for Owner-only restrictions).
- **Processing Logic:**
  - If the document is restricted only by an Owner Password, modern decryption libraries (e.g., `pikepdf.open(..., password="")`) immediately remove encryption dictionaries and write out unencrypted object streams.
  - If User encrypted, client prompts for the decryption password, decrypts streams, and saves with `/Encrypt` dictionary omitted.

---

### 18. Protect PDF (`protect_pdf`)
- **Purpose:** Encrypts PDF documents with cryptographic passwords and granular security permissions.
- **Accepted Inputs:** Up to 2 `.pdf` files, max 100 MB total.
- **Output:** Password-encrypted `.pdf`.
- **User Settings:**
  - `password`: User password (required to open and view the document).
  - `owner_password`: Administrative password (required to edit security settings).
  - Permissions: Array of flags (printing allowed, copying text allowed, form filling allowed, annotation modifications allowed).
- **Default Parameters:** Standard AES-256 encryption (`R=6, V=5`) complying with PDF 1.7 / 2.0 specifications.
- **Default Settings:** `{"protect_password": null, "output_filename": "{filename}_protected", "packaged_filename": "ilovepdf_protected"}`.

---

### 19. Organize PDF (`organize_pdf`)
- **Purpose:** Visual page organizer allowing users to sort, reorder, delete, rotate, and insert pages across one or multiple PDFs.
- **Accepted Inputs:** Up to 5 `.pdf` files, max 100 MB total.
- **Output:** 1 newly assembled `.pdf`.
- **User Settings Payload:**
  Array of page descriptors:
  ```json
  [
    {"file": 0, "page": 3, "rotation": 0},
    {"file": 0, "page": 1, "rotation": 90},
    {"file": 1, "page": 2, "rotation": 0}
  ]
  ```
- **Processing Logic:** Allocates a new empty PDF document, iterates through the ordered descriptor list, extracts referenced pages, applies requested rotations, and serializes the new document.

---

### 20. PDF to PDF/A (`pdf_to_pdfa`)
- **Purpose:** Converts standard PDF documents into ISO 19005 compliant archiving documents.
- **Accepted Inputs:** 1 `.pdf` file up to 100 MB.
- **Output:** 1 compliant `.pdf` document.
- **User Settings:**
  - `conformance`: `"pdfa-1b"`, `"pdfa-2b"` (default), `"pdfa-2u"`, or `"pdfa-3b"`.
  - `allow_pdfa_downgrade`: `1` (permits fallback if specific conformance features fail validation).
- **Processing Sequence:**
  1. Embed all non-embedded standard system fonts (Helvetica, Times, Courier) as TrueType/OpenType font programs.
  2. Embed standardized ICC Output Intent color profile (e.g. sRGB or ISO Coated v2).
  3. Strip forbidden features: JavaScript actions, audio/video multimedia streams, external references, and encryption dictionaries.
  4. Write conforming XMP metadata packet with PDF/A identification schema.

---

### 21. Repair PDF (`repair_pdf`)
- **Purpose:** Reconstructs damaged, truncated, or syntactically corrupt PDF files.
- **Accepted Inputs:** 1 `.pdf` file up to 100 MB.
- **Output:** 1 recovered `.pdf` file.
- **Processing Sequence:**
  1. Read raw byte stream; scan for indirect object patterns (`\d+ \d+ obj ... endobj`).
  2. Salvage intact dictionary objects and uncompressed/compressed content streams.
  3. Rebuild missing or broken cross-reference table (`xref`) or cross-reference streams (`/Type /XRef`).
  4. Synthesize valid `/Root` catalog and `/Pages` tree if corrupted.
  5. Write linearized, error-free PDF output.

---

### 22. Page Numbers (`page_numbers`)
- **Purpose:** Injects standardized page number text across document pages.
- **Accepted Inputs:** Up to 2 `.pdf` files, max 100 MB total.
- **Output:** 1 `.pdf` file with stamped page numbers.
- **User Settings:**
  - `pages`: Page selection (e.g. `"all"`, `"2-end"`).
  - `facing_pages`: Boolean (if `true`, alternates outer margin placement for booklet printing).
  - `first_cover`: Boolean (if `true`, omits page number on cover page 1 and starts numbering on page 2).
  - `starting_number`: Integer (starting index, default `1`).
  - `vertical_position`: `"top"`, `"bottom"` (default).
  - `horizontal_position`: `"left"`, `"center"`, `"right"`.
  - `text`: Template string: `"{n}"` (e.g. `1`), `"Page {n}"`, `"Page {n} of {p}"` (where `{n}` is current page, `{p}` is total pages).
  - `font_family`, `font_size`, `font_color`.
- **Default Parameters:** `{"facing_pages": false, "first_cover": false, "pages": "all", "starting_number": 1, "vertical_position": "top", "horizontal_position": "center", "font_family": "Arial Unicode MS", "font_size": "14", "font_color": "#000000", "text": "{n}", "output_filename": "{filename}_pagenumber", "packaged_filename": "ilovepdf_pagenumber"}`.

---

### 23. Scan to PDF (`scan_pdf`)
- **Purpose:** Ingests images captured from mobile devices or webcams, optimizes document readability, and bundles them into a clean PDF.
- **Accepted Inputs:** Multiple raster image uploads (`.jpg`, `.png`).
- **Processing Steps:**
  1. Detect document quadrilaterals via edge detection.
  2. Perform perspective transformation (homography) to unwarp skewed scans.
  3. Apply adaptive thresholding to whiten grayish background paper and enhance black text contrast.
  4. Compile into A4 PDF pages with uniform orientation.

---

### 24. OCR PDF (`ocr_pdf`)
- **Purpose:** Converts scanned, image-only PDF pages into selectable, searchable documents.
- **Accepted Inputs:** 1 `.pdf` file up to 15 MB (max 50 pages).
- **Output:** 1 searchable `.pdf` document.
- **User Settings:**
  - `ocr_languages`: Array of ISO 639-2 codes (e.g. `["eng"]`, `["eng", "spa"]`, `["hin"]`).
  - `convert_to`: `"pdf"`.
- **Processing Sequence:**
  1. Inspect pages to determine whether selectable text already exists.
  2. For image-only pages, rasterize at 300 DPI.
  3. Execute Tesseract OCR engine to detect glyph coordinates and confidence scores.
  4. Inject an invisible text layer (render mode 3: neither fill nor stroke text) exactly aligned over the underlying raster scan.
  5. Preserve original raster visual fidelity while enabling full text selection, search, and copy-paste.

---

### 25. Compare PDF (`compare_pdf`)
- **Purpose:** Performs a side-by-side or overlay diff of two PDF document revisions.
- **Accepted Inputs:** Exactly 2 `.pdf` files up to 100 MB each.
- **Output:** 1 comparison report `.pdf` and interactive visual diff coordinates.
- **Processing Logic:**
  1. Align pages between Document A and Document B.
  2. Extract character streams; run Myers diff algorithm on words and sentences to identify added, modified, and deleted text.
  3. Rasterize paired pages at 150 DPI and compute absolute pixel difference matrices.
  4. Generate a composite PDF highlighting deletions in red and additions in green.

---

### 26. Redact PDF (`redact_pdf`)
- **Purpose:** Permanently and irreversibly removes confidential text, numbers, graphics, and metadata.
- **Accepted Inputs:** 1 `.pdf` file up to 400 MB.
- **Output:** 1 sanitized `.pdf` file.
- **User Settings:**
  - Manual Redaction Rectangles: Array of `[page, x, y, width, height]`.
  - Automated Smart Redaction: Array of categories (`["emails", "phone_numbers", "credit_cards", "dates", "ssn"]`).
  - Search Term Redaction: Regex or literal string queries.
  - Fill Color: Hex code (default `"#000000"`).
- **Processing Sequence:**
  1. Locate target text spans or bounding boxes.
  2. True Redaction: Cut and remove character glyphs from the `/Contents` stream; clip and erase raster pixels underneath the bounding box (not merely drawing an overlay box).
  3. Draw opaque fill rectangle over the redacted area.
  4. Purge PDF metadata (Author, Producer, Title, Keywords, XMP metadata).

---

### 27. Crop PDF (`crop_pdf`)
- **Purpose:** Trims unwanted margins or isolates specific regions of PDF pages.
- **Accepted Inputs:** 1 `.pdf` file up to 100 MB.
- **Output:** 1 cropped `.pdf` file.
- **User Settings:**
  - `page-mode`: `"all"` or `"current"`.
  - Coordinates: `{"x": 50, "y": 70, "width": 400, "height": 600}` in points.
- **Processing Logic:**
  - Updates the page's `/CropBox` (and optionally `/TrimBox` and `/BleedBox`) dictionary keys.
  - Content outside the crop box is visually hidden in PDF viewers without breaking document layout.

---

### 28. PDF Forms (`pdf_forms`)
- **Purpose:** Detects, creates, fills, and flattens interactive form fields.
- **Accepted Inputs:** 1 `.pdf` file up to 15 MB.
- **Output:** 1 populated or flattened `.pdf` file.
- **User Settings:**
  - Field Data: JSON mapping of field names to values (`{"first_name": "Raj", "agree_terms": true}`).
  - Action: `"fill"` (leaves fields interactive) or `"flatten"` (burns field values into static page content).
- **Processing Sequence:**
  1. Traverse `/Root /AcroForm /Fields`.
  2. Locate target terminal field dictionaries (`/Tx` text, `/Btn` checkbox/radio, `/Ch` choice).
  3. Update `/V` (value) and `/DV` (default value) keys.
  4. Regenerate appearance streams (`/AP /N`) using default font resources.
  5. If flattening is requested, copy appearance streams to page `/Contents` and delete `/AcroForm`.
