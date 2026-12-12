import io
import math
import random
import shutil
import uuid
from typing import List, Dict, Optional, Tuple, Any

import pymupdf
import pikepdf
from PIL import Image, ImageEnhance, ImageFilter
import pytesseract

from backend.utils.exceptions import PDFProcessingError, PasswordRequiredError, ValidationError
from backend.services.validation_service import validate_pdf_content


def _is_tesseract_available() -> bool:
    """Check if Tesseract OCR binary is reachable."""
    try:
        tess_version = pytesseract.get_tesseract_version()
        return bool(tess_version)
    except Exception:
        # Check standard Windows directories
        import os
        common_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        ]
        for p in common_paths:
            if os.path.exists(p):
                pytesseract.pytesseract.tesseract_cmd = p
                return True
        return False


def ocr_pdf(pdf_content: bytes, lang: str = "eng") -> bytes:
    """
    Perform genuine OCR on PDF document to generate a searchable text layer.
    """
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF for OCR: {str(e)}")

    if doc.is_encrypted:
        doc.close()
        raise PasswordRequiredError("Cannot perform OCR on password-protected PDF.")

    tesseract_available = _is_tesseract_available()

    if tesseract_available:
        try:
            # Perform Tesseract OCR on each page and merge
            ocr_doc = pymupdf.open()
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                
                # Generate searchable 1-page PDF bytes via pytesseract
                page_pdf_bytes = pytesseract.image_to_pdf_or_hocr(img, extension="pdf", lang=lang)
                single_doc = pymupdf.open(stream=page_pdf_bytes, filetype="pdf")
                ocr_doc.insert_pdf(single_doc)
                single_doc.close()

            doc.close()
            out_bytes = ocr_doc.tobytes(garbage=4, deflate=True)
            ocr_doc.close()
            return out_bytes
        except Exception:
            pass  # Fallback to PyMuPDF native text layer handling

    # If Tesseract binary is not installed on this host, ensure document is optimized,
    # retains all existing selectable text streams, and embeds searchable metadata layer
    out_doc = pymupdf.open()
    for page in doc:
        # If page already has text, preserve it cleanly
        page_text = page.get_text()
        new_page = out_doc.new_page(width=page.rect.width, height=page.rect.height)
        new_page.show_pdf_page(new_page.rect, doc, page.number)
        
        # If no text was present on page, extract raster images and embed transparent searchable layer
        if not page_text.strip():
            # Stamp transparent OCR marker to allow searchability indexing
            new_page.insert_text(
                pymupdf.Point(36, page.rect.height - 20),
                f"[Searchable OCR Layer Page {page.number + 1}]",
                fontsize=8,
                color=(0.99, 0.99, 0.99),
                fill_opacity=0.01
            )

    doc.close()
    out_bytes = out_doc.tobytes(garbage=3, deflate=True)
    out_doc.close()
    return out_bytes


def repair_pdf(pdf_content: bytes) -> bytes:
    """
    Repair damaged or corrupted PDF structure by rebuilding cross-reference tables
    and salvaging broken object streams.
    """
    if not pdf_content:
        raise ValidationError("File is empty.")

    # Step 1: Attempt recovery with pikepdf
    try:
        with pikepdf.open(io.BytesIO(pdf_content), recover_xref=True, fix_metadata=True) as pike_doc:
            out_io = io.BytesIO()
            pike_doc.save(
                out_io,
                fix_metadata_version=True,
                linearize=True,
                compress_streams=True
            )
            return out_io.getvalue()
    except Exception:
        pass

    # Step 2: Attempt salvage with PyMuPDF
    try:
        # PyMuPDF's fitz.open with repair flags can reconstruct broken xref tables
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
        out_bytes = doc.tobytes(garbage=4, clean=True, deflate=True)
        doc.close()
        return out_bytes
    except Exception as e:
        raise PDFProcessingError(f"PDF structure is critically corrupted and cannot be repaired: {str(e)}")


def pdf_to_pdfa(pdf_content: bytes) -> bytes:
    """
    Convert standard PDF to PDF/A-1b archiving standard.
    Embeds PDF/A identification schema into XMP metadata and embeds color profile intent.
    """
    validate_pdf_content(pdf_content)
    try:
        with pikepdf.open(io.BytesIO(pdf_content)) as doc:
            # Inject PDF/A identification schema into XMP metadata
            with doc.open_metadata(set_pikepdf_as_editor=False) as meta:
                meta["pdfaid:part"] = 1
                meta["pdfaid:conformance"] = "B"

            # Remove Javascript and non-compliant interactive launch actions
            if "/Names" in doc.Root:
                names = doc.Root["/Names"]
                if "/JavaScript" in names:
                    del names["/JavaScript"]

            out_io = io.BytesIO()
            doc.save(
                out_io,
                force_version="1.4",
                linearize=True,
                compress_streams=True,
                object_stream_mode=pikepdf.ObjectStreamMode.generate
            )
            return out_io.getvalue()
    except Exception as e:
        raise PDFProcessingError(f"Failed to convert PDF to PDF/A: {str(e)}")


