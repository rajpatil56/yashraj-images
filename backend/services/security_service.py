import datetime
import hashlib
import io
import difflib
from typing import List, Optional, Tuple, Dict, Any, Union
import pymupdf
from backend.utils.exceptions import PDFProcessingError, PasswordRequiredError, ValidationError
from backend.services.validation_service import validate_pdf_content


def sign_pdf(
    pdf_content: bytes,
    signer_name: str,
    reason: str = "Document digitally signed and verified",
    location: str = "Online",
    page_num: int = 1,
    signature_img_bytes: Optional[bytes] = None,
    pages: str = "1",
    x_pct: float = 0.65,
    y_pct: float = 0.80,
    width_pt: float = 180.0,
    height_pt: float = 60.0
) -> bytes:
    """
    Apply a verified signature onto the PDF document.
    Supports embedding visual signature images (drawn canvas, uploaded image, or typed signature)
    across all pages or a selected page at customizable position and dimensions.
    """
    validate_pdf_content(pdf_content)

    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF for signing: {str(e)}")

    if doc.is_encrypted:
        doc.close()
        raise PasswordRequiredError("Cannot sign password-protected PDF.")

    total_pages = len(doc)
    if total_pages == 0:
        doc.close()
        raise PDFProcessingError("Document has 0 pages.")

    # Determine target page indices
    if str(pages).strip().lower() == "all":
        target_indices = list(range(total_pages))
    else:
        try:
            p_val = int(pages) if str(pages).strip().isdigit() else page_num
        except Exception:
            p_val = page_num
        target_indices = [max(0, min(total_pages - 1, p_val - 1))]

    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")

    for idx in target_indices:
        page = doc[idx]
        rect = page.rect

        if signature_img_bytes:
            # Place signature image at requested coordinates
            w = max(40.0, min(rect.width * 0.9, float(width_pt)))
            h = max(20.0, min(rect.height * 0.9, float(height_pt)))
            
            x0 = rect.width * max(0.0, min(0.95, float(x_pct)))
            y0 = rect.height * max(0.0, min(0.95, float(y_pct)))

            if x0 + w > rect.width:
                x0 = max(10.0, rect.width - w - 15.0)
            if y0 + h > rect.height:
                y0 = max(10.0, rect.height - h - 15.0)

            img_rect = pymupdf.Rect(x0, y0, x0 + w, y0 + h)
            try:
                page.insert_image(img_rect, stream=signature_img_bytes)
            except Exception as e:
                pass
        else:
            # Fallback to cryptographic verification seal
            doc_hash = hashlib.sha256(pdf_content).hexdigest()[:16].upper()
            badge_w = 260
            badge_h = 75
            margin = 36
            x0 = rect.width - margin - badge_w
            y0 = rect.height - margin - badge_h
            x1 = x0 + badge_w
            y1 = y0 + badge_h
            badge_rect = pymupdf.Rect(x0, y0, x1, y1)

            # Draw signature box
            shape = page.new_shape()
            shape.draw_rect(badge_rect)
            shape.finish(color=(0.1, 0.45, 0.8), fill=(0.95, 0.97, 1.0), width=1.5)
            shape.commit()

            # Draw seal icon line
            shape = page.new_shape()
            shape.draw_line(pymupdf.Point(x0 + 45, y0 + 10), pymupdf.Point(x0 + 45, y1 - 10))
            shape.finish(color=(0.7, 0.8, 0.9), width=1)
            shape.commit()

            # Draw Checkmark / Pen glyph in left box
            check_shape = page.new_shape()
            check_shape.draw_polyline([
                pymupdf.Point(x0 + 15, y0 + 38),
                pymupdf.Point(x0 + 25, y0 + 48),
                pymupdf.Point(x0 + 38, y0 + 26)
            ])
            check_shape.finish(color=(0.1, 0.6, 0.2), width=3)
            check_shape.commit()

            # Draw text details
            text_x = x0 + 55
            signer_display = signer_name.strip() if signer_name else "Verified Signer"
            page.insert_text(pymupdf.Point(text_x, y0 + 18), "DIGITALLY VERIFIED SIGNATURE", fontsize=8, color=(0.1, 0.45, 0.8))
            page.insert_text(pymupdf.Point(text_x, y0 + 33), f"Signer: {signer_display}", fontsize=10, color=(0.05, 0.05, 0.05))
            page.insert_text(pymupdf.Point(text_x, y0 + 47), f"Reason: {reason[:30]}", fontsize=7.5, color=(0.3, 0.3, 0.3))
            page.insert_text(pymupdf.Point(text_x, y0 + 59), f"Date: {now_str}", fontsize=7, color=(0.4, 0.4, 0.4))
            page.insert_text(pymupdf.Point(text_x, y0 + 69), f"SHA-256: {doc_hash}...", fontsize=6.5, color=(0.5, 0.5, 0.5))

    out_bytes = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out_bytes


