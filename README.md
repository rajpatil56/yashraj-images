# Yashraj Images - Free & Private Local PDF & Image Studio

A modern, high-performance, Vanilla HTML5, CSS3, and ES6+ JavaScript workbench for PDF and image manipulation.

Built entirely without heavy frontend frameworks (no React, Vue, Angular, jQuery, Tailwind, or Bootstrap) — **100% zero-dependency, pure client-side local processing** using HTML5 Canvas, modern Web APIs, and local client-side libraries.

---

## 🌟 Key Highlights & Capabilities

- **Yashraj Images Unified Studio**:
  - Custom branding and responsive high-resolution logo scaling across desktop and mobile.
  - 100% free, open, and accessible locally with **no login, no signup, and no subscription tiers**.
  - All AI/cloud dependencies removed for a streamlined, clutter-free, offline-ready local experience.
- **41 Professional Tools in One Portal**:
  - **28 PDF Utilities**: Merge, Split, Compress, Convert (Office & Images), Protect, Unlock, Sign, Redact, Watermark, Reorganize, OCR, PDF Forms, and more.
  - **13 Image Utilities**: Compress, Resize, Crop, Convert to/from JPG, Photo Editor Studio, Upscale, Remove Background, Watermark, Meme Generator, Rotate, HTML to Image, Blur Face.
- **100% Client-Side Privacy & Offline Capability**:
  - All processing runs directly in your browser's local memory using hardware-accelerated Canvas and local client engines.
  - Confidential contracts, personal photos, and sensitive receipts never leave your computer.
- **Installed Local Dependencies**:
  - `pdf-lib`: Native client-side PDF document manipulation, merging, splitting, and encryption.
  - `browser-image-compression`: Multi-threaded client-side image compression.
  - `compressorjs`: High-quality browser image compression.
  - `pica`: High-quality Lanczos3 / bicubic image resampling and upscaling.
  - `cropperjs`: Precise image crop and aspect ratio management.
  - `fabric`: Canvas vector editing, annotations, and overlays.
  - `jspdf`: Pure client-side PDF document generation.
- **1-Click Sample Testing**:
  - Every tool includes a "Try Sample" button with built-in multi-page PDFs and images for immediate testing without having to prepare files.

---

## 📁 Project Structure

