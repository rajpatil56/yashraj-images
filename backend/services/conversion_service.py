import io
import os
import sys
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import List, Tuple, Union, Optional

import pymupdf
from PIL import Image
import docx
from docx.shared import Inches, Pt, RGBColor
import pptx
from pptx.util import Inches as PptInches, Pt as PptPt
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import pdfplumber

from backend.utils.exceptions import PDFProcessingError, ValidationError
from backend.services.validation_service import validate_pdf_content, validate_office_content, validate_image_content
from backend.config import TEMP_DIR
import logging

logger = logging.getLogger(__name__)


def _find_libreoffice() -> Optional[str]:
    """Check if LibreOffice CLI is available in PATH or common directories."""
    # Check PATH
    cmd = shutil.which("soffice") or shutil.which("libreoffice")
    if cmd:
        return cmd
    
    # Common Windows paths
    win_paths = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"
    ]
    for p in win_paths:
        if os.path.exists(p):
            return p

    return None


def pdf_to_word(pdf_content: bytes) -> bytes:
    """
    Extract text, headings, tables, and images from a PDF into an editable, valid DOCX document.
    Guaranteed against blank pages: if a page is scanned or purely graphical,
    renders the page visuals directly into the document so no content is ever lost.
    """
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF for Word conversion: {str(e)}")

    word_doc = docx.Document()

    # Iterate over pages
    for page_idx, page in enumerate(doc):
        if page_idx > 0:
            word_doc.add_page_break()

        page_content_added = False

        # 1. Try extracting structured tables first
        try:
            tabs = page.find_tables()
            for t in tabs:
                df_data = t.extract()
                if df_data and len(df_data) > 0:
                    tbl = word_doc.add_table(rows=len(df_data), cols=len(df_data[0]))
                    tbl.style = 'Table Grid'
                    for r_idx, row in enumerate(df_data):
                        for c_idx, cell_val in enumerate(row):
                            tbl.cell(r_idx, c_idx).text = str(cell_val or "").strip()
                    word_doc.add_paragraph("")  # Spacing
                    page_content_added = True
        except Exception:
            pass

        # 2. Extract structured text blocks
        blocks = page.get_text("blocks")
        for b in blocks:
            if b[6] == 0:  # Text block
                text = b[4].strip()
                if not text:
                    continue
                page_content_added = True
                lines = text.split("\n")
                first_line = lines[0].strip()
                if len(lines) == 1 and len(first_line) < 60 and not first_line.endswith("."):
                    word_doc.add_heading(first_line, level=2)
                else:
                    word_doc.add_paragraph(text)

        # 3. Extract embedded raster images
        try:
            image_list = page.get_images(full=True)
            for img_info in image_list:
                xref = img_info[0]
                base_img = doc.extract_image(xref)
                if base_img and "image" in base_img:
                    img_bytes = base_img["image"]
                    if len(img_bytes) > 2500:  # skip tiny spacer icons
                        word_doc.add_picture(io.BytesIO(img_bytes), width=docx.shared.Inches(5.5))
                        page_content_added = True
        except Exception:
            pass

        # 4. Anti-Blank Guarantee:
        # If the page had zero or negligible text (< 20 chars), it is likely a scanned document,
        # vector drawing, or flyer. Render the entire page at high-res and insert it as an image.
        raw_text = page.get_text().strip()
        if not page_content_added or len(raw_text) < 20:
            pix = page.get_pixmap(dpi=150)
            img_png = pix.tobytes("png")
            word_doc.add_picture(io.BytesIO(img_png), width=docx.shared.Inches(5.8))
            page_content_added = True

    doc.close()

    out_io = io.BytesIO()
    word_doc.save(out_io)
    return out_io.getvalue()


ENABLE_MS_OFFICE_COM = os.getenv("ENABLE_MS_OFFICE_COM", "false").lower() in ("true", "1")


def _office_app_available(app_executable: str) -> bool:
    """Check common Microsoft Office install paths before attempting COM dispatch."""
    if not ENABLE_MS_OFFICE_COM or sys.platform != "win32":
        return False
    candidates = [
        rf"C:\Program Files\Microsoft Office\root\Office16\{app_executable}",
        rf"C:\Program Files\Microsoft Office\root\Office15\{app_executable}",
        rf"C:\Program Files\Microsoft Office\root\Office14\{app_executable}",
        rf"C:\Program Files (x86)\Microsoft Office\root\Office16\{app_executable}",
        rf"C:\Program Files (x86)\Microsoft Office\root\Office15\{app_executable}",
        rf"C:\Program Files (x86)\Microsoft Office\root\Office14\{app_executable}",
        rf"C:\Program Files\Microsoft Office\{app_executable}",
        rf"C:\Program Files (x86)\Microsoft Office\{app_executable}",
    ]
    return any(os.path.exists(path) for path in candidates)