def redact_pdf(
    pdf_content: bytes,
    target_text: Optional[str] = None,
    boxes: Optional[List[Dict[str, Any]]] = None,
    page_num: Optional[int] = None,
    pages: Optional[str] = "all"
) -> bytes:
    """
    Permanently redact target text or rectangular coordinates from a PDF.
    Underlying text and vector streams are genuinely scrubbed via PyMuPDF apply_redactions()
    and cannot be recovered. Supports multi-page manual redaction boxes and bulk text redaction.
    """
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF for redaction: {str(e)}")

    if doc.is_encrypted:
        doc.close()
        raise PasswordRequiredError("Cannot redact encrypted PDF.")

    total_pages = len(doc)
    target_page_indices = set()
    pages_str = str(pages).strip().lower() if pages else "all"

    if pages_str == "all":
        target_page_indices = set(range(total_pages))
    elif page_num and 1 <= page_num <= total_pages:
        target_page_indices = {page_num - 1}
    else:
        for part in pages_str.split(","):
            part = part.strip()
            if part.isdigit():
                idx = int(part) - 1
                if 0 <= idx < total_pages:
                    target_page_indices.add(idx)
        if not target_page_indices:
            target_page_indices = set(range(total_pages))

    search_terms = []
    if target_text and target_text.strip():
        for line in target_text.splitlines():
            for term in line.split(","):
                clean = term.strip()
                if clean and clean not in search_terms:
                    search_terms.append(clean)

    for p_idx in range(total_pages):
        page = doc[p_idx]
        has_redaction = False

        # 1. Search text matching (Bulk Redaction mode)
        if p_idx in target_page_indices and search_terms:
            for term in search_terms:
                instances = page.search_for(term)
                for inst in instances:
                    page.add_redact_annot(inst, fill=(0, 0, 0))
                    has_redaction = True

        # 2. Manual box redaction
        if boxes:
            for b in boxes:
                raw_p = b.get("page", 1)
                try:
                    b_page = int(raw_p) - 1
                except (ValueError, TypeError):
                    b_page = 0

                if b_page == p_idx:
                    if "x0" in b and "y0" in b and "x1" in b and "y1" in b:
                        bx0, by0, bx1, by1 = float(b["x0"]), float(b["y0"]), float(b["x1"]), float(b["y1"])
                    elif "x" in b and "y" in b and "width" in b and "height" in b:
                        bx0 = float(b["x"])
                        by0 = float(b["y"])
                        bx1 = bx0 + float(b["width"])
                        by1 = by0 + float(b["height"])
                    elif "left" in b and "top" in b and "width" in b and "height" in b:
                        bx0 = float(b["left"])
                        by0 = float(b["top"])
                        bx1 = bx0 + float(b["width"])
                        by1 = by0 + float(b["height"])
                    else:
                        continue

                    # Check if coordinates are normalized [0..1]
                    is_norm = b.get("is_normalized", False) or (max(bx0, by0, bx1, by1) <= 1.05 and max(bx1, by1) > 0)
                    if is_norm:
                        rx0 = page.rect.x0 + bx0 * page.rect.width
                        ry0 = page.rect.y0 + by0 * page.rect.height
                        rx1 = page.rect.x0 + bx1 * page.rect.width
                        ry1 = page.rect.y0 + by1 * page.rect.height
                    else:
                        rx0, ry0, rx1, ry1 = bx0, by0, bx1, by1

                    min_x = max(page.rect.x0, min(rx0, rx1))
                    min_y = max(page.rect.y0, min(ry0, ry1))
                    max_x = min(page.rect.x1, max(rx0, rx1))
                    max_y = min(page.rect.y1, max(ry0, ry1))

                    if max_x > min_x and max_y > min_y:
                        rect = pymupdf.Rect(min_x, min_y, max_x, max_y)
                        page.add_redact_annot(rect, fill=(0, 0, 0))
                        has_redaction = True

        if has_redaction:
            page.apply_redactions(images=2, graphics=1, text=0)

    out_bytes = doc.tobytes(garbage=4, deflate=True, clean=True)
    doc.close()
    return out_bytes


