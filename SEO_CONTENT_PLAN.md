# YashRaj Images — SEO Content & Editorial Plan

## 1. Strategic Content Objective

Inspired by the informational ecosystems of **Smallpdf** (`/blog` & `/templates` supporting tool pages) and **iLoveIMG** (`/blog` & `/help/documentation`), YashRaj Images' content architecture bridges high-intent "how-to" search queries directly to its **40 live PDF and Image tools** without fluff, paywalls, or misleading claims.

**Core Principles:**
- **Tool-Verified Accuracy:** Every guide strictly documents options, buttons, and supported formats that exist in YashRaj Images right now.
- **No Content Sprawl or Auto-Spun Pages:** Publish focused, helpful guides cleanly linked from the homepage, footer, `guides.html`, and relevant tool pages rather than dozens of thin keyword-stuffed pages.
- **Hub-and-Spoke Internal Linking:** Each guide opens with a clear task summary, links straight to the primary tool CTA, embeds workflow steps, and connects 2-3 complementary tools cleanly.

---

## 2. Phase 1 Published Guides (Live on Site)

All 7 pages below (`guides.html` + 6 detailed guides) are live, linked in the main portal footer and navigation, included in `sitemap.xml`, and marked up with `Article` + `BreadcrumbList` JSON-LD:

| # | URL | Target Search Intent | Primary Keyword | Related Keywords | H1 | Target Word Goal / Outline | Related Tool Links |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Hub | `guides.html` | Navigational / Informational Hub | `pdf and image guides` | `how to edit pdf online`, `image optimization tutorials` | `PDF & Image How-To Guides` | Curated directory connecting 6 core workflows to PDF & Image suites | `pdf.html`, `img.html`, all 6 published guides |
| 1 | `guide-compress-pdf.html` | Informational / Task Tutorial | `how to compress pdf` | `reduce pdf file size`, `compress pdf without losing quality`, `compress pdf slider` | `How to Compress a PDF File Without Losing Readability` | 1. Why PDFs grow large<br>2. Picking Less (~30%), Recommended (~60%), Extreme (~80%), or Manual Slider (10%-90%)<br>3. Step-by-step compression walkthrough<br>4. Extra tips for scanned PDFs | `compress-pdf.html`, `merge-pdf.html`, `pdf-to-jpg.html` |
| 2 | `guide-jpg-to-pdf.html` | Informational / Task Tutorial | `how to convert jpg to pdf` | `jpg to pdf preserve image order`, `combine photos to pdf`, `a4 jpg to pdf` | `How to Convert JPG Images to PDF in Exact Page Order` | 1. Why OS multi-select dialogs sort filenames<br>2. Checking Page 1..N cards & using Move Left/Right or drag-and-drop<br>3. Portrait/Landscape & A4/Letter settings<br>4. Supported formats & local browser execution | `jpg-to-pdf.html`, `compress-pdf.html`, `rotate-image.html` |
| 3 | `guide-optimize-images-web.html` | Informational / Web Performance | `optimize images for web` | `resize image for website`, `compress jpg png webp`, `reduce image kb` | `How to Resize and Compress Images for Fast Websites` | 1. Resizing oversized 4K pixel dimensions first<br>2. Choosing JPG vs. PNG vs. WebP<br>3. Compressing locally without visible artifacts | `resize-image.html`, `compress-image.html`, `jpg-to-image.html` |
| 4 | `guide-pdf-to-word.html` | Informational / Task Tutorial | `how to convert pdf to word` | `pdf to docx online`, `ocr pdf to word`, `edit scanned pdf text` | `How to Convert PDF to Editable Word (DOCX) Cleanly` | 1. Digital PDFs vs. scanned PDFs<br>2. Standard DOC vs. OCR Enhanced mode<br>3. Re-exporting or merging finished DOCX files | `pdf-to-word.html`, `ocr-pdf.html`, `word-to-pdf.html` |
| 5 | `guide-merge-pdf.html` | Informational / Workflow Guide | `how to merge pdf files` | `combine pdf documents`, `organize merged pdf pages`, `add page numbers to merged pdf` | `How to Merge and Organize Multiple PDF Files into One` | 1. Combining PDFs locally in Merge PDF<br>2. Removing blank sheets or reordering pages in Organize PDF<br>3. Adding continuous footer numbers in Page Numbers PDF | `merge-pdf.html`, `organize-pdf.html`, `page-numbers-pdf.html` |
| 6 | `guide-watermark-images.html` | Informational / Task Tutorial | `how to watermark images` | `add logo watermark to photo`, `transparent png watermark`, `text watermark photo` | `How to Watermark Photos with Custom Text or Logos` | 1. Choosing Text Watermark vs. Image/Logo mode<br>2. Removing solid backgrounds from logos first<br>3. Balancing opacity, scale, and corner position | `watermark-image.html`, `remove-background.html`, `watermark-pdf.html` |