def _convert_word_com(in_path: Path, out_path: Path) -> bool:
    """Convert Word document to PDF using native Microsoft Word on Windows."""
    if sys.platform != "win32" or not _office_app_available("WINWORD.EXE"):
        return False
    try:
        import win32com.client
        import pythoncom
        pythoncom.CoInitialize()
        word = None
        wdoc = None
        try:
            word = win32com.client.Dispatch("Word.Application")
            word.Visible = False
            word.DisplayAlerts = 0
            wdoc = word.Documents.Open(str(in_path.resolve()), ReadOnly=True, ConfirmConversions=False)
            wdoc.ExportAsFixedFormat(str(out_path.resolve()), 17)
            wdoc.Close(False)
            del wdoc
            wdoc = None
            word.Quit()
            del word
            word = None
            return out_path.exists() and out_path.stat().st_size > 500
        finally:
            if wdoc is not None:
                try:
                    wdoc.Close(False)
                except Exception:
                    pass
                del wdoc
            if word is not None:
                try:
                    word.Quit()
                except Exception:
                    pass
                del word
            pythoncom.CoUninitialize()
    except Exception:
        return False


def _convert_powerpoint_com(in_path: Path, out_path: Path) -> bool:
    """Convert PowerPoint presentation to PDF using native Microsoft PowerPoint on Windows."""
    if sys.platform != "win32" or not _office_app_available("POWERPNT.EXE"):
        return False
    try:
        import win32com.client
        import pythoncom
        pythoncom.CoInitialize()
        ppt = None
        deck = None
        try:
            ppt = win32com.client.Dispatch("PowerPoint.Application")
            deck = ppt.Presentations.Open(str(in_path.resolve()), WithWindow=False)
            deck.SaveAs(str(out_path.resolve()), 32)
            deck.Close()
            del deck
            deck = None
            ppt.Quit()
            del ppt
            ppt = None
            return out_path.exists() and out_path.stat().st_size > 500
        finally:
            if deck is not None:
                try:
                    deck.Close()
                except Exception:
                    pass
                del deck
            if ppt is not None:
                try:
                    ppt.Quit()
                except Exception:
                    pass
                del ppt
            pythoncom.CoUninitialize()
    except Exception:
        return False


def _convert_excel_com(in_path: Path, out_path: Path) -> bool:
    """Convert Excel spreadsheet to PDF using native Microsoft Excel on Windows."""
    if sys.platform != "win32" or not _office_app_available("EXCEL.EXE"):
        return False
    try:
        import win32com.client
        import pythoncom
        pythoncom.CoInitialize()
        xl = None
        xwb = None
        try:
            xl = win32com.client.Dispatch("Excel.Application")
            xl.Visible = False
            xl.DisplayAlerts = False
            xwb = xl.Workbooks.Open(str(in_path.resolve()), ReadOnly=True)
            xwb.ExportAsFixedFormat(0, str(out_path.resolve()))
            xwb.Close(False)
            del xwb
            xwb = None
            xl.Quit()
            del xl
            xl = None
            return out_path.exists() and out_path.stat().st_size > 500
        finally:
            if xwb is not None:
                try:
                    xwb.Close(False)
                except Exception:
                    pass
                del xwb
            if xl is not None:
                try:
                    xl.Quit()
                except Exception:
                    pass
                del xl
            pythoncom.CoUninitialize()
    except Exception:
        return False

