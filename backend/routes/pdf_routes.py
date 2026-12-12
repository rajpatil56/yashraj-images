import uuid
from typing import List, Optional
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, Request, HTTPException
from starlette.datastructures import UploadFile as StarletteUploadFile
from fastapi.responses import Response, JSONResponse

from backend.config import TEMP_DIR, ALLOWED_EXTENSIONS
from backend.utils.file_manager import create_job_directory, save_upload_file, safe_filename, cleanup_path
from backend.tasks import execute_task_logic

router = APIRouter(prefix="/api/pdf", tags=["PDF Processing"])


async def _handle_pdf_request(
    task_type: str,
    request: Request,
    file: Optional[UploadFile] = None,
    files: Optional[List[UploadFile]] = None
) -> Response:
    """Helper to parse form data and execute real PDF processing."""
    job_id = uuid.uuid4().hex
    job_dir = create_job_directory(job_id)

    # Parse multipart form
    form = await request.form()

    # Collect UploadFile objects, deduplicating by object identity
    seen_ids = set()
    uploaded_files: List[UploadFile] = []

    def _is_upload_file(obj):
        return (
            isinstance(obj, (UploadFile, StarletteUploadFile)) or
            (hasattr(obj, "filename") and hasattr(obj, "read"))
        )

    def _add_file(f):
        if _is_upload_file(f) and id(f) not in seen_ids:
            seen_ids.add(id(f))
            uploaded_files.append(f)

    # For Compare PDF, explicitly extract the two independent documents
    if task_type in ("compare", "compare-pdf", "compare_pdf"):
        doc1_file = form.get("file1")
        doc2_file = form.get("file2")
        files_list = [x for x in form.getlist("files") if _is_upload_file(x)]
        if _is_upload_file(doc1_file) and _is_upload_file(doc2_file):
            uploaded_files = [doc1_file, doc2_file]
        elif len(files_list) >= 2:
            uploaded_files = [files_list[0], files_list[1]]
        elif files and len(files) >= 2:
            uploaded_files = [files[0], files[1]]
        elif file and files_list and getattr(file, "filename", "") != getattr(files_list[0], "filename", ""):
            uploaded_files = [file, files_list[0]]

    if not uploaded_files:
        # First check explicitly injected file / files
        if file:
            _add_file(file)
        if files:
            for f in files:
                _add_file(f)

        # Then check any other files attached to the form
        for field_name in form.keys():
            if field_name in ("file", "files") and (file or files):
                continue
            for val in form.getlist(field_name):
                _add_file(val)

    if not uploaded_files and task_type != "html-to-pdf":
        raise HTTPException(status_code=400, detail="No document file was uploaded.")

    saved_paths = []
    original_names = []
    for idx, uf in enumerate(uploaded_files):
        fname = safe_filename(uf.filename or f"upload_{idx}.pdf")
        ext = Path(fname).suffix.lower()
        if ext and ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file format '{ext}'. Allowed extensions: PDF, DOCX, PPTX, XLSX, JPG, PNG."
            )
        dest = job_dir / f"in_{idx}_{fname}"
        await save_upload_file(uf, dest)
        saved_paths.append(str(dest))
        original_names.append(fname)

    # Extract parameters from form
    params = {}
    for k, v in form.items():
        if not isinstance(v, UploadFile):
            params[k] = v

    try:
        res = execute_task_logic(
            task_type=task_type,
            file_paths=saved_paths,
            original_filenames=original_names,
            params=params,
            job_id=job_id
        )

        headers = {
            "Content-Disposition": f'attachment; filename="{res["filename"]}"'
        }
        meta = res.get("meta", {})
        if "originalSize" in meta:
            headers["x-original-size"] = str(meta["originalSize"])
        if "compressedSize" in meta:
            headers["x-compressed-size"] = str(meta["compressedSize"])
        if "savingsPct" in meta:
            headers["x-savings-percent"] = str(meta["savingsPct"])
        if "savedBytes" in meta:
            headers["x-saved-bytes"] = str(meta["savedBytes"])
        if "alreadyOptimized" in meta:
            headers["x-already-optimized"] = "true" if meta["alreadyOptimized"] else "false"
        if "message" in meta and meta["message"]:
            headers["x-compress-message"] = str(meta["message"])
        if "matchPercentage" in meta:
            headers["x-match-percentage"] = str(meta["matchPercentage"])
        if "differencesCount" in meta:
            headers["x-differences-count"] = str(meta["differencesCount"])

        return Response(
            content=res["bytes"],
            media_type=res["mime_type"],
            headers=headers
        )
    finally:
        # Schedule cleanup of input files
        for p in saved_paths:
            cleanup_path(p)


# 1. Merge PDF
@router.post("/merge")
@router.post("/merge-pdf")
@router.post("/merge_pdf")
async def merge_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("merge", request, file, files)


# 2. Split PDF
@router.post("/split")
@router.post("/split-pdf")
@router.post("/split_pdf")
async def split_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("split", request, file, files)


# 3. Compress PDF
@router.post("/compress")
@router.post("/compress-pdf")
@router.post("/compress_pdf")
async def compress_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("compress", request, file, files)


# 4. PDF to Word
@router.post("/pdf-to-word")
@router.post("/pdf_to_word")
async def pdf_to_word_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("pdf-to-word", request, file, files)