---

## 3. Recommended Phase 2 Expansion Articles (Backlog)

Once traffic and indexing stabilize, expand `guides.html` selectively with these verified tool workflows:

| Proposed URL | SEO Title | Meta Description | Search Intent | Primary Keyword | Related Keywords | H1 | Outline Summary | Related Tool Links |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `guide-remove-background-png.html` | `How to Remove Image Backgrounds & Export Transparent PNGs \| Yashraj Images` | `Step-by-step guide to creating transparent product cutouts and logos locally with Remove Background.` | Task Tutorial | `remove background transparent png` | `cut out product photo`, `transparent logo png` | `How to Remove Image Backgrounds for Clean Transparent PNGs` | Upload basics; checkerboard transparency check; pairing with Watermark IMAGE or Photo Editor | `remove-background.html`, `watermark-image.html`, `compress-image.html` |
| `guide-redact-vs-blur.html` | `Redact PDF vs. Blur Face: How to Hide Sensitive Data Properly \| Yashraj Images` | `Learn when to use permanent PDF text redaction versus manual image blur/pixelation to protect private information.` | Comparison / Privacy | `how to redact pdf permanently` | `blur face in photo`, `black out sensitive pdf text` | `Permanent PDF Redaction vs. Photo Privacy Blurring` | Why drawing visual shapes in a PDF is unsafe; Automatic bulk text search in Redact PDF; manual Gaussian/Mosaic boxes in Blur Face | `redact-pdf.html`, `blur-face.html`, `protect-pdf.html` |
| `guide-pdf-a-archiving.html` | `What Is PDF/A? How to Prepare Documents for Long-Term Archiving \| Yashraj Images` | `Understand PDF/A-1b vs PDF/A-2b standards and how to archive contracts, theses, and compliance records.` | Concept / Compliance | `convert pdf to pdf/a` | `pdf/a-1b vs pdf/a-2b`, `archival pdf format` | `What Is PDF/A and When Should You Use PDF/A-1b vs. PDF/A-2b?` | Why regular PDFs break over decades; encryption vs archival rules; repairing/OCR before PDF/A export | `pdf-to-pdfa.html`, `ocr-pdf.html`, `repair-pdf.html` |
| `guide-html-to-image-pdf.html` | `HTML to Image vs. HTML to PDF: Choosing the Right Output Format \| Yashraj Images` | `Compare lossless PNG/JPG HTML snapshots against vector HTML-to-PDF rendering for invoices, cards, and UI specs.` | Developer / Design | `convert html css to image or pdf` | `html to png client side`, `html to vector pdf` | `HTML to Image vs. HTML to PDF: Which Output Fits Your Project?` | When to capture pixel PNG/JPG with sandboxed iframe preview vs. selectable multi-page PDF documents | `html-to-image.html`, `html-to-pdf.html`, `compress-image.html` |

---

## 4. Multilingual / International SEO Recommendation

- Competitor crawls confirmed Smallpdf (28 languages) and iLoveIMG (27 languages) maintain fully translated subdirectories with localized UI, metadata, and copy.
- **YashRaj Images Current State:** Single-language English (`lang="en"`) platform.
- **Recommendation:** Do **not** publish machine-translated stubs or `hreflang` links until genuine human-reviewed translations exist for UI labels, navigation, tool controls, metadata, and help content.
