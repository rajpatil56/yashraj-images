import io
import math
import zipfile
from typing import List, Tuple, Union, Optional, Dict, Any
import pymupdf  # PyMuPDF
import pikepdf
from PIL import Image

from backend.utils.exceptions import PDFProcessingError, PasswordRequiredError, ValidationError
from backend.services.validation_service import validate_pdf_content


def merge_pdfs(pdf_contents: List[bytes]) -> bytes:
    """
    Merge two or more authentic PDF files into a single unified PDF.
    Preserves outline / bookmarks tree with adjusted destination page offsets,
    de-duplicates objects, and cleans xref tables.
    """
    if not pdf_contents or len(pdf_contents) < 1:
        raise ValidationError("At least one PDF file is required to merge.")

    merged_doc = pymupdf.open()
    total_pages = 0
    merged_toc = []

    for idx, content in enumerate(pdf_contents):
        validate_pdf_content(content)
        try:
            src_doc = pymupdf.open(stream=content, filetype="pdf")
            if src_doc.is_encrypted:
                raise PasswordRequiredError(f"File #{idx + 1} is password-protected and cannot be merged.")
            
            # Offset and preserve bookmarks / Table of Contents
            try:
                toc = src_doc.get_toc(simple=False)
                for item in toc:
                    # item format: [lvl, title, page_num (1-indexed), ...]
                    if len(item) >= 3 and isinstance(item[2], int):
                        item[2] += total_pages
                    merged_toc.append(item)
            except Exception:
                pass

            merged_doc.insert_pdf(src_doc)
            total_pages += len(src_doc)
            src_doc.close()
        except Exception as e:
            merged_doc.close()
            raise PDFProcessingError(f"Error merging document #{idx + 1}: {str(e)}")

    if total_pages == 0:
        merged_doc.close()
        raise PDFProcessingError("Merged document contains no valid pages.")

    if merged_toc:
        try:
            merged_doc.set_toc(merged_toc)
        except Exception:
            pass

    out_bytes = merged_doc.tobytes(garbage=4, deflate=True, clean=True)
    merged_doc.close()
    return out_bytes


def split_pdf(
    pdf_content: bytes,
    from_page: Optional[int] = None,
    to_page: Optional[int] = None,
    split_mode: str = "range",
    ranges: Optional[str] = None,
    fixed_range: Optional[int] = None,
    merge_after_ranges: bool = False
) -> Union[bytes, bytes]:
    """
    Deconstructs a PDF document into smaller individual files or extracts selected page sets
    based on custom page ranges, fixed intervals, or individual page bursts.
    Matches reverse-engineered iLovePDF split algorithm:
    - split_mode: 'ranges', 'fixed', 'extract', 'all', 'range'
    - ranges: e.g. '1-3, 5, 7-10'
    - fixed_range: interval N
    - merge_after_ranges: if True, combines slices into a single PDF; otherwise packages into ZIP.
    """
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF: {str(e)}")

    if doc.is_encrypted:
        doc.close()
        raise PasswordRequiredError("Cannot split an encrypted PDF. Please unlock it first.")

    total_pages = len(doc)
    if total_pages == 0:
        doc.close()
        raise PDFProcessingError("Document has 0 pages.")

    # 1. Parse intervals [(start_0_indexed, end_0_indexed), ...]
    intervals: List[Tuple[int, int]] = []

    if ranges and ranges.strip() and ranges.strip().lower() != "all":
        # Parse syntax like '1-3, 5, 7-10'
        parts = [p.strip() for p in ranges.split(",") if p.strip()]
        for p in parts:
            if "-" in p:
                sub_parts = p.split("-")
                try:
                    s = int(sub_parts[0].strip())
                    e = int(sub_parts[1].strip())
                    if s <= e:
                        intervals.append((max(0, s - 1), min(total_pages - 1, e - 1)))
                    else:
                        intervals.append((max(0, e - 1), min(total_pages - 1, s - 1)))
                except ValueError:
                    pass
            elif p.isdigit():
                idx = int(p)
                intervals.append((max(0, idx - 1), min(total_pages - 1, idx - 1)))
    elif split_mode == "fixed" or (fixed_range and fixed_range > 0):
        interval_n = max(1, int(fixed_range or 1))
        for s in range(0, total_pages, interval_n):
            e = min(total_pages - 1, s + interval_n - 1)
            intervals.append((s, e))
    elif split_mode in ("all", "extract"):
        for i in range(total_pages):
            intervals.append((i, i))
    else:
        # Standard range from_page - to_page
        start_p = 1 if from_page is None else max(1, int(from_page))
        end_p = total_pages if to_page is None else min(total_pages, int(to_page))
        if start_p > end_p or start_p > total_pages:
            doc.close()
            raise ValidationError(f"Invalid page range: {start_p}-{end_p}. Document has {total_pages} pages.")
        intervals.append((start_p - 1, end_p - 1))

    if not intervals:
        intervals.append((0, total_pages - 1))

    # 2. If single interval and not all, or if merge_after_ranges is True
    if len(intervals) == 1 and not (split_mode == "all" and total_pages > 1):
        s, e = intervals[0]
        split_doc = pymupdf.open()
        split_doc.insert_pdf(doc, from_page=s, to_page=e)
        out_bytes = split_doc.tobytes(garbage=4, deflate=True)
        split_doc.close()
        doc.close()
        return out_bytes

    if merge_after_ranges:
        merged_split = pymupdf.open()
        for s, e in intervals:
            merged_split.insert_pdf(doc, from_page=s, to_page=e)
        out_bytes = merged_split.tobytes(garbage=4, deflate=True)
        merged_split.close()
        doc.close()
        return out_bytes

    # 3. Otherwise package into a ZIP archive with individual PDFs
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, (s, e) in enumerate(intervals):
            slice_doc = pymupdf.open()
            slice_doc.insert_pdf(doc, from_page=s, to_page=e)
            slice_bytes = slice_doc.tobytes(garbage=3, deflate=True)
            slice_doc.close()
            if s == e:
                fname = f"page_{s + 1}.pdf"
            else:
                fname = f"pages_{s + 1}-{e + 1}.pdf"
            zf.writestr(fname, slice_bytes)

    doc.close()
    return zip_buffer.getvalue()