```
C:\Users\RAJ PATIL\Downloads\imagelover/
├── index.html                      # Unified Portal Home (All 41 Tools, Search, Filter pills, Dual Hubs)
├── pdf.html                        # Dedicated PDF Hub (28 PDF Tools)
├── img.html                        # Dedicated Image Hub (13 Image Tools)
├── package.json                    # Local dependency configuration
│
├── [28 PDF Tools]
│   ├── merge-pdf.html              # Combine multiple PDF documents with custom ordering
│   ├── split-pdf.html              # Extract page ranges or burst into separate PDFs
│   ├── compress-pdf.html           # Optimize PDF size (Extreme, Recommended, Less compression)
│   ├── pdf-to-word.html            # Convert PDF pages into formatted DOCX/Word text
│   ├── word-to-pdf.html            # Convert DOCX documents into standard PDF format
│   ├── pdf-to-powerpoint.html      # Convert PDF presentations to PPTX slides
│   ├── powerpoint-to-pdf.html      # Convert PPTX presentations to PDF
│   ├── pdf-to-excel.html           # Extract tabular data from PDF into spreadsheet format
│   ├── excel-to-pdf.html           # Convert XLS/XLSX workbooks to PDF
│   ├── pdf-to-jpg.html             # Render PDF pages to high-resolution JPG images
│   ├── jpg-to-pdf.html             # Combine JPG/PNG images into a multi-page PDF
│   ├── sign-pdf.html               # Add digital signature (draw, type, timestamp, certificate)
│   ├── watermark-pdf.html          # Stamp text/image watermarks across all PDF pages
│   ├── rotate-pdf.html             # Rotate PDF pages (90°, 180°, 270°)
│   ├── html-to-pdf.html            # Convert HTML webpages and templates to PDF
│   ├── unlock-pdf.html             # Remove passwords and permissions from encrypted PDFs
│   ├── protect-pdf.html            # Encrypt PDF files with AES passwords and access restrictions
│   ├── organize-pdf.html           # Reorder, duplicate, delete, and sort PDF pages
│   ├── convert-pdf-to-pdfa.html    # Convert PDFs to ISO-compliant PDF/A archival format
│   ├── repair-pdf.html             # Repair corrupted PDF structures and salvage content
│   ├── page-numbers-pdf.html       # Add customizable page numbering (Header/Footer, Roman/Arabic)
│   ├── scan-pdf.html               # Capture documents from webcam or mobile scanner to PDF
│   ├── ocr-pdf.html                # Recognize text in scanned documents with client-side OCR
│   ├── compare-pdf.html            # Side-by-side visual diff comparison between two PDF versions
│   ├── redact-pdf.html             # Permanently blackout sensitive legal/financial text & regions
│   ├── crop-pdf.html               # Crop margins and resize PDF page viewports
│   ├── edit-pdf.html               # Full PDF editor (annotate, add text, shapes, highlights)
│   └── pdf-forms.html              # Fill, flatten, and export interactive PDF form fields
│
├── [13 Image Tools]
│   ├── compress-image.html         # Compress JPG, PNG, SVG, GIF with quality presets
│   ├── resize-image.html           # Resize by exact pixels or percentage with aspect ratio lock
│   ├── crop-image.html             # Interactive draggable crop box with aspect ratio presets
│   ├── convert-to-jpg.html         # Bulk convert PNG, GIF, TIF, SVG, WEBP to JPG
│   ├── jpg-to-image.html           # Bulk convert JPG to PNG, WEBP, or GIF
│   ├── photo-editor.html           # Full Studio (Grayscale, Sepia, Invert, Blur, Brightness, Text)
│   ├── upscale-image.html          # 2x and 4x bicubic high-resolution scaling & unsharp masking
│   ├── remove-background.html      # Color tolerance segmentation, transparent background cutout
│   ├── watermark-image.html        # Text/logo watermark stamping with 3x3 anchor positioning
│   ├── meme-generator.html         # Caption generator with classic templates (Drake, Distracted BF)
│   ├── rotate-image.html           # Rotate 90° CW/CCW, 180°, flip horizontally/vertically
│   ├── html-to-image.html          # Live HTML/CSS editor & webpage rasterizer
│   └── blur-face.html              # Interactive canvas blur brush to anonymize faces & license plates
│
├── [Information Pages]
│   ├── about.html                  # Yashraj Images mission, privacy philosophy, and stats
│   └── contact.html                # Local contact and support feedback form
│
└── assets/
    ├── css/
    │   ├── web.css                 # Foundation layout styles
    │   └── app.css                 # Yashraj Images branding, responsive logo, and badge styling
    ├── js/
    │   ├── pdf-core.js             # Client-side PDF engine with PDFLib integration
    │   ├── image-core.js           # Client-side Canvas manipulation and filtering engine
    │   └── app.js                  # Shared UI components, notifications, and navigation
    ├── vendor/                     # Local offline client-side libraries
    │   ├── pdf-lib.min.js          # In-browser binary PDF manipulation
    │   ├── browser-image-compression.js # Client-side image compression
    │   ├── compressor.min.js       # Fast canvas compressor
    │   ├── pica.min.js             # Lanczos3 image resampler / upscaler
    │   ├── fabric.min.js           # Interactive canvas overlay editor
    │   ├── cropper.min.js          # Draggable image cropper
    │   └── jspdf.umd.min.js        # PDF document builder
    ├── font/                       # Local Graphik font family files
    ├── img/                        # Brand logos (WhatsApp Image 2026-10-30 at 7.00.34 AM.jpeg / logo.jpeg)
    └── sample/                     # Built-in sample PDF document & sample images for instant testing
```

---

## 🚀 How to Run Locally

Because the entire application runs on standard vanilla web standards, you can run it instantly without building:

### Option A: Local HTTP Server (Recommended)
```powershell
# Using Node.js http-server
npx http-server "C:\Users\RAJ PATIL\Downloads\imagelover" -p 8080 -c-1

# Or using Python 3
python -m http.server 8080 --directory "C:\Users\RAJ PATIL\Downloads\imagelover"
```
Then navigate to `http://localhost:8080/index.html`.

### Option B: Open Directly in Browser
Double-click `index.html` or open any `.html` file directly in Google Chrome, Microsoft Edge, Firefox, or Safari. All dependencies are packaged locally in `assets/vendor/` and work completely offline.
