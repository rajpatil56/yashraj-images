import io
import sys
from pathlib import Path
import pytest
import pymupdf
from PIL import Image
import docx
import pptx
import openpyxl

# Ensure backend can be imported
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    """Generate an authentic 3-page test PDF with text, vector graphics, and metadata."""
    doc = pymupdf.open()
    for i in range(3):
        page = doc.new_page(width=595, height=842)
        page.insert_text(
            pymupdf.Point(50, 72),
            f"Test Document - Page {i + 1}",
            fontsize=18,
            color=(0.1, 0.3, 0.7)
        )
        page.insert_text(
            pymupdf.Point(50, 110),
            "This is an authentic sample PDF generated for automated testing of Yashraj PDF Suite.",
            fontsize=11,
            color=(0.2, 0.2, 0.2)
        )
        page.draw_rect(pymupdf.Rect(50, 140, 545, 200), color=(0.8, 0.8, 0.8), fill=(0.95, 0.95, 0.98))
        page.insert_text(
            pymupdf.Point(60, 175),
            f"Sample Data Section for Page {i + 1}. Contains confidential test tokens: SECRET_KEY_9988",
            fontsize=10,
            color=(0.3, 0.3, 0.3)
        )
    data = doc.tobytes(deflate=True)
    doc.close()
    return data


@pytest.fixture
def second_sample_pdf_bytes() -> bytes:
    """Generate a second distinct authentic PDF for merging and comparison tests."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text(pymupdf.Point(50, 72), "Second Document - Cover", fontsize=18, color=(0.7, 0.2, 0.2))
    page.insert_text(pymupdf.Point(50, 110), "Second authentic test document for comparison & merging.", fontsize=11)
    data = doc.tobytes(deflate=True)
    doc.close()
    return data


@pytest.fixture
def sample_image_bytes() -> bytes:
    """Generate a sample JPEG image."""
    img = Image.new("RGB", (300, 300), color=(73, 109, 137))
    bio = io.BytesIO()
    img.save(bio, format="JPEG")
    return bio.getvalue()


@pytest.fixture
def sample_docx_bytes() -> bytes:
    """Generate a sample DOCX document."""
    doc = docx.Document()
    doc.add_heading("Automated Test Document", level=1)
    doc.add_paragraph("This is a genuine Word document paragraph for testing conversion.")
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()


@pytest.fixture
def sample_xlsx_bytes() -> bytes:
    """Generate a sample XLSX workbook."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(["ID", "Name", "Score"])
    ws.append([1, "Alpha", 95.5])
    ws.append([2, "Beta", 88.0])
    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


@pytest.fixture
def sample_pptx_bytes() -> bytes:
    """Generate a sample PPTX presentation."""
    prs = pptx.Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    tx_box = slide.shapes.add_textbox(pptx.util.Inches(1), pptx.util.Inches(1), pptx.util.Inches(5), pptx.util.Inches(2))
    tf = tx_box.text_frame
    tf.text = "Sample Presentation Slide 1"
    bio = io.BytesIO()
    prs.save(bio)
    return bio.getvalue()