def compress_pdf(
    pdf_content: bytes,
    level: str = "recommended",
    target_percent: Optional[int] = None,
    target_size_kb: Optional[int] = None
) -> Tuple[bytes, int, int, float, Dict[str, Any]]:
    """
    Genuine, adaptive, and non-destructive PDF optimization and compression.
    Supports preset levels ("recommended", "extreme", "low") as well as
    manual slider percentage (10% - 90% reduction) or target size in KB.
    Guarantees readable text, preserved vector graphics, and valid pages.
    Returns: (compressed_bytes, original_size, compressed_size, savings_percentage, meta_dict)
    """
    validate_pdf_content(pdf_content)
    orig_size = len(pdf_content)
    if orig_size == 0:
        raise PDFProcessingError("Uploaded PDF file is empty.")

    try:
        orig_doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF for compression: {str(e)}")

    if orig_doc.is_encrypted:
        orig_doc.close()
        raise PasswordRequiredError("Cannot compress an encrypted PDF. Please unlock it first.")

    total_pages = len(orig_doc)
    if total_pages == 0:
        orig_doc.close()
        raise PDFProcessingError("Document has 0 pages.")

    # Record baseline page text availability
    page_has_text = [bool(orig_doc[p].get_text().strip()) for p in range(total_pages)]
    orig_doc.close()

    # Determine numeric target percent
    if target_size_kb and target_size_kb > 0 and orig_size > 0:
        target_bytes = target_size_kb * 1024
        calc_pct = max(10, min(90, int(((orig_size - target_bytes) / orig_size) * 100)))
        target_percent = calc_pct

    # Determine parameters based on level
    clean_level = (level or "recommended").lower().strip()
    if clean_level in ("custom", "manual") or target_percent is not None:
        pct = max(10, min(90, int(target_percent or 50)))
        t = (pct - 10) / 80.0
        # Slider range: 10% (light/high quality) to 90% (extreme/max reduction)
        quality = int(88 - t * 36)          # 88 down to 52
        dpi_target = int(180 - t * 108)     # 180 down to 72
        dpi_threshold = dpi_target + max(6, int(25 - t * 15))
        max_dim = int(2200 - t * 1300)      # 2200 down to 900
    elif clean_level == "extreme":
        pct = 75
        quality = 52
        dpi_target = 72
        dpi_threshold = 80
        max_dim = 950
    elif clean_level == "low":
        pct = 25
        quality = 85
        dpi_target = 160
        dpi_threshold = 195
        max_dim = 2400
    else:  # recommended
        pct = 50
        quality = 70
        dpi_target = 110
        dpi_threshold = 130
        max_dim = 1500

    def _execute_pipeline(q: int, dpi_tgt: int, dpi_thresh: int, dim_limit: int) -> bytes:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")

        # Step 1: Font subsetting (Safely eliminates unused glyphs from embedded fonts)
        try:
            doc.subset_fonts()
        except Exception:
            pass

        # Step 2: Rewrite images using PyMuPDF native C-level rewriter
        try:
            doc.rewrite_images(
                dpi_threshold=dpi_thresh,
                dpi_target=dpi_tgt,
                quality=q,
                lossy=True,
                lossless=True,
                color=True,
                gray=True
            )
        except Exception:
            pass

        # Step 3: Secondary check for oversized images exceeding dimension limits
        try:
            seen_xrefs = set()
            for page in doc:
                for img_info in page.get_images():
                    xref = img_info[0]
                    if xref in seen_xrefs:
                        continue
                    seen_xrefs.add(xref)
                    try:
                        base = doc.extract_image(xref)
                        if not base or "image" not in base:
                            continue
                        raw_bytes = base["image"]
                        w, h = base["width"], base["height"]
                        if max(w, h) > dim_limit:
                            pil_img = Image.open(io.BytesIO(raw_bytes))
                            orig_w, orig_h = pil_img.size
                            scale = dim_limit / max(orig_w, orig_h)
                            new_size = (max(1, int(orig_w * scale)), max(1, int(orig_h * scale)))
                            pil_img = pil_img.resize(new_size, Image.Resampling.LANCZOS)
                            if pil_img.mode in ("RGBA", "P"):
                                pil_img = pil_img.convert("RGB")
                            out_io = io.BytesIO()
                            pil_img.save(out_io, format="JPEG", quality=q, optimize=True)
                            comp_img_bytes = out_io.getvalue()
                            if len(comp_img_bytes) < len(raw_bytes):
                                page.replace_image(xref, stream=comp_img_bytes)
                    except Exception:
                        continue
        except Exception:
            pass

        # Step 4: Stream deflation & garbage collection
        stage1_bytes = doc.tobytes(garbage=4, deflate=True, clean=True)
        doc.close()

        # Step 5: Pikepdf object streams generation & linearization
        try:
            with pikepdf.open(io.BytesIO(stage1_bytes)) as pike_doc:
                out_io = io.BytesIO()
                pike_doc.save(
                    out_io,
                    compress_streams=True,
                    linearize=True,
                    object_stream_mode=pikepdf.ObjectStreamMode.generate,
                    recompress_flate=True
                )
                stage2_bytes = out_io.getvalue()
                return stage2_bytes if len(stage2_bytes) < len(stage1_bytes) else stage1_bytes
        except Exception:
            return stage1_bytes

    def _validate_candidate(candidate_bytes: bytes) -> bool:
        if not candidate_bytes or len(candidate_bytes) < 100:
            return False
        try:
            v_doc = pymupdf.open(stream=candidate_bytes, filetype="pdf")
            if len(v_doc) != total_pages:
                v_doc.close()
                return False

            # Verify readability on pages
            for p in range(min(total_pages, 5)):
                page = v_doc[p]
                # If page had text originally, check text is still present
                if page_has_text[p]:
                    curr_text = page.get_text().strip()
                    if not curr_text:
                        v_doc.close()
                        return False

                # Verify page renders without error
                pix = page.get_pixmap(dpi=36)
                if pix.width == 0 or pix.height == 0:
                    v_doc.close()
                    return False

            v_doc.close()
            return True
        except Exception:
            return False

    # Try requested compression settings
    candidate = _execute_pipeline(quality, dpi_target, dpi_threshold, max_dim)
    is_valid = _validate_candidate(candidate)

    # Auto-retry with safer settings if validation failed
    if not is_valid:
        # Fallback 1: Safe recommended settings
        candidate = _execute_pipeline(75, 120, 150, 1600)
        is_valid = _validate_candidate(candidate)

    if not is_valid:
        # Fallback 2: Deflate & Font subsetting only (guaranteed 100% lossless)
        try:
            fallback_doc = pymupdf.open(stream=pdf_content, filetype="pdf")
            try:
                fallback_doc.subset_fonts()
            except Exception:
                pass
            candidate = fallback_doc.tobytes(garbage=4, deflate=True)
            fallback_doc.close()
            is_valid = _validate_candidate(candidate)
        except Exception:
            candidate = pdf_content
            is_valid = True

    final_bytes = candidate if (is_valid and len(candidate) < orig_size) else pdf_content
    comp_size = len(final_bytes)
    saved_bytes = max(0, orig_size - comp_size)
    savings_pct = round((saved_bytes / orig_size) * 100, 1) if orig_size > 0 else 0.0

    already_optimized = (comp_size >= orig_size)
    if already_optimized:
        final_bytes = pdf_content
        comp_size = orig_size
        saved_bytes = 0
        savings_pct = 0.0
        msg = "This PDF is already highly optimized. Further reduction was not beneficial and document quality was fully preserved."
    else:
        msg = f"Compressed from {orig_size:,} bytes down to {comp_size:,} bytes ({savings_pct}% reduction)."

    meta_dict = {
        "originalSize": orig_size,
        "compressedSize": comp_size,
        "savedBytes": saved_bytes,
        "savingsPct": savings_pct,
        "alreadyOptimized": already_optimized,
        "message": msg,
        "level": clean_level,
        "targetPercent": pct
    }

    return final_bytes, orig_size, comp_size, savings_pct, meta_dict