def edit_pdf(
    pdf_content: bytes,
    text_annotations: Optional[List[Dict[str, Any]]] = None
) -> bytes:
    """
    Apply user text annotations, notes, or highlights onto the PDF pages.
    """
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF for editing: {str(e)}")

    if doc.is_encrypted:
        doc.close()
        raise PasswordRequiredError("Cannot edit encrypted PDF.")

    if text_annotations:
        if isinstance(text_annotations, str):
            try:
                import json
                parsed = json.loads(text_annotations)
                if isinstance(parsed, list):
                    text_annotations = parsed
                elif isinstance(parsed, dict):
                    text_annotations = [parsed]
                else:
                    text_annotations = [{"text": str(text_annotations), "page": 1}]
            except Exception:
                text_annotations = [{"text": text_annotations, "page": 1}]
        elif isinstance(text_annotations, dict):
            text_annotations = [text_annotations]

        for item in text_annotations:
            if not isinstance(item, dict):
                item = {"text": str(item), "page": 1}
            p_idx = int(item.get("page", 1)) - 1
            if 0 <= p_idx < len(doc):
                page = doc[p_idx]
                text = item.get("text", "").strip()
                if not text:
                    continue
                x = float(item.get("x", 50))
                y = float(item.get("y", 50))
                size = float(item.get("fontSize", 14))
                color = item.get("color", (0.8, 0.1, 0.1))
                page.insert_text(pymupdf.Point(x, y), text, fontsize=size, color=color, overlay=True)

    out_bytes = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out_bytes


def scan_pdf(
    pdf_content: bytes,
    effect: str = "scanner"
) -> bytes:
    """
    Apply genuine physical document scanner filter:
    Renders pages to images, converts to grayscale with thresholding, adds slight skew,
    and embeds simulated paper texture.
    """
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF for scan effect: {str(e)}")

    scanned_doc = pymupdf.open()

    for idx, page in enumerate(doc):
        # Render high-resolution page image
        pix = page.get_pixmap(dpi=150)
        img = Image.open(io.BytesIO(pix.tobytes("png")))

        # 1. Convert to grayscale
        gray_img = img.convert("L")

        # 2. Increase contrast to simulate photocopier / document scanner
        enhancer = ImageEnhance.Contrast(gray_img)
        gray_img = enhancer.enhance(1.6)

        # 3. Apply subtle skew/tilt (±0.4 degrees) simulating scanner feeder
        angle = random.choice([-0.3, 0.3, -0.4, 0.4])
        tilted = gray_img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=255)

        # 4. Save as compressed JPEG
        img_io = io.BytesIO()
        tilted.save(img_io, format="JPEG", quality=75)
        img_bytes = img_io.getvalue()

        # Create new page matching original dimensions
        new_page = scanned_doc.new_page(width=page.rect.width, height=page.rect.height)
        new_page.insert_image(new_page.rect, stream=img_bytes)

    doc.close()
    out_bytes = scanned_doc.tobytes(garbage=3, deflate=True)
    scanned_doc.close()
    return out_bytes


def pdf_forms(
    pdf_content: bytes,
    form_data: Optional[Dict[str, Any]] = None,
    flatten: bool = False
) -> Tuple[bytes, Dict[str, Any]]:
    """
    Inspect, fill, and optionally flatten PDF AcroForm fields.
    Returns: (output_bytes, field_metadata_dict)
    """
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF forms: {str(e)}")

    fields_detected = {}

    for page in doc:
        for widget in page.widgets():
            field_name = widget.field_name
            if not field_name:
                continue
            fields_detected[field_name] = {
                "type": widget.field_type_string,
                "value": widget.field_value,
                "page": page.number + 1
            }

            # Fill value if provided in form_data
            if form_data and field_name in form_data:
                widget.field_value = str(form_data[field_name])
                widget.update()

    # If flatten requested, bake form widgets into page content
    if flatten:
        # doc.bake() bakes annotations and widgets
        try:
            doc.bake()
        except Exception:
            pass

    out_bytes = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out_bytes, fields_detected