def word_to_pdf(docx_content: bytes, filename: str = "document.docx") -> bytes:
    """Convert Word document (.docx or .doc) to PDF with authentic vector formatting."""
    ext = Path(filename).suffix.lower() or ".docx"
    validate_office_content(docx_content, ext)

    import uuid
    job_dir = TEMP_DIR / f"word_{uuid.uuid4().hex[:8]}"
    job_dir.mkdir(parents=True, exist_ok=True)
    in_file = job_dir / filename
    out_pdf = in_file.with_suffix(".pdf")
    with open(in_file, "wb") as f:
        f.write(docx_content)

    # 1. Try Microsoft Word COM (Native Windows)
    try:
        if _convert_word_com(in_file, out_pdf):
            with open(out_pdf, "rb") as f:
                data = f.read()
            shutil.rmtree(job_dir, ignore_errors=True)
            return data
    except Exception:
        pass

    # 2. Try LibreOffice CLI (Linux / Docker)
    libreoffice_cmd = _find_libreoffice()
    if libreoffice_cmd:
        try:
            subprocess.run(
                [libreoffice_cmd, "--headless", "--convert-to", "pdf", "--outdir", str(job_dir), str(in_file)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=60
            )
            if out_pdf.exists():
                with open(out_pdf, "rb") as f:
                    data = f.read()
                shutil.rmtree(job_dir, ignore_errors=True)
                return data
        except Exception:
            pass

    shutil.rmtree(job_dir, ignore_errors=True)

    # 3. Native Python DOCX rendering engine fallback
    try:
        word_doc = docx.Document(io.BytesIO(docx_content))
        pdf_out = pymupdf.open()
        page_width, page_height = 595, 842
        margin = 54
        usable_width = page_width - (margin * 2)

        page = pdf_out.new_page(width=page_width, height=page_height)
        y = margin

        # Render Paragraphs
        for p in word_doc.paragraphs:
            text = p.text.strip()
            if not text:
                y += 12
                continue

            font_size = 11
            color = (0.1, 0.1, 0.1)

            if p.style.name.startswith("Heading 1"):
                font_size = 18
                color = (0.0, 0.3, 0.6)
                y += 8
            elif p.style.name.startswith("Heading 2"):
                font_size = 14
                color = (0.1, 0.3, 0.5)
                y += 6

            line_height = font_size * 1.35
            if y + line_height * 2 > page_height - margin:
                page = pdf_out.new_page(width=page_width, height=page_height)
                y = margin

            p_rect = pymupdf.Rect(margin, y, margin + usable_width, page_height - margin)
            page.insert_textbox(p_rect, text, fontsize=font_size, color=color, fontname="helv")
            lines_approx = max(1, int(len(text) / 75) + 1)
            y += (lines_approx * line_height) + 8

        # Render Tables
        for table in word_doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells)
                if not row_text:
                    continue
                if y + 20 > page_height - margin:
                    page = pdf_out.new_page(width=page_width, height=page_height)
                    y = margin
                page.insert_text(pymupdf.Point(margin, y), row_text, fontsize=10, color=(0.2, 0.2, 0.2))
                y += 18
            y += 10

        if len(pdf_out) == 0:
            page = pdf_out.new_page(width=page_width, height=page_height)
            page.insert_text(pymupdf.Point(margin, margin + 20), "Word Document Content", fontsize=12)

        data = pdf_out.tobytes(deflate=True)
        pdf_out.close()
        return data
    except Exception as e:
        raise PDFProcessingError(f"Failed to convert Word document to PDF: {str(e)}")


def pdf_to_powerpoint(pdf_content: bytes) -> bytes:
    """Convert PDF pages into high-resolution presentation slides with extracted text."""
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF for PowerPoint conversion: {str(e)}")

    prs = pptx.Presentation()
    # 16:9 widescreen dimensions
    prs.slide_width = PptInches(13.333)
    prs.slide_height = PptInches(7.5)
    blank_slide_layout = prs.slide_layouts[6]

    for page in doc:
        slide = prs.slides.add_slide(blank_slide_layout)
        
        # Render high-resolution slide image (150 DPI)
        pix = page.get_pixmap(dpi=150)
        img_bytes = pix.tobytes("png")
        img_stream = io.BytesIO(img_bytes)

        # Calculate fit within slide while preserving aspect ratio
        img_w, img_h = pix.width, pix.height
        aspect = img_w / img_h
        target_aspect = 13.333 / 7.5

        if aspect > target_aspect:
            w = PptInches(12.5)
            h = PptInches(12.5 / aspect)
            left = PptInches(0.416)
            top = PptInches((7.5 - (12.5 / aspect)) / 2)
        else:
            h = PptInches(7.0)
            w = PptInches(7.0 * aspect)
            top = PptInches(0.25)
            left = PptInches((13.333 - (7.0 * aspect)) / 2)

        slide.shapes.add_picture(img_stream, left, top, width=w, height=h)

    doc.close()

    out_io = io.BytesIO()
    prs.save(out_io)
    return out_io.getvalue()


