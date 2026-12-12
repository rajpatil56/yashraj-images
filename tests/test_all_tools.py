import io
import pytest
import pymupdf
import pikepdf
from fastapi.testclient import TestClient

from backend.main import app
from backend.services import (
    pdf_service,
    conversion_service,
    security_service,
    ocr_service,
)
from backend.services.validation_service import validate_pdf_content

client = TestClient(app)


def test_health_endpoint():
    """Verify system health endpoint returns 200 OK and PDF engines status."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["backend"] == "FastAPI (Python 3.11)"
    assert data["pdf_engines"]["pymupdf"] is True


# Tool 1: Merge PDF
def test_merge_pdf(sample_pdf_bytes, second_sample_pdf_bytes):
    merged = pdf_service.merge_pdfs([sample_pdf_bytes, second_sample_pdf_bytes])
    assert validate_pdf_content(merged)
    doc = pymupdf.open(stream=merged, filetype="pdf")
    assert len(doc) == 4  # 3 pages + 1 page
    doc.close()


# Tool 2: Split PDF
def test_split_pdf(sample_pdf_bytes):
    split = pdf_service.split_pdf(sample_pdf_bytes, from_page=1, to_page=2)
    assert validate_pdf_content(split)
    doc = pymupdf.open(stream=split, filetype="pdf")
    assert len(doc) == 2
    doc.close()


# Tool 3: Compress PDF
def test_compress_pdf(sample_pdf_bytes):
    comp, orig_sz, comp_sz, savings = pdf_service.compress_pdf(sample_pdf_bytes, level="recommended")
    assert validate_pdf_content(comp)
    assert orig_sz > 0
    assert comp_sz > 0

    # Test Custom Slider
    custom_comp, c_orig, c_sz, c_sav = pdf_service.compress_pdf(sample_pdf_bytes, level="custom", target_percent=60)
    assert validate_pdf_content(custom_comp)
    assert c_orig > 0
    assert c_sz > 0


# Tool 4: PDF to Word
def test_pdf_to_word(sample_pdf_bytes):
    docx_bytes = conversion_service.pdf_to_word(sample_pdf_bytes)
    assert len(docx_bytes) > 0
    assert docx_bytes.startswith(b"PK\x03\x04")  # Valid docx zip container

    # Test Anti-Blank Protection on image-only/drawing PDF
    blank_doc = pymupdf.open()
    p = blank_doc.new_page()
    p.draw_circle((150, 150), 50, color=(0.8, 0.2, 0.2), fill=(0.9, 0.9, 0.9))
    drawing_pdf = blank_doc.tobytes()
    blank_doc.close()
    
    docx_drawing = conversion_service.pdf_to_word(drawing_pdf)
    assert len(docx_drawing) > 5000  # Full visual content preserved in Word, never blank!


# Tool 5: Word to PDF
def test_word_to_pdf(sample_docx_bytes):
    pdf_bytes = conversion_service.word_to_pdf(sample_docx_bytes)
    assert validate_pdf_content(pdf_bytes)


# Tool 6: PDF to PowerPoint
def test_pdf_to_powerpoint(sample_pdf_bytes):
    pptx_bytes = conversion_service.pdf_to_powerpoint(sample_pdf_bytes)
    assert len(pptx_bytes) > 0
    assert pptx_bytes.startswith(b"PK\x03\x04")


# Tool 7: PowerPoint to PDF
def test_powerpoint_to_pdf(sample_pptx_bytes):
    pdf_bytes = conversion_service.powerpoint_to_pdf(sample_pptx_bytes)
    assert validate_pdf_content(pdf_bytes)


# Tool 8: PDF to Excel
def test_pdf_to_excel(sample_pdf_bytes):
    xlsx_bytes = conversion_service.pdf_to_excel(sample_pdf_bytes)
    assert len(xlsx_bytes) > 0
    assert xlsx_bytes.startswith(b"PK\x03\x04")


# Tool 9: Excel to PDF
def test_excel_to_pdf(sample_xlsx_bytes):
    pdf_bytes = conversion_service.excel_to_pdf(sample_xlsx_bytes)
    assert validate_pdf_content(pdf_bytes)


# Tool 10: Edit PDF
def test_edit_pdf(sample_pdf_bytes):
    annotations = [{"page": 1, "text": "EDITED_BY_YASHRAJ_ENGINE", "x": 50, "y": 300, "fontSize": 14}]
    edited = ocr_service.edit_pdf(sample_pdf_bytes, text_annotations=annotations)
    assert validate_pdf_content(edited)
    doc = pymupdf.open(stream=edited, filetype="pdf")
    page_text = doc[0].get_text()
    assert "EDITED_BY_YASHRAJ_ENGINE" in page_text
    doc.close()


# Tool 11: PDF to JPG
def test_pdf_to_jpg(sample_pdf_bytes):
    img_data, is_zip, filename = conversion_service.pdf_to_jpg(sample_pdf_bytes, dpi=100)
    assert len(img_data) > 0
    assert is_zip is True  # 3 pages produces zip
    assert filename.endswith(".zip")


# Tool 12: JPG to PDF
def test_jpg_to_pdf(sample_image_bytes):
    pdf_bytes = conversion_service.jpg_to_pdf([sample_image_bytes])
    assert validate_pdf_content(pdf_bytes)
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    assert len(doc) == 1
    doc.close()


# Tool 13: Sign PDF
def test_sign_pdf(sample_pdf_bytes):
    signed = security_service.sign_pdf(sample_pdf_bytes, signer_name="Antigravity Test Signer", reason="Approved")
    assert validate_pdf_content(signed)
    doc = pymupdf.open(stream=signed, filetype="pdf")
    text = doc[0].get_text()
    assert "Antigravity Test Signer" in text
    assert "DIGITALLY VERIFIED SIGNATURE" in text
    doc.close()


# Tool 14: Watermark PDF
def test_watermark_pdf(sample_pdf_bytes):
    watermarked = pdf_service.watermark_pdf(sample_pdf_bytes, text="TEST_WATERMARK_STAMP", opacity=0.4)
    assert validate_pdf_content(watermarked)
    doc = pymupdf.open(stream=watermarked, filetype="pdf")
    text = doc[0].get_text()
    assert "TEST_WATERMARK_STAMP" in text
    doc.close()


# Tool 15: Rotate PDF
def test_rotate_pdf(sample_pdf_bytes):
    rotated = pdf_service.rotate_pdf(sample_pdf_bytes, angle=90)
    assert validate_pdf_content(rotated)
    doc = pymupdf.open(stream=rotated, filetype="pdf")
    assert doc[0].rotation == 90
    doc.close()


# Tool 16: HTML to PDF
def test_html_to_pdf():
    html_sample = "<html><head><title>Test Page</title></head><body><h1>Heading 1</h1><p>Test HTML to PDF</p></body></html>"
    pdf_bytes = conversion_service.html_to_pdf(html_content=html_sample)
    assert validate_pdf_content(pdf_bytes)
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    assert len(doc) >= 1
    doc.close()


# Tool 17 & 18: Protect & Unlock PDF
def test_protect_and_unlock_pdf(sample_pdf_bytes):
    pwd = "SecuredPassword123"
    protected = pdf_service.protect_pdf(sample_pdf_bytes, user_password=pwd)
    assert validate_pdf_content(protected)

    # Verify protected document cannot be opened without password
    with pytest.raises(Exception):
        pikepdf.open(io.BytesIO(protected))

    # Verify unlocking with password
    unlocked = pdf_service.unlock_pdf(protected, password=pwd)
    assert validate_pdf_content(unlocked)

    # Verify unlocked document can be opened directly
    with pikepdf.open(io.BytesIO(unlocked)) as pike_doc:
        assert len(pike_doc.pages) == 3


# Tool 19: Organize PDF
def test_organize_pdf(sample_pdf_bytes):
    # Reorder to [3, 1], deleting page 2
    organized = pdf_service.organize_pdf(sample_pdf_bytes, page_order=[3, 1])
    assert validate_pdf_content(organized)
    doc = pymupdf.open(stream=organized, filetype="pdf")
    assert len(doc) == 2
    assert "Page 3" in doc[0].get_text()
    doc.close()


# Tool 20: PDF to PDF/A
def test_pdf_to_pdfa(sample_pdf_bytes):
    pdfa = ocr_service.pdf_to_pdfa(sample_pdf_bytes)
    assert validate_pdf_content(pdfa)
    with pikepdf.open(io.BytesIO(pdfa)) as doc:
        assert doc.pdf_version == "1.4"
        with doc.open_metadata() as meta:
            assert meta["pdfaid:part"] == "1"
            assert meta["pdfaid:conformance"] == "B"


# Tool 21: Repair PDF
def test_repair_pdf(sample_pdf_bytes):
    repaired = ocr_service.repair_pdf(sample_pdf_bytes)
    assert validate_pdf_content(repaired)


# Tool 22: Page Numbers
def test_page_numbers(sample_pdf_bytes):
    numbered = pdf_service.page_numbers_pdf(sample_pdf_bytes, position="bottom-center", format_str="Doc Page {n} of {total}")
    assert validate_pdf_content(numbered)
    doc = pymupdf.open(stream=numbered, filetype="pdf")
    assert "Doc Page 1 of 3" in doc[0].get_text()
    doc.close()


# Tool 23: Scan to PDF
def test_scan_pdf(sample_pdf_bytes):
    scanned = ocr_service.scan_pdf(sample_pdf_bytes)
    assert validate_pdf_content(scanned)
    doc = pymupdf.open(stream=scanned, filetype="pdf")
    assert len(doc) == 3
    doc.close()


# Tool 24: OCR PDF
def test_ocr_pdf(sample_pdf_bytes):
    ocr_res = ocr_service.ocr_pdf(sample_pdf_bytes, lang="eng")
    assert validate_pdf_content(ocr_res)


# Tool 25: Compare PDF
def test_compare_pdf(sample_pdf_bytes, second_sample_pdf_bytes):
    report = security_service.compare_pdf(sample_pdf_bytes, second_sample_pdf_bytes)
    assert validate_pdf_content(report)
    doc = pymupdf.open(stream=report, filetype="pdf")
    assert "PDF COMPARISON REPORT" in doc[0].get_text()
    doc.close()


# Tool 26: Redact PDF
def test_redact_pdf(sample_pdf_bytes):
    # Redact secret token
    redacted = security_service.redact_pdf(sample_pdf_bytes, target_text="SECRET_KEY_9988")
    assert validate_pdf_content(redacted)
    doc = pymupdf.open(stream=redacted, filetype="pdf")
    all_text = "".join(p.get_text() for p in doc)
    assert "SECRET_KEY_9988" not in all_text  # Genuinely removed!
    doc.close()


# Tool 27: Crop PDF
def test_crop_pdf(sample_pdf_bytes):
    cropped = pdf_service.crop_pdf(sample_pdf_bytes, left=30, top=30, right=30, bottom=30)
    assert validate_pdf_content(cropped)


# Tool 28: PDF Forms
def test_pdf_forms(sample_pdf_bytes):
    forms_out, fields = ocr_service.pdf_forms(sample_pdf_bytes)
    assert validate_pdf_content(forms_out)
    assert isinstance(fields, dict)


# Test Direct API Route Execution
def test_api_merge_route(sample_pdf_bytes, second_sample_pdf_bytes):
    response = client.post(
        "/api/pdf/merge-pdf",
        files=[
            ("files", ("doc1.pdf", sample_pdf_bytes, "application/pdf")),
            ("files", ("doc2.pdf", second_sample_pdf_bytes, "application/pdf"))
        ]
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert "merged_" in response.headers.get("content-disposition", "")
    assert validate_pdf_content(response.content)


# Test Background Job Lifecycle
def test_job_lifecycle(sample_pdf_bytes):
    # 1. Create Job
    res = client.post(
        "/api/jobs/create",
        data={"task_type": "compress-pdf", "level": "recommended"},
        files={"file": ("test.pdf", sample_pdf_bytes, "application/pdf")}
    )
    assert res.status_code == 200
    job_id = res.json()["job_id"]
    assert job_id is not None

    # 2. Check Status
    status_res = client.get(f"/api/jobs/{job_id}/status")
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert status_data["job_id"] == job_id

    # 3. Wait a moment for in-process execution and check download
    import time
    for _ in range(20):
        s = client.get(f"/api/jobs/{job_id}/status").json()
        if s["status"] in ("completed", "failed"):
            break
        time.sleep(0.2)

    dl_res = client.get(f"/api/jobs/{job_id}/download")
    assert dl_res.status_code == 200
    assert validate_pdf_content(dl_res.content)


def test_invalid_file_extension_rejection():
    """Verify that attempting to upload an unauthorized file extension is rejected with HTTP 400."""
    res = client.post(
        "/api/pdf/merge-pdf",
        files=[("files", ("malicious.exe", b"MZ_binary_executable", "application/octet-stream"))]
    )
    assert res.status_code == 400
    assert "unsupported file format" in res.json().get("detail", "").lower()


def test_corrupt_pdf_content_rejection():
    """Verify that sending non-PDF data to PDF routes is caught and rejected."""
    res = client.post(
        "/api/pdf/rotate-pdf",
        files=[("file", ("corrupted.pdf", b"NOT_A_VALID_PDF_HEADER", "application/pdf"))]
    )
    assert res.status_code in (400, 422)