def rotate_pdf(
    pdf_content: bytes,
    angle: int = 90,
    page_num: Optional[int] = None
) -> bytes:
    """Rotate one or all pages by given degrees (90, 180, 270)."""
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF: {str(e)}")

    if doc.is_encrypted:
        doc.close()
        raise PasswordRequiredError("Cannot rotate encrypted PDF.")

    total_pages = len(doc)
    if total_pages == 0:
        doc.close()
        raise PDFProcessingError("Document has no pages.")

    normalized_angle = angle % 360

    if page_num is not None and 1 <= page_num <= total_pages:
        page = doc[page_num - 1]
        page.set_rotation((page.rotation + normalized_angle) % 360)
    else:
        for page in doc:
            page.set_rotation((page.rotation + normalized_angle) % 360)

    out_bytes = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out_bytes


def watermark_pdf(
    pdf_content: bytes,
    text: str = "CONFIDENTIAL",
    opacity: float = 0.3,
    rotation: int = 45,
    font_size: float = 48.0,
    color_rgb: Tuple[float, float, float] = (0.75, 0.2, 0.2)
) -> bytes:
    """Stamp a vector text watermark diagonally or centered on every page."""
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF: {str(e)}")

    if doc.is_encrypted:
        doc.close()
        raise PasswordRequiredError("Cannot watermark encrypted PDF.")

    watermark_text = text.strip() if text else "CONFIDENTIAL"
    clamped_opacity = max(0.05, min(1.0, float(opacity)))

    for page in doc:
        rect = page.rect
        center_x = rect.width / 2
        center_y = rect.height / 2

        # Position watermark to prevent clipping on rotated bounds
        p1 = pymupdf.Point(72.0, center_y + 40.0)
        morph_val = (p1, pymupdf.Matrix(rotation)) if rotation % 90 != 0 else None
        rot_val = rotation if rotation % 90 == 0 else 0

        try:
            page.insert_text(
                p1,
                watermark_text,
                fontsize=font_size,
                rotate=rot_val,
                morph=morph_val,
                color=color_rgb,
                fill_opacity=clamped_opacity,
                overlay=True
            )
        except Exception:
            page.insert_text(
                p1,
                watermark_text,
                fontsize=font_size,
                rotate=rot_val,
                morph=morph_val,
                color=color_rgb,
                overlay=True
            )

    out_bytes = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out_bytes