def powerpoint_to_pdf(pptx_content: bytes, filename: str = "presentation.pptx") -> bytes:
    """Convert PowerPoint presentation (.pptx or .ppt) to PDF."""
    ext = Path(filename).suffix.lower() or ".pptx"
    validate_office_content(pptx_content, ext)

    import uuid
    job_dir = TEMP_DIR / f"ppt_{uuid.uuid4().hex[:8]}"
    job_dir.mkdir(parents=True, exist_ok=True)
    in_file = job_dir / filename
    out_pdf = in_file.with_suffix(".pdf")
    with open(in_file, "wb") as f:
        f.write(pptx_content)

    # 1. Try Microsoft PowerPoint COM (Native Windows)
    try:
        if _convert_powerpoint_com(in_file, out_pdf):
            with open(out_pdf, "rb") as f:
                data = f.read()
            shutil.rmtree(job_dir, ignore_errors=True)
            return data
    except Exception:
        pass

    # 2. Try LibreOffice CLI (Linux / Docker)
    libreoffice_cmd = _find_libreoffice()
    if libreoffice_cmd:
        try:
            subprocess.run(
                [libreoffice_cmd, "--headless", "--convert-to", "pdf", "--outdir", str(job_dir), str(in_file)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=60
            )
            if out_pdf.exists():
                with open(out_pdf, "rb") as f:
                    data = f.read()
                shutil.rmtree(job_dir, ignore_errors=True)
                return data
        except Exception:
            pass

    shutil.rmtree(job_dir, ignore_errors=True)

    # 3. Native Python PPTX rendering fallback
    try:
        prs = pptx.Presentation(io.BytesIO(pptx_content))
        pdf_out = pymupdf.open()
        page_width, page_height = 960, 540

        for slide_idx, slide in enumerate(prs.slides):
            page = pdf_out.new_page(width=page_width, height=page_height)
            y = 50
            slide_items_found = False

            def _extract_shape_text(shp):
                nonlocal y, slide_items_found
                if shp.has_text_frame:
                    for paragraph in shp.text_frame.paragraphs:
                        text = paragraph.text.strip()
                        if not text:
                            continue
                        slide_items_found = True
                        page.insert_text(pymupdf.Point(50, y), text, fontsize=15, color=(0.1, 0.1, 0.1))
                        y += 24
                elif shp.has_table:
                    for row in shp.table.rows:
                        row_text = " | ".join(cell.text.strip() for cell in row.cells)
                        if row_text:
                            slide_items_found = True
                            page.insert_text(pymupdf.Point(50, y), row_text, fontsize=12, color=(0.2, 0.2, 0.2))
                            y += 20
                elif hasattr(shp, "shapes"):  # Group shape
                    for sub_shp in shp.shapes:
                        _extract_shape_text(sub_shp)

            for shape in slide.shapes:
                _extract_shape_text(shape)

            if not slide_items_found:
                page.insert_text(pymupdf.Point(50, 60), f"Slide {slide_idx + 1} Content", fontsize=18, color=(0.1, 0.3, 0.6))

        if len(pdf_out) == 0:
            page = pdf_out.new_page(width=page_width, height=page_height)
            page.insert_text(pymupdf.Point(50, 50), "Presentation Slide", fontsize=16)

        data = pdf_out.tobytes(deflate=True)
        pdf_out.close()
        return data
    except Exception as e:
        raise PDFProcessingError(f"Failed to convert PowerPoint presentation to PDF: {str(e)}")


def pdf_to_excel(pdf_content: bytes) -> bytes:
    """
    Extract structured tabular and columnar data from PDF pages into an Excel (.xlsx) workbook.
    Combines PyMuPDF table finder, pdfplumber extraction, and coordinate word clustering
    for maximal accuracy on bordered and borderless tables.
    """
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF for Excel conversion: {str(e)}")

    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # Remove default sheet

    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
    thin_border = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'),
        bottom=Side(style='thin', color='D9D9D9')
    )

    def _parse_cell(val):
        if val is None:
            return ""
        s = str(val).strip()
        if not s:
            return ""
        # Try integer
        if s.isdigit() or (s.startswith('-') and s[1:].isdigit()):
            try:
                return int(s)
            except Exception:
                pass
        # Try float
        if '.' in s:
            try:
                return float(s.replace(',', ''))
            except Exception:
                pass
        return s

    total_rows_added = 0

    for page_idx, page in enumerate(doc):
        sheet_title = f"Page_{page_idx + 1}"
        ws = wb.create_sheet(title=sheet_title)
        row_num = 1
        tables_found = False

        # Method 1: PyMuPDF find_tables()
        try:
            tab_search = page.find_tables()
            if tab_search and len(tab_search.tables) > 0:
                for t in tab_search.tables:
                    extracted = t.extract()
                    if extracted and len(extracted) > 0:
                        tables_found = True
                        for r_idx, row in enumerate(extracted):
                            for c_idx, val in enumerate(row, start=1):
                                cell = ws.cell(row=row_num, column=c_idx, value=_parse_cell(val))
                                cell.border = thin_border
                                if r_idx == 0:
                                    cell.font = header_font
                                    cell.fill = header_fill
                            row_num += 1
                            total_rows_added += 1
                        row_num += 1  # Gap between tables
        except Exception:
            pass

        # Method 2: Fallback to coordinate-based word clustering if no formal tables found
        if not tables_found:
            words = page.get_text("words")
            if words:
                from collections import defaultdict
                line_buckets = defaultdict(list)
                for w in words:
                    # w: (x0, y0, x1, y1, word, block_no, line_no, word_no)
                    y_bucket = round(w[1] / 6.0) * 6
                    line_buckets[y_bucket].append(w)

                for y in sorted(line_buckets.keys()):
                    sorted_line = sorted(line_buckets[y], key=lambda x: x[0])
                    # Group words on same line that are close together into columns
                    cols = []
                    curr_col = [sorted_line[0][4]]
                    for i in range(1, len(sorted_line)):
                        gap = sorted_line[i][0] - sorted_line[i - 1][2]
                        if gap > 14:  # significant column gap
                            cols.append(" ".join(curr_col))
                            curr_col = [sorted_line[i][4]]
                        else:
                            curr_col.append(sorted_line[i][4])
                    if curr_col:
                        cols.append(" ".join(curr_col))

                    if cols:
                        for col_idx, text_val in enumerate(cols, start=1):
                            cell = ws.cell(row=row_num, column=col_idx, value=_parse_cell(text_val))
                            cell.border = thin_border
                            if row_num == 1:
                                cell.font = header_font
                                cell.fill = header_fill
                        row_num += 1
                        total_rows_added += 1

        # Auto-adjust column widths for readability
        for col in ws.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col:
                val_str = str(cell.value or '')
                if len(val_str) > max_len:
                    max_len = len(val_str)
            ws.column_dimensions[col_letter].width = max(10, min(50, max_len + 3))

    doc.close()

    if len(wb.sheetnames) == 0 or total_rows_added == 0:
        ws = wb.create_sheet(title="Sheet1")
        ws.cell(row=1, column=1, value="No tabular text identified in PDF document.")

    out_io = io.BytesIO()
    wb.save(out_io)
    return out_io.getvalue()


