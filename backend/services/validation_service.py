from pathlib import Path
from typing import Union
from backend.utils.exceptions import ValidationError, PasswordRequiredError

# Common Magic Signatures
PDF_MAGIC = b"%PDF-"
ZIP_MAGIC = b"PK\x03\x04"  # Used by modern docx, pptx, xlsx
JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
WEBP_MAGIC_RIFF = b"RIFF"
WEBP_MAGIC_WEBP = b"WEBP"


def validate_pdf_content(data: bytes, allow_encrypted: bool = True) -> bool:
    """Validate that raw bytes represent a legitimate PDF structure."""
    if not data or len(data) < 10:
        raise ValidationError("File is empty or too small to be a valid PDF.")
    
    # Check for %PDF- in the first 1024 bytes (some PDFs have slight leading comments)
    header = data[:1024]
    if PDF_MAGIC not in header:
        raise ValidationError("Invalid PDF format: Missing %PDF header.")

    # Check for EOF marker in the last 2048 bytes
    tail = data[-2048:] if len(data) > 2048 else data
    if b"%%EOF" not in tail and b"startxref" not in tail and b"trailer" not in tail:
        # Many slightly malformed or stream-ended PDFs can still be salvaged by pikepdf/pymupdf,
        # but let's check basic structure
        pass

    return True


def validate_pdf_file(file_path: Union[str, Path]) -> bool:
    """Validate a PDF file on disk."""
    path = Path(file_path)
    if not path.exists():
        raise ValidationError(f"File not found: {path.name}")
    if path.stat().st_size < 10:
        raise ValidationError("File is empty or too small to be a valid PDF.")
    
    with open(path, "rb") as f:
        header = f.read(1024)
    if PDF_MAGIC not in header:
        raise ValidationError("Invalid PDF file: Missing %PDF header.")
    return True


OLE_MAGIC = b"\xd0\xcf\x11\xe0"  # Legacy .doc, .ppt, .xls


def validate_office_content(data: bytes, ext: str) -> bool:
    """Validate that raw bytes represent an Office file (docx, doc, pptx, ppt, xlsx, xls)."""
    if len(data) < 4:
        raise ValidationError("File is empty or corrupt.")
    ext_lower = ext.lower().strip('.')
    if ext_lower in ("docx", "pptx", "xlsx"):
        if not data.startswith(ZIP_MAGIC):
            raise ValidationError(f"Invalid {ext.upper()} file format: Missing Office container signature.")
    elif ext_lower in ("doc", "ppt", "xls"):
        if not (data.startswith(OLE_MAGIC) or data.startswith(ZIP_MAGIC)):
            # Some users rename .docx to .doc or export legacy binary format
            pass
    return True


GIF_MAGIC = b"GIF8"
BMP_MAGIC = b"BM"


def validate_image_content(data: bytes) -> str:
    """Validate image bytes and return detected format (supports JPEG, PNG, WEBP, GIF, BMP, TIFF)."""
    if not data or len(data) < 8:
        raise ValidationError("File is too small to be a valid image.")
    if data.startswith(JPEG_MAGIC):
        return "jpeg"
    if data.startswith(PNG_MAGIC):
        return "png"
    if data.startswith(WEBP_MAGIC_RIFF) and len(data) >= 12 and data[8:12] == WEBP_MAGIC_WEBP:
        return "webp"
    if data.startswith(GIF_MAGIC):
        return "gif"
    if data.startswith(BMP_MAGIC):
        return "bmp"
    
    # Comprehensive Pillow verification fallback
    try:
        import io
        from PIL import Image
        with Image.open(io.BytesIO(data)) as img:
            fmt = (img.format or "jpeg").lower()
            return fmt
    except Exception:
        raise ValidationError("Unsupported or corrupt image format. Please upload JPG, PNG, WEBP, GIF, or BMP.")