# 5. Word to PDF
@router.post("/word-to-pdf")
@router.post("/word_to_pdf")
async def word_to_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("word-to-pdf", request, file, files)


# 6. PDF to PowerPoint
@router.post("/pdf-to-powerpoint")
@router.post("/pdf_to_powerpoint")
async def pdf_to_powerpoint_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("pdf-to-powerpoint", request, file, files)


# 7. PowerPoint to PDF
@router.post("/powerpoint-to-pdf")
@router.post("/powerpoint_to_pdf")
async def powerpoint_to_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("powerpoint-to-pdf", request, file, files)


# 8. PDF to Excel
@router.post("/pdf-to-excel")
@router.post("/pdf_to_excel")
async def pdf_to_excel_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("pdf-to-excel", request, file, files)


# 9. Excel to PDF
@router.post("/excel-to-pdf")
@router.post("/excel_to_pdf")
async def excel_to_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("excel-to-pdf", request, file, files)


# 10. Edit PDF
@router.post("/edit")
@router.post("/edit-pdf")
@router.post("/edit_pdf")
async def edit_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("edit", request, file, files)


# 11. PDF to JPG
@router.post("/pdf-to-jpg")
@router.post("/pdf_to_jpg")
async def pdf_to_jpg_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("pdf-to-jpg", request, file, files)


# 12. JPG to PDF
@router.post("/jpg-to-pdf")
@router.post("/jpg_to_pdf")
async def jpg_to_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("jpg-to-pdf", request, file, files)


# 13. Sign PDF
@router.post("/sign")
@router.post("/sign-pdf")
@router.post("/sign_pdf")
async def sign_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("sign", request, file, files)


# 14. Watermark PDF
@router.post("/watermark")
@router.post("/watermark-pdf")
@router.post("/watermark_pdf")
@router.post("/pdf-add-watermark")
async def watermark_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("watermark", request, file, files)


# 15. Rotate PDF
@router.post("/rotate")
@router.post("/rotate-pdf")
@router.post("/rotate_pdf")
async def rotate_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("rotate", request, file, files)


# 16. HTML to PDF
@router.post("/html-to-pdf")
@router.post("/html_to_pdf")
async def html_to_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("html-to-pdf", request, file, files)


# 17. Unlock PDF
@router.post("/unlock")
@router.post("/unlock-pdf")
@router.post("/unlock_pdf")
async def unlock_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("unlock", request, file, files)


# 18. Protect PDF
@router.post("/protect")
@router.post("/protect-pdf")
@router.post("/protect_pdf")
async def protect_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("protect", request, file, files)


# 19. Organize PDF
@router.post("/organize")
@router.post("/organize-pdf")
@router.post("/organize_pdf")
async def organize_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("organize", request, file, files)


# 20. Convert PDF to PDF/A
@router.post("/convert-pdf-to-pdfa")
@router.post("/convert_pdf_to_pdfa")
@router.post("/pdf-to-pdfa")
@router.post("/pdf_to_pdfa")
async def pdf_to_pdfa_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("convert-pdf-to-pdfa", request, file, files)


# 21. Repair PDF
@router.post("/repair")
@router.post("/repair-pdf")
@router.post("/repair_pdf")
async def repair_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("repair", request, file, files)


# 22. Page Numbers
@router.post("/page-numbers")
@router.post("/page-numbers-pdf")
@router.post("/page_numbers_pdf")
@router.post("/add-pdf-page-number")
async def page_numbers_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("page-numbers", request, file, files)


# 23. Scan to PDF / QR Code Scanner (OpenCV cv2.QRCodeDetector)
@router.post("/scan")
@router.post("/scan-pdf")
@router.post("/scan_pdf")
async def scan_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    form = await request.form()
    uploaded_file = file
    if not uploaded_file and files:
        uploaded_file = files[0]
    if not uploaded_file:
        for k in form.keys():
            v = form[k]
            if isinstance(v, UploadFile):
                uploaded_file = v
                break

    if not uploaded_file:
        raise HTTPException(status_code=400, detail="No image file was uploaded for QR code scanning.")

    filename = uploaded_file.filename or "upload.png"
    ext = Path(filename).suffix.lower()

    # Handle image formats for QR Code Scanning using OpenCV
    if ext in (".jpg", ".jpeg", ".png") or ext != ".pdf":
        file_bytes = await uploaded_file.read()
        from backend.services.qr_service import detect_and_decode_qr
        result = detect_and_decode_qr(file_bytes, filename=filename)
        status_code = 200 if result["success"] else 400
        return JSONResponse(status_code=status_code, content=result)

    return await _handle_pdf_request("scan", request, file, files)


# 24. OCR PDF
@router.post("/ocr")
@router.post("/ocr-pdf")
@router.post("/ocr_pdf")
async def ocr_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("ocr", request, file, files)


# 25. Compare PDF
@router.post("/compare")
@router.post("/compare-pdf")
@router.post("/compare_pdf")
async def compare_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("compare", request, file, files)


# 26. Redact PDF
@router.post("/redact")
@router.post("/redact-pdf")
@router.post("/redact_pdf")
async def redact_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("redact", request, file, files)


# 27. Crop PDF
@router.post("/crop")
@router.post("/crop-pdf")
@router.post("/crop_pdf")
async def crop_pdf_endpoint(request: Request, file: Optional[UploadFile] = None, files: Optional[List[UploadFile]] = None):
    return await _handle_pdf_request("crop", request, file, files)