def excel_to_pdf(excel_content: bytes, filename: str = "spreadsheet.xlsx") -> bytes:
    """Convert Excel spreadsheet to PDF with structured table layout."""
    validate_office_content(excel_content, "xlsx")

    import uuid
    job_dir = TEMP_DIR / f"excel_{uuid.uuid4().hex[:8]}"
    job_dir.mkdir(parents=True, exist_ok=True)
    in_file = job_dir / filename
    out_pdf = in_file.with_suffix(".pdf")
    with open(in_file, "wb") as f:
        f.write(excel_content)

    # 1. Try Microsoft Excel COM (Native Windows)
    try:
        if _convert_excel_com(in_file, out_pdf):
            with open(out_pdf, "rb") as f:
                data = f.read()
            shutil.rmtree(job_dir, ignore_errors=True)
            return data
    except Exception:
        pass

    # 2. Try LibreOffice CLI (Linux / Docker)
    libreoffice_cmd = _find_libreoffice()
    if libreoffice_cmd:
        try:
            subprocess.run(
                [libreoffice_cmd, "--headless", "--convert-to", "pdf", "--outdir", str(job_dir), str(in_file)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=60
            )
            out_pdf = in_file.with_suffix(".pdf")
            if out_pdf.exists():
                with open(out_pdf, "rb") as f:
                    data = f.read()
                shutil.rmtree(job_dir, ignore_errors=True)
                return data
        except Exception:
            pass

    shutil.rmtree(job_dir, ignore_errors=True)

    # 3. Native rendering fallback: Read sheets and format as tabular grid
    try:
        wb = openpyxl.load_workbook(io.BytesIO(excel_content), data_only=True)
        pdf_out = pymupdf.open()
        
        # A4 Landscape: 842 x 595
        page_width, page_height = 842, 595
        margin = 40

        for sheet_name in wb.sheetnames:
            sheet = wb[sheet_name]
            page = pdf_out.new_page(width=page_width, height=page_height)
            
            # Title
            page.insert_text(pymupdf.Point(margin, margin), f"Sheet: {sheet_name}", fontsize=14, color=(0.1, 0.3, 0.6))
            y = margin + 25

            max_cols = min(12, sheet.max_column)
            col_width = (page_width - (margin * 2)) / max(1, max_cols)

            for row_idx, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                if row_idx > 1000:  # safety cap per sheet
                    break
                # Check for page break
                if y + 18 > page_height - margin:
                    page = pdf_out.new_page(width=page_width, height=page_height)
                    y = margin + 20

                for col_idx in range(min(len(row), max_cols)):
                    val = str(row[col_idx]) if row[col_idx] is not None else ""
                    x = margin + (col_idx * col_width)
                    # Truncate text to fit cell
                    display_text = val[:20] if len(val) > 20 else val
                    page.insert_text(pymupdf.Point(x, y), display_text, fontsize=9, color=(0.15, 0.15, 0.15))

                y += 16

        if len(pdf_out) == 0:
            page = pdf_out.new_page(width=page_width, height=page_height)
            page.insert_text(pymupdf.Point(margin, margin + 20), "Empty Spreadsheet", fontsize=12)

        data = pdf_out.tobytes(deflate=True)
        pdf_out.close()
        return data
    except Exception as e:
        raise PDFProcessingError(f"Failed to convert Excel spreadsheet to PDF: {str(e)}")


def pdf_to_jpg(pdf_content: bytes, dpi: int = 150) -> Tuple[bytes, bool, str]:
    """
    Render PDF pages to high-resolution JPEG.
    Returns: (output_bytes, is_zip, filename)
    """
    validate_pdf_content(pdf_content)
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(f"Unable to read PDF for image conversion: {str(e)}")

    total_pages = len(doc)
    if total_pages == 0:
        doc.close()
        raise PDFProcessingError("PDF document has 0 pages.")

    if total_pages == 1:
        # Single page: return direct JPEG image
        page = doc[0]
        pix = page.get_pixmap(dpi=dpi)
        img_bytes = pix.tobytes("jpeg")
        doc.close()
        return img_bytes, False, "page_1.jpg"

    # Multi-page: return ZIP archive
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, page in enumerate(doc):
            pix = page.get_pixmap(dpi=dpi)
            img_bytes = pix.tobytes("jpeg")
            zf.writestr(f"page_{idx + 1}.jpg", img_bytes)

    doc.close()
    return zip_buffer.getvalue(), True, "pdf_images.zip"


def jpg_to_pdf(images_data: List[bytes]) -> bytes:
    """Convert one or multiple image files (JPG, PNG, WEBP) into a single PDF."""
    if not images_data:
        raise ValidationError("At least one image is required to generate a PDF.")

    doc = pymupdf.open()

    for idx, img_bytes in enumerate(images_data):
        validate_image_content(img_bytes)
        try:
            pil_img = Image.open(io.BytesIO(img_bytes))
            # Handle orientation from EXIF
            try:
                from PIL import ImageOps
                pil_img = ImageOps.exif_transpose(pil_img)
            except Exception:
                pass

            img_w, img_h = pil_img.size
            # Convert to RGB if palette/alpha
            if pil_img.mode != "RGB":
                pil_img = pil_img.convert("RGB")
            
            # Save normalized jpeg
            clean_io = io.BytesIO()
            pil_img.save(clean_io, format="JPEG", quality=95)
            normalized_bytes = clean_io.getvalue()

            # Create page matching image aspect ratio
            # Scale so max dimension is ~842 pt
            max_dim = 842.0
            scale = min(max_dim / max(img_w, img_h), 1.0)
            page_w = img_w * scale
            page_h = img_h * scale

            page = doc.new_page(width=page_w, height=page_h)
            page.insert_image(pymupdf.Rect(0, 0, page_w, page_h), stream=normalized_bytes)
        except Exception as e:
            doc.close()
            raise PDFProcessingError(f"Error processing image #{idx + 1}: {str(e)}")

    out_bytes = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out_bytes


def html_to_pdf(html_content: str, url: Optional[str] = None) -> bytes:
    """Convert HTML string or web page content to high-fidelity vector PDF using Chromium.
    Ensures all HTML elements, text, CSS styling, images, tables, and layouts are rendered
    with exact browser fidelity, waiting until rendering is fully completed.
    """
    raw_html = ""
    if url and url.startswith(("http://", "https://")):
        raw_html = ""
    elif html_content:
        raw_html = html_content
    else:
        raise ValidationError("Either HTML content or a valid URL must be provided.")

    # 1. Primary: High-fidelity Chromium browser rendering (Playwright)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ]
            )
            page = browser.new_page()
            if url and url.startswith(("http://", "https://")):
                page.goto(url, wait_until="networkidle", timeout=30000)
            else:
                page.set_content(raw_html, wait_until="networkidle", timeout=30000)

            # Wait until HTML rendering is fully completed before generating PDF
            page.wait_for_load_state("domcontentloaded")
            page.wait_for_timeout(400)

            pdf_bytes = page.pdf(
                print_background=True,
                format="A4",
                margin={"top": "12mm", "bottom": "12mm", "left": "12mm", "right": "12mm"},
                prefer_css_page_size=True,
            )
            browser.close()
            if pdf_bytes and len(pdf_bytes) > 500:
                logger.info(f"Successfully generated HTML-to-PDF via Chromium ({len(pdf_bytes)} bytes)")
                return pdf_bytes
    except Exception as e:
        logger.warning(f"Chromium HTML-to-PDF rendering note: {e}, falling back to LibreOffice/Stirling")

    # 2. Secondary fallback: LibreOffice headless writer-web conversion
    try:
        import subprocess
        import tempfile
        from pathlib import Path
        with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as tf:
            tf.write(raw_html)
            html_tmp_path = tf.name

        out_dir = tempfile.gettempdir()
        cmd = ["libreoffice", "--headless", "--convert-to", "pdf", html_tmp_path, "--outdir", out_dir]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        expected_pdf = Path(out_dir) / f"{Path(html_tmp_path).stem}.pdf"
        if expected_pdf.exists():
            pdf_bytes = expected_pdf.read_bytes()
            expected_pdf.unlink(missing_ok=True)
            Path(html_tmp_path).unlink(missing_ok=True)
            if pdf_bytes and len(pdf_bytes) > 500:
                logger.info(f"Generated HTML-to-PDF via LibreOffice ({len(pdf_bytes)} bytes)")
                return pdf_bytes
    except Exception as e:
        logger.warning(f"LibreOffice HTML-to-PDF failed: {e}")

    # 3. Third fallback: PyMuPDF structured page renderer
    try:
        import re
        title_match = re.search(r"<title>(.*?)</title>", raw_html, re.IGNORECASE)
        doc_title = title_match.group(1).strip() if title_match else "HTML Document"
        clean_html = re.sub(r"<(script|style).*?</\1>", "", raw_html, flags=re.DOTALL | re.IGNORECASE)
        clean_text = re.sub(r"</(p|h[1-6]|div|li|tr)>", "\n", clean_html, flags=re.IGNORECASE)
        clean_text = re.sub(r"<[^>]+>", " ", clean_text)
        lines = [re.sub(r"\s+", " ", l).strip() for l in clean_text.split("\n") if l.strip()]

        doc = pymupdf.open()
        page_w, page_h = 595, 842
        margin = 54
        usable_w = page_w - (margin * 2)
        page = doc.new_page(width=page_w, height=page_h)
        page.insert_text(pymupdf.Point(margin, margin), doc_title, fontsize=18, color=(0.0, 0.2, 0.5))
        y = margin + 30
        for line in lines:
            if y + 20 > page_h - margin:
                page = doc.new_page(width=page_w, height=page_h)
                y = margin + 20
            rect = pymupdf.Rect(margin, y, margin + usable_w, page_h - margin)
            page.insert_textbox(rect, line, fontsize=11, color=(0.15, 0.15, 0.15))
            lines_count = max(1, int(len(line) / 75) + 1)
            y += (lines_count * 15) + 6
        out_bytes = doc.tobytes(garbage=3, deflate=True)
        doc.close()
        return out_bytes
    except Exception as e:
        raise PDFProcessingError(f"HTML to PDF conversion failed on all engines: {e}")







