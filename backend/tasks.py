import os
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

from backend.celery_app import celery_app
from backend.services import (
    pdf_service,
    conversion_service,
    security_service,
    ocr_service,
)
from backend.services.stirling_client import stirling_client, run_sync
from backend.workers.job_store import update_job_progress, set_job_completed, set_job_failed
from backend.utils.file_manager import create_job_directory
from backend.utils.exceptions import PDFProcessingError

logger = logging.getLogger("tasks")
logger.setLevel(logging.INFO)


def execute_task_logic(
    task_type: str,
    file_paths: List[str],
    original_filenames: List[str],
    params: Dict[str, Any],
    job_id: str,
    progress_callback = None
) -> Dict[str, Any]:
    """
    Core executor that processes authentic PDF/document files for all 28 tools.
    Prioritizes Stirling-PDF service when available, with automatic high-fidelity
    native fallback if Stirling-PDF is offline or returns an error.
    Updates progress through progress_callback(progress_percentage, status_str).
    """
    def report(pct: int, msg: str = "processing"):
        if progress_callback:
            progress_callback(pct, msg)
        update_job_progress(job_id, pct, msg)

    report(10, "loading files")

    # Read binary files from disk
    files_data = []
    for p in file_paths:
        with open(p, "rb") as f:
            files_data.append(f.read())

    if not files_data and task_type != "html-to-pdf":
        raise PDFProcessingError("No input file provided.")

    first_file = files_data[0] if files_data else b""
    base_name = original_filenames[0] if original_filenames else "document.pdf"
    stem = Path(base_name).stem

    job_dir = create_job_directory(job_id)

    report(30, "dispatching operation")

    output_filename = f"processed_{stem}.pdf"
    mime_type = "application/pdf"
    meta = {}
    stirling_active = stirling_client.is_available()

    # 1. Merge PDF
    if task_type in ("merge", "merge-pdf", "merge_pdf"):
        report(50, "merging documents")
        merged = False
        if stirling_active:
            try:
                logger.info("Executing merge_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.merge_pdfs(files_data, original_filenames))
                merged = True
            except Exception as e:
                logger.warning(f"Stirling merge failed, falling back to native engine: {e}")
        if not merged:
            result_bytes = pdf_service.merge_pdfs(files_data)
        output_filename = f"merged_{stem}.pdf"

    # 2. Split PDF
    elif task_type in ("split", "split-pdf", "split_pdf"):
        from_p = params.get("from_page")
        to_p = params.get("to_page")
        split_mode = params.get("split_mode", "range")
        ranges = params.get("ranges")
        fixed_range = params.get("fixed_range")
        merge_after = str(params.get("merge_after_ranges", "false")).lower() in ("true", "1")
        report(50, "splitting pages")
        split_done = False
        if stirling_active and split_mode in ("range", "all") and not merge_after:
            try:
                page_nums = f"{from_p or 1}-{to_p or 1}" if split_mode == "range" else (ranges or "all")
                logger.info(f"Executing split_pdf via Stirling-PDF engine (pages: {page_nums})...")
                result_bytes = run_sync(stirling_client.split_pdf(first_file, page_numbers=page_nums))
                split_done = True
            except Exception as e:
                logger.warning(f"Stirling split failed, falling back to native engine: {e}")
        if not split_done:
            result_bytes = pdf_service.split_pdf(
                first_file,
                from_page=from_p,
                to_page=to_p,
                split_mode=split_mode,
                ranges=ranges,
                fixed_range=int(fixed_range) if fixed_range and str(fixed_range).isdigit() else None,
                merge_after_ranges=merge_after
            )
        if result_bytes[:4] == b"PK\x03\x04":
            output_filename = f"split_{stem}.zip"
            mime_type = "application/zip"
        else:
            output_filename = f"split_{stem}.pdf"

    # 3. Compress PDF
    elif task_type in ("compress", "compress-pdf", "compress_pdf"):
        level = params.get("level", "recommended")
        target_pct = params.get("target_percent") or params.get("slider_value")
        target_kb = params.get("target_size_kb")
        target_pct_int = int(target_pct) if target_pct and str(target_pct).isdigit() else None
        target_kb_int = int(target_kb) if target_kb and str(target_kb).isdigit() else None
        report(50, "optimizing streams, subsetting fonts, and calibrating images")

        res = pdf_service.compress_pdf(
            first_file,
            level=level,
            target_percent=target_pct_int,
            target_size_kb=target_kb_int
        )
        if len(res) == 5:
            result_bytes, orig_sz, comp_sz, savings, comp_meta = res
        else:
            result_bytes, orig_sz, comp_sz, savings = res
            comp_meta = {}

        output_filename = f"compressed_{stem}.pdf"
        meta = {
            "originalSize": orig_sz,
            "compressedSize": comp_sz,
            "savingsPct": savings,
            "savedBytes": comp_meta.get("savedBytes", max(0, orig_sz - comp_sz)),
            "alreadyOptimized": comp_meta.get("alreadyOptimized", False),
            "message": comp_meta.get("message", "")
        }

    # 4. PDF to Word
    elif task_type in ("pdf-to-word", "pdf_to_word"):
        report(50, "extracting structured text and tables to docx")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing pdf_to_word via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.pdf_to_word(first_file))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling pdf_to_word failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = conversion_service.pdf_to_word(first_file)
        output_filename = f"{stem}.docx"
        mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    # 5. Word to PDF
    elif task_type in ("word-to-pdf", "word_to_pdf"):
        report(50, "rendering word document to pdf")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing word_to_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.file_to_pdf(first_file, filename=base_name))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling word_to_pdf failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = conversion_service.word_to_pdf(first_file, filename=base_name)
        output_filename = f"{stem}.pdf"

    # 6. PDF to PowerPoint
    elif task_type in ("pdf-to-powerpoint", "pdf_to_powerpoint"):
        report(50, "generating powerpoint slides from pdf")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing pdf_to_powerpoint via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.pdf_to_presentation(first_file))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling pdf_to_powerpoint failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = conversion_service.pdf_to_powerpoint(first_file)
        output_filename = f"{stem}.pptx"
        mime_type = "application/vnd.openxmlformats-officedocument.presentationml.presentation"

    # 7. PowerPoint to PDF
    elif task_type in ("powerpoint-to-pdf", "powerpoint_to_pdf"):
        report(50, "rendering presentation slides to pdf")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing powerpoint_to_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.file_to_pdf(first_file, filename=base_name))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling powerpoint_to_pdf failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = conversion_service.powerpoint_to_pdf(first_file, filename=base_name)
        output_filename = f"{stem}.pdf"

    # 8. PDF to Excel
    elif task_type in ("pdf-to-excel", "pdf_to_excel"):
        report(50, "extracting tables to spreadsheet")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing pdf_to_excel via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.pdf_to_excel(first_file))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling pdf_to_excel failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = conversion_service.pdf_to_excel(first_file)
        output_filename = f"{stem}.xlsx"
        mime_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    # 9. Excel to PDF
    elif task_type in ("excel-to-pdf", "excel_to_pdf"):
        report(50, "formatting spreadsheet into vector pdf")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing excel_to_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.file_to_pdf(first_file, filename=base_name))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling excel_to_pdf failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = conversion_service.excel_to_pdf(first_file, filename=base_name)
        output_filename = f"{stem}.pdf"

    # 10. PDF to JPG
    elif task_type in ("pdf-to-jpg", "pdf_to_jpg"):
        report(50, "rendering pdf pages to high-resolution jpeg")
        dpi = int(params.get("dpi", 150))
        converted = False
        if stirling_active:
            try:
                logger.info("Executing pdf_to_jpg via Stirling-PDF engine...")
                raw_bytes = run_sync(stirling_client.pdf_to_images(first_file, image_format="jpeg", dpi=dpi))
                is_zip = raw_bytes[:4] == b"PK\x03\x04"
                result_bytes = raw_bytes
                output_filename = f"{stem}_images.zip" if is_zip else f"{stem}_page_1.jpg"
                mime_type = "application/zip" if is_zip else "image/jpeg"
                converted = True
            except Exception as e:
                logger.warning(f"Stirling pdf_to_jpg failed, falling back to native engine: {e}")
        if not converted:
            result_bytes, is_zip, out_name = conversion_service.pdf_to_jpg(first_file, dpi=dpi)
            output_filename = f"{stem}_{out_name}"
            mime_type = "application/zip" if is_zip else "image/jpeg"

    # 11. JPG to PDF
    elif task_type in ("jpg-to-pdf", "jpg_to_pdf"):
        report(50, "compiling images into unified pdf")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing jpg_to_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.images_to_pdf(files_data, original_filenames))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling jpg_to_pdf failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = conversion_service.jpg_to_pdf(files_data)
        output_filename = f"{stem}_converted.pdf"

    # 12. Sign PDF
    elif task_type in ("sign", "sign-pdf", "sign_pdf"):
        report(50, "embedding verified digital signature stamp")
        signer = params.get("signer_name") or params.get("name") or "Verified Signer"
        reason = params.get("reason", "Digitally verified and approved")

        # Check if signature image was uploaded or passed as data URL / bytes
        sig_img_bytes = None
        if len(files_data) > 1:
            sig_img_bytes = files_data[1]
        elif "signature_data" in params:
            import base64
            data_url = params["signature_data"]
            if "," in data_url:
                data_url = data_url.split(",", 1)[1]
            try:
                sig_img_bytes = base64.b64decode(data_url)
            except Exception as e:
                logger.warning(f"Failed to decode signature data URL: {e}")

        pages_param = params.get("signature_pages") or params.get("pages") or "1"
        try:
            x_pct = float(params.get("pos_x_pct", 0.65))
            y_pct = float(params.get("pos_y_pct", 0.80))
            width_pt = float(params.get("width_pt", 180.0))
            height_pt = float(params.get("height_pt", 60.0))
        except (ValueError, TypeError):
            x_pct, y_pct, width_pt, height_pt = 0.65, 0.80, 180.0, 60.0

        result_bytes = security_service.sign_pdf(
            first_file,
            signer_name=signer,
            reason=reason,
            signature_img_bytes=sig_img_bytes,
            pages=pages_param,
            x_pct=x_pct,
            y_pct=y_pct,
            width_pt=width_pt,
            height_pt=height_pt
        )
        output_filename = f"signed_{stem}.pdf"

    # 13. Watermark PDF
    elif task_type in ("watermark", "watermark-pdf", "watermark_pdf", "pdf-add-watermark"):
        report(50, "applying vector watermark stamp")
        text = params.get("text") or params.get("watermark_text") or "CONFIDENTIAL"
        opacity = float(params.get("opacity", 0.3))
        rotation = int(params.get("rotation", 45))
        converted = False
        if stirling_active:
            try:
                logger.info("Executing watermark_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.watermark_pdf(first_file, text=text, opacity=opacity, rotation=rotation))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling watermark failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = pdf_service.watermark_pdf(first_file, text=text, opacity=opacity, rotation=rotation)
        output_filename = f"watermarked_{stem}.pdf"

    # 14. Rotate PDF
    elif task_type in ("rotate", "rotate-pdf", "rotate_pdf"):
        report(50, "applying page rotation")
        angle = int(params.get("angle", 90))
        page_num = params.get("page_num")
        converted = False
        if stirling_active and not page_num:
            try:
                logger.info(f"Executing rotate_pdf via Stirling-PDF engine (angle: {angle})...")
                result_bytes = run_sync(stirling_client.rotate_pdf(first_file, angle=angle))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling rotate failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = pdf_service.rotate_pdf(first_file, angle=angle, page_num=int(page_num) if page_num else None)
        output_filename = f"rotated_{stem}.pdf"

    # 15. HTML to PDF
    elif task_type in ("html-to-pdf", "html_to_pdf"):
        report(40, "rendering html to pdf")
        html_code = params.get("html", "")
        url = params.get("url")
        if not html_code and first_file:
            for enc in ("utf-8-sig", "utf-8", "latin1", "cp1252"):
                try:
                    html_code = first_file.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue

        if not html_code and not url:
            raise ValidationError("No HTML content or URL provided for conversion.")

        converted = False
        result_bytes = None

        # 1. Primary: High-Fidelity Chromium Browser Engine (Wait for full render, styles, images, tables)
        try:
            logger.info("Executing html_to_pdf via High-Fidelity Chromium Engine...")
            result_bytes = conversion_service.html_to_pdf(html_content=html_code, url=url)
            if result_bytes and len(result_bytes) > 500:
                converted = True
        except Exception as e:
            logger.warning(f"Chromium HTML-to-PDF failed, falling back to Stirling-PDF: {e}")

        # 2. Secondary: Stirling-PDF WeasyPrint
        if not converted and stirling_active:
            try:
                logger.info("Executing html_to_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.html_to_pdf(
                    html_bytes=html_code.encode("utf-8") if html_code else (first_file if first_file else None),
                    url=url
                ))
                if result_bytes and len(result_bytes) > 500:
                    converted = True
            except Exception as e:
                logger.warning(f"Stirling html_to_pdf failed: {e}")

        # 3. Third: Fallback to LibreOffice / Native
        if not converted:
            result_bytes = conversion_service.html_to_pdf(html_content=html_code, url=url)

        output_filename = f"{stem}.pdf" if stem and stem != "document" else "webpage.pdf"

    # 16. Unlock PDF
    elif task_type in ("unlock", "unlock-pdf", "unlock_pdf"):
        report(50, "decrypting pdf document")
        password = params.get("password", "")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing unlock_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.unlock_pdf(first_file, password=password))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling unlock failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = pdf_service.unlock_pdf(first_file, password=password)
        output_filename = f"unlocked_{stem}.pdf"

    # 17. Protect PDF
    elif task_type in ("protect", "protect-pdf", "protect_pdf"):
        report(50, "encrypting document with aes-256")
        password = params.get("password") or params.get("user_password") or "123456"
        converted = False
        if stirling_active:
            try:
                logger.info("Executing protect_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.protect_pdf(first_file, password=password, key_length=256))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling protect failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = pdf_service.protect_pdf(first_file, user_password=password)
        output_filename = f"protected_{stem}.pdf"

    # 18. Organize PDF
    elif task_type in ("organize", "organize-pdf", "organize_pdf"):
        report(50, "rearranging pages")
        order = params.get("page_order")
        if isinstance(order, str):
            order = [int(p.strip()) for p in order.split(",") if p.strip().isdigit()]
        del_pages = params.get("delete_pages")
        if isinstance(del_pages, str):
            del_pages = [int(p.strip()) for p in del_pages.split(",") if p.strip().isdigit()]
        rotations = params.get("rotations")
        if isinstance(rotations, str):
            try:
                import json
                rotations = json.loads(rotations)
            except Exception:
                rotations = None
        has_rotations = bool(rotations and any(int(v) % 360 != 0 for v in rotations.values()))
        converted = False
        if stirling_active and order and not del_pages and not has_rotations:
            try:
                logger.info("Executing organize_pdf via Stirling-PDF engine...")
                page_str = ",".join(str(p) for p in order)
                result_bytes = run_sync(stirling_client.organize_pdf(first_file, page_numbers=page_str))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling organize failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = pdf_service.organize_pdf(first_file, page_order=order, delete_pages=del_pages, rotations=rotations)
        output_filename = f"organized_{stem}.pdf"

    # 19. Convert PDF to PDF/A
    elif task_type in ("convert-pdf-to-pdfa", "convert_pdf_to_pdfa", "pdf-to-pdfa", "pdf_to_pdfa"):
        report(50, "converting to pdf/a-1b archiving standard")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing pdf_to_pdfa via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.pdf_to_pdfa(first_file))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling pdf_to_pdfa failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = ocr_service.pdf_to_pdfa(first_file)
        output_filename = f"pdfa_{stem}.pdf"

    # 20. Repair PDF
    elif task_type in ("repair", "repair-pdf", "repair_pdf"):
        report(50, "rebuilding cross-reference tables and streams")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing repair_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.repair_pdf(first_file))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling repair failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = ocr_service.repair_pdf(first_file)
        output_filename = f"repaired_{stem}.pdf"

    # 21. Page Numbers
    elif task_type in ("page-numbers", "page-numbers-pdf", "page_numbers_pdf", "add-pdf-page-number"):
        report(50, "stamping page numbers")
        pos = params.get("position", "bottom-right")
        fmt = params.get("format", "Page {n} of {total}")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing add_page_numbers via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.add_page_numbers(first_file, position=pos, page_number_format=fmt))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling add_page_numbers failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = pdf_service.page_numbers_pdf(first_file, position=pos, format_str=fmt)
        output_filename = f"numbered_{stem}.pdf"

    # 22. Scan to PDF
    elif task_type in ("scan", "scan-pdf", "scan_pdf"):
        report(50, "applying realistic document scanner filter")
        converted = False
        if stirling_active:
            try:
                logger.info("Executing scan_pdf via Stirling-PDF scanner-effect engine...")
                result_bytes = run_sync(stirling_client.scan_pdf(first_file))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling scan_pdf failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = ocr_service.scan_pdf(first_file)
        output_filename = f"scanned_{stem}.pdf"

    # 23. OCR PDF
    elif task_type in ("ocr", "ocr-pdf", "ocr_pdf"):
        report(50, "generating searchable text layer")
        lang = params.get("lang", "eng")
        converted = False
        if stirling_active:
            try:
                logger.info(f"Executing ocr_pdf via Stirling-PDF engine (lang: {lang})...")
                result_bytes = run_sync(stirling_client.ocr_pdf(first_file, languages=lang))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling ocr failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = ocr_service.ocr_pdf(first_file, lang=lang)
        output_filename = f"ocr_{stem}.pdf"

    # 24. Compare PDF
    elif task_type in ("compare", "compare-pdf", "compare_pdf"):
        report(50, "generating visual and textual comparison report")
        second_file = files_data[1] if len(files_data) > 1 else files_data[0]
        name1 = original_filenames[0] if len(original_filenames) > 0 else "Document 1"
        name2 = original_filenames[1] if len(original_filenames) > 1 else "Document 2"
        res = security_service.compare_pdf(first_file, second_file, name1=name1, name2=name2)
        if isinstance(res, tuple):
            result_bytes, comp_meta = res
            meta.update(comp_meta)
        else:
            result_bytes = res
        output_filename = f"comparison_report_{stem}.pdf"

    # 25. Redact PDF
    elif task_type in ("redact", "redact-pdf", "redact_pdf"):
        report(50, "permanently redacting sensitive text and vectors")
        mode = params.get("mode", "manual")
        target_text = None
        if mode == "bulk" or ("target_text" in params and mode != "manual"):
            target_text = params.get("target_text") or params.get("text")
        pages = params.get("pages", "all")
        raw_boxes = params.get("boxes")
        boxes = None
        if raw_boxes:
            import json
            try:
                boxes = json.loads(raw_boxes) if isinstance(raw_boxes, str) else raw_boxes
            except Exception as e:
                logger.warning(f"Failed to parse redaction boxes: {e}")
                boxes = None

        result_bytes = security_service.redact_pdf(
            first_file,
            target_text=target_text,
            boxes=boxes,
            pages=pages
        )
        output_filename = f"redacted_{stem}.pdf"

    # 26. Crop PDF
    elif task_type in ("crop", "crop-pdf", "crop_pdf"):
        report(50, "cropping page dimensions")
        left = float(params.get("left", 20))
        top = float(params.get("top", 20))
        right = float(params.get("right", 20))
        bottom = float(params.get("bottom", 20))
        converted = False
        if stirling_active and all(k in params for k in ("x", "y", "width", "height")):
            try:
                logger.info("Executing crop_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.crop_pdf(
                    first_file,
                    x=float(params["x"]),
                    y=float(params["y"]),
                    width=float(params["width"]),
                    height=float(params["height"])
                ))
                converted = True
            except Exception as e:
                logger.warning(f"Stirling crop failed, falling back to native engine: {e}")
        if not converted:
            result_bytes = pdf_service.crop_pdf(first_file, left=left, top=top, right=right, bottom=bottom)
        output_filename = f"cropped_{stem}.pdf"

    # 28. Edit PDF
    elif task_type in ("edit", "edit-pdf", "edit_pdf"):
        report(50, "applying edits and annotations via Stirling-PDF")
        annotations = params.get("annotations", [])
        edited = False
        if stirling_active:
            try:
                logger.info("Executing edit_pdf via Stirling-PDF engine...")
                result_bytes = run_sync(stirling_client.edit_pdf(first_file, annotations=annotations))
                edited = True
            except Exception as e:
                logger.warning(f"Stirling edit_pdf failed, falling back to native engine: {e}")
        if not edited:
            result_bytes = ocr_service.edit_pdf(first_file, text_annotations=annotations)
        output_filename = f"edited_{stem}.pdf"

    else:
        raise PDFProcessingError(f"Unknown PDF operation: {task_type}")

    report(85, "saving output")
    dest_path = job_dir / output_filename
    with open(dest_path, "wb") as f:
        f.write(result_bytes)

    report(100, "completed")
    set_job_completed(job_id, str(dest_path), output_filename, mime_type, meta)

    return {
        "job_id": job_id,
        "output_path": str(dest_path),
        "filename": output_filename,
        "mime_type": mime_type,
        "bytes": result_bytes,
        "meta": meta
    }


@celery_app.task(bind=True, name="tasks.process_job")
def process_job_celery(
    self,
    task_type: str,
    file_paths: List[str],
    original_filenames: List[str],
    params: Dict[str, Any],
    job_id: str
):
    """Celery background worker task entrypoint."""
    def progress_callback(pct: int, msg: str):
        self.update_state(state="PROGRESS", meta={"progress": pct, "status": msg})

    try:
        res = execute_task_logic(task_type, file_paths, original_filenames, params, job_id, progress_callback)
        return {
            "status": "completed",
            "progress": 100,
            "filename": res["filename"],
            "meta": res["meta"]
        }
    except Exception as e:
        set_job_failed(job_id, str(e))
        self.update_state(state="FAILURE", meta={"error": str(e)})
        raise