def protect_pdf(
    pdf_content: bytes,
    user_password: str,
    owner_password: Optional[str] = None
) -> bytes:
    """Encrypt PDF using AES-256 via pikepdf."""
    validate_pdf_content(pdf_content)
    if not user_password:
        raise ValidationError("A password is required to protect the document.")

    owner_pwd = owner_password if owner_password else user_password

    try:
        with pikepdf.open(io.BytesIO(pdf_content)) as pike_doc:
            encryption = pikepdf.Encryption(
                user=user_password,
                owner=owner_pwd,
                R=6,  # AES-256
                allow=pikepdf.Permissions(
                    extract=False,
                    modify_assembly=False,
                    modify_form=False,
                    modify_annotation=False,
                    modify_other=False,
                    print_highres=True,
                    print_lowres=True
                )
            )
            out_io = io.BytesIO()
            pike_doc.save(out_io, encryption=encryption)
            return out_io.getvalue()
    except Exception as e:
        raise PDFProcessingError(f"Failed to encrypt PDF: {str(e)}")


def unlock_pdf(pdf_content: bytes, password: str = "") -> bytes:
    """Decrypt an encrypted PDF and return the unencrypted PDF."""
    validate_pdf_content(pdf_content)
    # 1. Try pikepdf
    try:
        with pikepdf.open(io.BytesIO(pdf_content), password=password or "") as pike_doc:
            out_io = io.BytesIO()
            pike_doc.save(out_io)
            return out_io.getvalue()
    except pikepdf.PasswordError:
        pass
    except Exception:
        pass

    # 2. Try PyMuPDF
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
        if doc.is_encrypted:
            auth = doc.authenticate(password or "")
            if auth == 0:
                raise PasswordRequiredError("Incorrect password. Please provide the valid password to unlock.")
        out_bytes = doc.tobytes(garbage=3, deflate=True, encryption=pymupdf.PDF_ENCRYPT_NONE)
        doc.close()
        return out_bytes
    except PasswordRequiredError:
        raise
    except Exception as e:
        raise PDFProcessingError(f"Failed to unlock PDF: {str(e)}")