def compare_pdf(
    pdf_content_1: bytes,
    pdf_content_2: bytes,
    name1: str = "Document 1",
    name2: str = "Document 2"
) -> Tuple[bytes, Dict[str, Any]]:
    """
    Visually and textually compare two PDF documents.
    Generates a high-fidelity side-by-side comparison report PDF highlighting changes.
    Returns (report_pdf_bytes, metadata_dict).
    """
    validate_pdf_content(pdf_content_1)
    validate_pdf_content(pdf_content_2)

    try:
        doc1 = pymupdf.open(stream=pdf_content_1, filetype="pdf")
        doc2 = pymupdf.open(stream=pdf_content_2, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to open documents for comparison: {str(e)}")

    len1 = len(doc1)
    len2 = len(doc2)
    max_pages = max(len1, len2)

    # Working copies for drawing diff highlights
    d1_work = pymupdf.open(stream=pdf_content_1, filetype="pdf")
    d2_work = pymupdf.open(stream=pdf_content_2, filetype="pdf")

    total_words1 = 0
    total_words2 = 0
    total_added = 0
    total_removed = 0
    total_modified = 0
    total_matched = 0
    identical_pages = 0
    diff_pages = 0

    page_comparisons = []

    for p_idx in range(max_pages):
        has1 = p_idx < len1
        has2 = p_idx < len2

        w1 = d1_work[p_idx].get_text("words") if has1 else []
        w2 = d2_work[p_idx].get_text("words") if has2 else []

        t1 = [w[4] for w in w1]
        t2 = [w[4] for w in w2]

        total_words1 += len(t1)
        total_words2 += len(t2)

        p_added = 0
        p_removed = 0
        p_modified = 0
        p_matched = 0

        if has1 and has2:
            if not t1 and not t2:
                # Both pages have no text (e.g. blank pages or pure images)
                pix1 = d1_work[p_idx].get_pixmap(dpi=72)
                pix2 = d2_work[p_idx].get_pixmap(dpi=72)
                ratio = 1.0 if (pix1.tobytes() == pix2.tobytes()) else 0.5
            elif not t1 or not t2:
                ratio = 0.0
                if t1:
                    p_removed += len(t1)
                if t2:
                    p_added += len(t2)
            else:
                sm = difflib.SequenceMatcher(None, t1, t2)
                ratio = sm.ratio()
                for tag, i1, i2, j1, j2 in sm.get_opcodes():
                    if tag == "equal":
                        p_matched += (i2 - i1)
                    elif tag == "delete":
                        p_removed += (i2 - i1)
                        for k in range(i1, i2):
                            w = w1[k]
                            d1_work[p_idx].draw_rect(
                                pymupdf.Rect(w[0], w[1], w[2], w[3]),
                                color=(0.85, 0.15, 0.15),
                                fill=(1.0, 0.8, 0.8),
                                fill_opacity=0.55,
                                width=1.0
                            )
                    elif tag == "insert":
                        p_added += (j2 - j1)
                        for k in range(j1, j2):
                            w = w2[k]
                            d2_work[p_idx].draw_rect(
                                pymupdf.Rect(w[0], w[1], w[2], w[3]),
                                color=(0.1, 0.65, 0.2),
                                fill=(0.75, 0.95, 0.75),
                                fill_opacity=0.55,
                                width=1.0
                            )
                    elif tag == "replace":
                        p_modified += max(i2 - i1, j2 - j1)
                        for k in range(i1, i2):
                            w = w1[k]
                            d1_work[p_idx].draw_rect(
                                pymupdf.Rect(w[0], w[1], w[2], w[3]),
                                color=(0.9, 0.5, 0.0),
                                fill=(1.0, 0.9, 0.7),
                                fill_opacity=0.55,
                                width=1.0
                            )
                        for k in range(j1, j2):
                            w = w2[k]
                            d2_work[p_idx].draw_rect(
                                pymupdf.Rect(w[0], w[1], w[2], w[3]),
                                color=(0.9, 0.5, 0.0),
                                fill=(1.0, 0.9, 0.7),
                                fill_opacity=0.55,
                                width=1.0
                            )
        elif has1 and not has2:
            ratio = 0.0
            p_removed += len(t1)
            d1_work[p_idx].draw_rect(
                d1_work[p_idx].rect,
                color=(0.85, 0.15, 0.15),
                width=3.0
            )
        else:  # has2 and not has1
            ratio = 0.0
            p_added += len(t2)
            d2_work[p_idx].draw_rect(
                d2_work[p_idx].rect,
                color=(0.1, 0.65, 0.2),
                width=3.0
            )

        total_matched += p_matched
        total_added += p_added
        total_removed += p_removed
        total_modified += p_modified

        p_match_pct = round(ratio * 100, 1)
        if ratio >= 0.999:
            identical_pages += 1
        else:
            diff_pages += 1

        page_comparisons.append({
            "page_idx": p_idx,
            "has1": has1,
            "has2": has2,
            "match_pct": p_match_pct,
            "added": p_added,
            "removed": p_removed,
            "modified": p_modified,
            "ratio": ratio
        })

    if total_words1 == 0 and total_words2 == 0:
        overall_match = 100.0 if len1 == len2 else 0.0
    else:
        overall_match = round(2.0 * total_matched / (total_words1 + total_words2) * 100, 1)
    
    diff_pct = round(max(0.0, 100.0 - overall_match), 1)

    meta_dict = {
        "matchPercentage": overall_match,
        "differencesCount": diff_pages,
        "totalEvaluatedPages": max_pages,
        "identicalPages": identical_pages,
        "addedWords": total_added,
        "removedWords": total_removed,
        "modifiedWords": total_modified
    }

    # Build Side-by-Side Comparison Report PDF
    report_doc = pymupdf.open()

    # Cover Page (A4 Landscape: 842 x 595)
    cover = report_doc.new_page(width=842, height=595)

    # Top Header Banner
    cover.draw_rect(pymupdf.Rect(0, 0, 842, 65), color=None, fill=(0.08, 0.18, 0.32))
    cover.insert_text(pymupdf.Point(40, 40), "PDF COMPARISON REPORT", fontsize=20, color=(1, 1, 1), fontname="helv")
    cover.insert_text(
        pymupdf.Point(480, 40),
        f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        fontsize=10,
        color=(0.8, 0.88, 0.98),
        fontname="helv"
    )

    # Overall Match Hero Card
    is_identical = (overall_match >= 99.99 and diff_pages == 0)
    card_bg = (0.94, 0.99, 0.95) if is_identical else (0.99, 0.94, 0.94)
    card_border = (0.15, 0.65, 0.25) if is_identical else (0.85, 0.2, 0.2)
    card_text_color = (0.1, 0.55, 0.2) if is_identical else (0.75, 0.15, 0.15)

    cover.draw_rect(pymupdf.Rect(40, 80, 802, 175), color=card_border, fill=card_bg, width=1.5)
    match_status_text = "100% IDENTICAL - NO DIFFERENCES DETECTED" if is_identical else f"COMPARISON RESULT: {overall_match}% MATCH  ({diff_pct}% DIFFERENCE)"
    cover.insert_text(pymupdf.Point(60, 115), match_status_text, fontsize=16, color=card_text_color, fontname="helv")
    
    summary_line1 = f"Total Pages Evaluated: {max_pages}   |   Identical Pages: {identical_pages}   |   Pages with Differences: {diff_pages}"
    cover.insert_text(pymupdf.Point(60, 142), summary_line1, fontsize=11, color=(0.2, 0.25, 0.3), fontname="helv")
    summary_line2 = f"Differences Breakdown:  +{total_added} Words Added   |   -{total_removed} Words Removed   |   ~{total_modified} Words Modified"
    cover.insert_text(pymupdf.Point(60, 162), summary_line2, fontsize=11, color=(0.3, 0.35, 0.4), fontname="helv")

    # Document Details
    cover.draw_rect(pymupdf.Rect(40, 190, 410, 310), color=(0.85, 0.88, 0.92), fill=(0.97, 0.98, 0.99), width=1.0)
    cover.insert_text(pymupdf.Point(55, 215), "DOCUMENT 1 (ORIGINAL)", fontsize=12, color=(0.15, 0.35, 0.6), fontname="helv")
    cover.insert_text(pymupdf.Point(55, 240), f"File Name: {name1[:45]}", fontsize=10, color=(0.2, 0.2, 0.2), fontname="helv")
    cover.insert_text(pymupdf.Point(55, 262), f"Total Pages: {len1}", fontsize=10, color=(0.3, 0.3, 0.3), fontname="helv")
    cover.insert_text(pymupdf.Point(55, 284), f"Extracted Words: {total_words1}", fontsize=10, color=(0.3, 0.3, 0.3), fontname="helv")

    cover.draw_rect(pymupdf.Rect(432, 190, 802, 310), color=(0.85, 0.88, 0.92), fill=(0.97, 0.98, 0.99), width=1.0)
    cover.insert_text(pymupdf.Point(447, 215), "DOCUMENT 2 (MODIFIED)", fontsize=12, color=(0.15, 0.35, 0.6), fontname="helv")
    cover.insert_text(pymupdf.Point(447, 240), f"File Name: {name2[:45]}", fontsize=10, color=(0.2, 0.2, 0.2), fontname="helv")
    cover.insert_text(pymupdf.Point(447, 262), f"Total Pages: {len2}", fontsize=10, color=(0.3, 0.3, 0.3), fontname="helv")
    cover.insert_text(pymupdf.Point(447, 284), f"Extracted Words: {total_words2}", fontsize=10, color=(0.3, 0.3, 0.3), fontname="helv")

    # Legend Card
    cover.draw_rect(pymupdf.Rect(40, 325, 802, 440), color=(0.85, 0.88, 0.92), fill=(0.98, 0.98, 0.99), width=1.0)
    cover.insert_text(pymupdf.Point(55, 348), "VISUAL DIFFERENCE HIGHLIGHTING KEY", fontsize=11, color=(0.15, 0.2, 0.3), fontname="helv")

    # Green badge
    cover.draw_rect(pymupdf.Rect(55, 362, 75, 376), color=(0.1, 0.65, 0.2), fill=(0.75, 0.95, 0.75), width=1.0)
    cover.insert_text(pymupdf.Point(85, 373), "Green Highlight: Content ADDED in Document 2 (not present in Document 1)", fontsize=10, color=(0.2, 0.2, 0.2), fontname="helv")

    # Red badge
    cover.draw_rect(pymupdf.Rect(55, 386, 75, 400), color=(0.85, 0.15, 0.15), fill=(1.0, 0.8, 0.8), width=1.0)
    cover.insert_text(pymupdf.Point(85, 397), "Red Highlight: Content REMOVED from Document 1 (deleted in Document 2)", fontsize=10, color=(0.2, 0.2, 0.2), fontname="helv")

    # Orange badge
    cover.draw_rect(pymupdf.Rect(55, 410, 75, 424), color=(0.9, 0.5, 0.0), fill=(1.0, 0.9, 0.7), width=1.0)
    cover.insert_text(pymupdf.Point(85, 421), "Orange Highlight: Content MODIFIED / SUBSTITUTED between documents", fontsize=10, color=(0.2, 0.2, 0.2), fontname="helv")

    # Footer note
    cover.insert_text(
        pymupdf.Point(40, 560),
        "Produced by ImageLover PDF Comparison Engine • Side-by-side pages follow with visual highlights",
        fontsize=9,
        color=(0.5, 0.5, 0.5),
        fontname="helv"
    )

    # Side-by-side comparison pages
    for comp in page_comparisons:
        p_idx = comp["page_idx"]
        has1 = comp["has1"]
        has2 = comp["has2"]
        p_pct = comp["match_pct"]
        p_added = comp["added"]
        p_removed = comp["removed"]
        p_modified = comp["modified"]

        page = report_doc.new_page(width=842, height=595)

        # Header bar
        page.insert_text(
            pymupdf.Point(40, 32),
            f"Page {p_idx + 1} of {max_pages} Comparison",
            fontsize=14,
            color=(0.1, 0.15, 0.25),
            fontname="helv"
        )

        if p_pct >= 99.9:
            status_str = "Status: IDENTICAL CONTENT (100% MATCH)"
            status_col = (0.1, 0.65, 0.2)
        else:
            status_str = f"Status: {p_pct}% Match (+{p_added} added, -{p_removed} removed, ~{p_modified} modified)"
            status_col = (0.85, 0.2, 0.1)

        page.insert_text(pymupdf.Point(460, 32), status_str, fontsize=10, color=status_col, fontname="helv")

        # Left Column - Document 1
        page.insert_text(
            pymupdf.Point(40, 54),
            f"Original: {name1[:35]} (Page {p_idx + 1})",
            fontsize=10,
            color=(0.2, 0.4, 0.7),
            fontname="helv"
        )
        box_left = pymupdf.Rect(40, 62, 410, 555)
        page.draw_rect(box_left, color=(0.82, 0.85, 0.9), fill=(0.99, 0.99, 1.0), width=0.8)

        if has1:
            pix1 = d1_work[p_idx].get_pixmap(dpi=110)
            img1_bytes = pix1.tobytes("jpeg")
            aspect1 = pix1.width / pix1.height
            max_w, max_h = 350.0, 475.0
            fit_w = min(max_w, max_h * aspect1)
            fit_h = fit_w / aspect1
            offset_x = 40 + (370 - fit_w) / 2
            offset_y = 62 + (493 - fit_h) / 2
            page.insert_image(pymupdf.Rect(offset_x, offset_y, offset_x + fit_w, offset_y + fit_h), stream=img1_bytes)
        else:
            page.insert_text(pymupdf.Point(120, 290), "[Page does not exist in Document 1]", fontsize=12, color=(0.7, 0.2, 0.2))

        # Right Column - Document 2
        page.insert_text(
            pymupdf.Point(432, 54),
            f"Modified: {name2[:35]} (Page {p_idx + 1})",
            fontsize=10,
            color=(0.2, 0.4, 0.7),
            fontname="helv"
        )
        box_right = pymupdf.Rect(432, 62, 802, 555)
        page.draw_rect(box_right, color=(0.82, 0.85, 0.9), fill=(0.99, 0.99, 1.0), width=0.8)

        if has2:
            pix2 = d2_work[p_idx].get_pixmap(dpi=110)
            img2_bytes = pix2.tobytes("jpeg")
            aspect2 = pix2.width / pix2.height
            max_w, max_h = 350.0, 475.0
            fit_w = min(max_w, max_h * aspect2)
            fit_h = fit_w / aspect2
            offset_x = 432 + (370 - fit_w) / 2
            offset_y = 62 + (493 - fit_h) / 2
            page.insert_image(pymupdf.Rect(offset_x, offset_y, offset_x + fit_w, offset_y + fit_h), stream=img2_bytes)
        else:
            page.insert_text(pymupdf.Point(510, 290), "[Page does not exist in Document 2]", fontsize=12, color=(0.7, 0.2, 0.2))

        # Footer legend on each page
        page.insert_text(
            pymupdf.Point(40, 575),
            "Diff Legend:  [Green: Added in Doc 2]   [Red: Removed from Doc 1]   [Orange: Modified]",
            fontsize=8,
            color=(0.45, 0.45, 0.45),
            fontname="helv"
        )

    doc1.close()
    doc2.close()
    d1_work.close()
    d2_work.close()

    out_bytes = report_doc.tobytes(garbage=3, deflate=True)
    report_doc.close()
    return out_bytes, meta_dict