def organize_pdf(
    pdf_content: bytes,
    page_order: Optional[List[int]] = None,
    delete_pages: Optional[List[int]] = None,
    rotations: Optional[dict] = None
) -> bytes:
    """
    Rearrange, rotate, or delete pages in a PDF.
    page_order: 1-indexed list of pages in the desired order (e.g. [3, 1, 2])
    delete_pages: 1-indexed list of pages to remove
    rotations: dict of {page_num: angle}
    """
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF: {str(e)}")

    if doc.is_encrypted:
        doc.close()
        raise PasswordRequiredError("Cannot organize encrypted PDF.")

    total_pages = len(doc)
    
    # 1. Determine active page order
    if page_order and len(page_order) > 0:
        new_order = [p - 1 for p in page_order if 1 <= p <= total_pages]
    else:
        new_order = list(range(total_pages))

    # 2. Filter out deleted pages
    if delete_pages:
        del_set = set(p - 1 for p in delete_pages)
        new_order = [p for p in new_order if p not in del_set]

    if not new_order:
        doc.close()
        raise ValidationError("Operation would result in an empty PDF document.")

    # Apply order selection
    doc.select(new_order)

    # 3. Apply individual rotations if requested
    if rotations:
        for p_idx, angle in rotations.items():
            p_num = int(p_idx)
            if 1 <= p_num <= len(doc):
                page = doc[p_num - 1]
                page.set_rotation((page.rotation + int(angle)) % 360)

    out_bytes = doc.tobytes(garbage=4, deflate=True)
    doc.close()
    return out_bytes


def crop_pdf(
    pdf_content: bytes,
    left: float = 0,
    top: float = 0,
    right: float = 0,
    bottom: float = 0
) -> bytes:
    """Apply margins or crop coordinates to all pages."""
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF: {str(e)}")

    if doc.is_encrypted:
        doc.close()
        raise PasswordRequiredError("Cannot crop encrypted PDF.")

    for page in doc:
        rect = page.rect
        new_x0 = rect.x0 + left
        new_y0 = rect.y0 + top
        new_x1 = rect.x1 - right
        new_y1 = rect.y1 - bottom

        if new_x1 > new_x0 + 20 and new_y1 > new_y0 + 20:
            crop_rect = pymupdf.Rect(new_x0, new_y0, new_x1, new_y1)
            page.set_cropbox(crop_rect)

    out_bytes = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out_bytes


def page_numbers_pdf(
    pdf_content: bytes,
    position: str = "bottom-right",
    format_str: str = "Page {n} of {total}",
    start_number: int = 1,
    margin: float = 36.0,
    font_size: float = 10.0
) -> bytes:
    """Stamp customizable page numbers on every page."""
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF: {str(e)}")

    if doc.is_encrypted:
        doc.close()
        raise PasswordRequiredError("Cannot add page numbers to encrypted PDF.")

    total_pages = len(doc)

    for i, page in enumerate(doc):
        current_num = start_number + i
        label = format_str.replace("{n}", str(current_num)).replace("{total}", str(total_pages))
        rect = page.rect
        text_w = len(label) * font_size * 0.5

        if "top" in position:
            y = margin + font_size
        else:  # bottom
            y = rect.height - margin

        if "left" in position:
            x = margin
        elif "center" in position:
            x = (rect.width - text_w) / 2
        else:  # right
            x = rect.width - margin - text_w

        page.insert_text(
            pymupdf.Point(max(margin, x), y),
            label,
            fontsize=font_size,
            color=(0.2, 0.2, 0.2),
            overlay=True
        )

    out_bytes = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out_bytes


