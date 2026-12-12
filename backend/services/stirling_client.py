import io
import time
import logging
import asyncio
import concurrent.futures
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple, Union
import httpx

from backend.config import STIRLING_URL, STIRLING_API_KEY, STIRLING_TIMEOUT_SECONDS
from backend.utils.exceptions import PDFProcessingError, PasswordRequiredError, ValidationError

logger = logging.getLogger("stirling_client")
logger.setLevel(logging.INFO)


def run_sync(coro):
    """Safely execute an async coroutine synchronously from any thread or event loop context."""
    try:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop and loop.is_running():
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, coro).result()
        else:
            return asyncio.run(coro)
    except Exception as e:
        raise e


def _get_mime_for_filename(filename: str) -> str:
    """Return appropriate MIME type based on file extension."""
    ext = Path(filename).suffix.lower()
    mimes = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".doc": "application/msword",
        ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".ppt": "application/vnd.ms-powerpoint",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".xls": "application/vnd.ms-excel",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".bmp": "image/bmp",
        ".tiff": "image/tiff",
        ".html": "text/html",
        ".htm": "text/html"
    }
    return mimes.get(ext, "application/octet-stream")


class StirlingClient:
    """
    Reusable, authentication-aware client for communicating with self-hosted Stirling-PDF service.
    Handles multipart streaming, authentication via X-API-KEY, error envelopes, and binary artifacts.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: Optional[int] = None
    ):
        self.base_url = (base_url or STIRLING_URL).rstrip("/")
        self.api_key = (api_key or STIRLING_API_KEY).strip()
        self.timeout = timeout or STIRLING_TIMEOUT_SECONDS
        self._cached_online = None
        self._last_health_check = 0.0
        self._cache_ttl = 15.0  # seconds cache to prevent repeated health checks

    def is_available(self, force_refresh: bool = False) -> bool:
        """
        Check whether Stirling-PDF service is online and accessible.
        Caches results for 15 seconds so synchronous execution never suffers connection latency.
        """
        now = time.time()
        if not force_refresh and self._cached_online is not None and (now - self._last_health_check < self._cache_ttl):
            return self._cached_online

        try:
            status = run_sync(self.check_health())
            self._cached_online = bool(status.get("online", False))
        except Exception:
            self._cached_online = False

        self._last_health_check = now
        return self._cached_online

    def _get_headers(self) -> Dict[str, str]:
        headers = {}
        if self.api_key:
            headers["X-API-KEY"] = self.api_key
        return headers

    async def check_health(self) -> Dict[str, Any]:
        """
        Check connectivity and health of the Stirling-PDF backend engine.
        Returns status dictionary: {"online": bool, "version": str, "url": str, "auth_enabled": bool}
        """
        headers = self._get_headers()
        url = f"{self.base_url}/api/v1/info/status"
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.get(url, headers=headers)
                if res.is_success:
                    return {
                        "online": True,
                        "url": self.base_url,
                        "status_code": res.status_code,
                        "auth_configured": bool(self.api_key)
                    }
                # Fallback probe to swagger-ui or root
                res2 = await client.get(f"{self.base_url}/swagger-ui/index.html")
                if res2.is_success or res2.status_code == 401:
                    return {
                        "online": True,
                        "url": self.base_url,
                        "status_code": res2.status_code,
                        "auth_configured": bool(self.api_key)
                    }
        except Exception as e:
            logger.debug(f"Stirling-PDF health check note: {str(e)}")

        return {
            "online": False,
            "url": self.base_url,
            "auth_configured": bool(self.api_key),
            "error": "Service unreachable"
        }

    async def _post_multipart(
        self,
        endpoint: str,
        files: List[Tuple[str, Tuple[str, bytes, str]]],
        data: Optional[Dict[str, Any]] = None
    ) -> bytes:
        """
        Execute an authenticated multipart/form-data POST request to Stirling-PDF.
        """
        url = f"{self.base_url}{endpoint}"
        headers = self._get_headers()
        payload = data or {}

        try:
            async with httpx.AsyncClient(timeout=float(self.timeout)) as client:
                response = await client.post(
                    url,
                    headers=headers,
                    files=files,
                    data=payload
                )

                if response.status_code == 401 or response.status_code == 403:
                    raise PDFProcessingError(
                        "Stirling-PDF authentication failure: invalid or missing X-API-KEY credential."
                    )
                elif response.status_code == 400:
                    err_msg = response.text[:200]
                    if "password" in err_msg.lower():
                        raise PasswordRequiredError("Document is password protected or password is invalid.")
                    raise ValidationError(f"Invalid parameters sent to Stirling engine: {err_msg}")
                elif response.status_code == 422:
                    raise ValidationError(f"Unprocessable entity: {response.text[:200]}")
                elif response.status_code == 429:
                    raise PDFProcessingError("Stirling engine rate limit or concurrency limit exceeded. Please retry.")
                elif not response.is_success:
                    raise PDFProcessingError(
                        f"Stirling-PDF error (HTTP {response.status_code}): {response.text[:200]}"
                    )

                return response.content

        except (PDFProcessingError, PasswordRequiredError, ValidationError):
            raise
        except httpx.ConnectError:
            raise PDFProcessingError(
                f"Cannot connect to Stirling-PDF service at {self.base_url}. Service may be offline."
            )
        except httpx.TimeoutException:
            raise PDFProcessingError(
                f"Stirling-PDF request timed out after {self.timeout}s."
            )
        except Exception as ex:
            raise PDFProcessingError(f"Stirling engine request failed: {str(ex)}")

    # -------------------------------------------------------------------------
    # Core PDF Operations (mapped to official v1 endpoints)
    # -------------------------------------------------------------------------

    async def merge_pdfs(self, pdf_bytes_list: List[bytes], filenames: Optional[List[str]] = None) -> bytes:
        """Endpoint: POST /api/v1/general/merge-pdfs"""
        files = []
        for i, b in enumerate(pdf_bytes_list):
            fname = filenames[i] if (filenames and i < len(filenames)) else f"doc_{i + 1}.pdf"
            files.append(("fileInput", (fname, b, "application/pdf")))
        data = {
            "sortType": "orderProvided",
            "removeCertSign": "true"
        }
        return await self._post_multipart("/api/v1/general/merge-pdfs", files=files, data=data)

    async def split_pdf(self, pdf_bytes: bytes, page_numbers: str = "all") -> bytes:
        """Endpoint: POST /api/v1/general/split-pages"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {"pageNumbers": page_numbers or "all"}
        return await self._post_multipart("/api/v1/general/split-pages", files=files, data=data)

    async def compress_pdf(self, pdf_bytes: bytes, optimize_level: int = 5, expected_output_size: Optional[str] = None) -> bytes:
        """Endpoint: POST /api/v1/misc/compress-pdf"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {
            "optimizeLevel": str(max(1, min(9, optimize_level))),
            "grayscale": "false",
            "linearize": "false",
            "normalize": "false"
        }
        if expected_output_size:
            data["expectedOutputSize"] = str(expected_output_size)
        return await self._post_multipart("/api/v1/misc/compress-pdf", files=files, data=data)

    async def rotate_pdf(self, pdf_bytes: bytes, angle: int = 90) -> bytes:
        """Endpoint: POST /api/v1/general/rotate-pdf"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {"angle": str(angle % 360)}
        return await self._post_multipart("/api/v1/general/rotate-pdf", files=files, data=data)

    async def protect_pdf(self, pdf_bytes: bytes, password: str, key_length: int = 256) -> bytes:
        """Endpoint: POST /api/v1/security/add-password"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {
            "password": password,
            "ownerPassword": password,
            "keyLength": str(key_length)
        }
        return await self._post_multipart("/api/v1/security/add-password", files=files, data=data)

    async def unlock_pdf(self, pdf_bytes: bytes, password: str = "") -> bytes:
        """Endpoint: POST /api/v1/security/remove-password"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {"password": password}
        return await self._post_multipart("/api/v1/security/remove-password", files=files, data=data)

    async def watermark_pdf(
        self,
        pdf_bytes: bytes,
        text: str = "CONFIDENTIAL",
        font_size: int = 30,
        rotation: int = 45,
        opacity: float = 0.3
    ) -> bytes:
        """Endpoint: POST /api/v1/security/add-watermark"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {
            "watermarkType": "text",
            "watermarkText": text or "CONFIDENTIAL",
            "alphabet": "roman",
            "customColor": "#d3d3d3",
            "convertPDFToImage": "false",
            "fontSize": str(font_size),
            "rotation": str(rotation),
            "opacity": str(opacity)
        }
        return await self._post_multipart("/api/v1/security/add-watermark", files=files, data=data)

    async def organize_pdf(self, pdf_bytes: bytes, page_numbers: str) -> bytes:
        """Endpoint: POST /api/v1/general/rearrange-pages"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {"pageNumbers": page_numbers}
        return await self._post_multipart("/api/v1/general/rearrange-pages", files=files, data=data)

    async def remove_pages(self, pdf_bytes: bytes, page_numbers: str) -> bytes:
        """Endpoint: POST /api/v1/general/remove-pages"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {"pageNumbers": page_numbers}
        return await self._post_multipart("/api/v1/general/remove-pages", files=files, data=data)

    async def crop_pdf(self, pdf_bytes: bytes, x: float, y: float, width: float, height: float) -> bytes:
        """Endpoint: POST /api/v1/general/crop"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {
            "pageNumbers": "all",
            "x": str(x),
            "y": str(y),
            "width": str(width),
            "height": str(height)
        }
        return await self._post_multipart("/api/v1/general/crop", files=files, data=data)

    async def add_page_numbers(
        self,
        pdf_bytes: bytes,
        position: str = "bottom-right",
        page_number_format: str = "{n}"
    ) -> bytes:
        """Endpoint: POST /api/v1/misc/add-page-numbers"""
        pos_map = {
            "top-left": 1, "top-center": 2, "top-right": 3,
            "middle-left": 4, "center": 5, "middle-right": 6,
            "bottom-left": 7, "bottom-center": 8, "bottom-right": 9
        }
        pos_int = pos_map.get(str(position).lower().strip(), 9)
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {
            "pageNumbers": "all",
            "position": str(pos_int),
            "startingNumber": "1",
            "fontSize": "12",
            "fontType": "helvetica"
        }
        return await self._post_multipart("/api/v1/misc/add-page-numbers", files=files, data=data)

    async def repair_pdf(self, pdf_bytes: bytes) -> bytes:
        """Endpoint: POST /api/v1/misc/repair"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        return await self._post_multipart("/api/v1/misc/repair", files=files)

    async def ocr_pdf(self, pdf_bytes: bytes, languages: str = "eng") -> bytes:
        """Endpoint: POST /api/v1/misc/ocr-pdf"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {
            "languages": languages or "eng",
            "ocrType": "ocr-my-pdf",
            "ocrRenderType": "hocr"
        }
        return await self._post_multipart("/api/v1/misc/ocr-pdf", files=files, data=data)

    async def scan_pdf(self, pdf_bytes: bytes, quality: str = "medium") -> bytes:
        """Endpoint: POST /api/v1/misc/scanner-effect"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {
            "quality": quality if quality in ("low", "medium", "high") else "medium",
            "rotation": "none",
            "colorspace": "grayscale"
        }
        return await self._post_multipart("/api/v1/misc/scanner-effect", files=files, data=data)

    async def auto_redact(self, pdf_bytes: bytes, target_text: str) -> bytes:
        """Endpoint: POST /api/v1/security/auto-redact"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {"listOfText": target_text}
        return await self._post_multipart("/api/v1/security/auto-redact", files=files, data=data)

    async def compare_pdf(self, pdf_bytes1: bytes, pdf_bytes2: bytes) -> bytes:
        """Stirling-PDF does not expose a native compare endpoint in v1; delegate to internal diff engine."""
        raise NotImplementedError("Compare operation handled by native document diff engine")

    # -------------------------------------------------------------------------
    # Conversions
    # -------------------------------------------------------------------------

    async def pdf_to_word(self, pdf_bytes: bytes) -> bytes:
        """Endpoint: POST /api/v1/convert/pdf/word"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {"outputFormat": "docx"}
        return await self._post_multipart("/api/v1/convert/pdf/word", files=files, data=data)

    async def pdf_to_presentation(self, pdf_bytes: bytes) -> bytes:
        """Endpoint: POST /api/v1/convert/pdf/presentation"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {"outputFormat": "pptx"}
        return await self._post_multipart("/api/v1/convert/pdf/presentation", files=files, data=data)

    async def pdf_to_images(
        self,
        pdf_bytes: bytes,
        image_format: str = "jpeg",
        dpi: int = 150
    ) -> bytes:
        """Endpoint: POST /api/v1/convert/pdf/img"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        fmt = "png" if image_format.lower() in ("png",) else "jpeg"
        data = {
            "imageFormat": fmt,
            "singleOrMultiple": "multiple",
            "colorType": "color",
            "dpi": str(dpi),
            "pageNumbers": "all"
        }
        return await self._post_multipart("/api/v1/convert/pdf/img", files=files, data=data)

    async def file_to_pdf(self, file_bytes: bytes, filename: str) -> bytes:
        """Endpoint: POST /api/v1/convert/file/pdf (Word, Excel, PPT to PDF via LibreOffice)"""
        mime = _get_mime_for_filename(filename)
        files = [("fileInput", (filename, file_bytes, mime))]
        return await self._post_multipart("/api/v1/convert/file/pdf", files=files)

    async def pdf_to_excel(self, pdf_bytes: bytes) -> bytes:
        """
        Extract tables from PDF via Stirling-PDF /api/v1/convert/pdf/csv (or /xlsx),
        converting the tabular output into an authentic Excel (.xlsx) workbook.
        """
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        try:
            # 1. Attempt direct /xlsx endpoint if supported
            res = await self._post_multipart("/api/v1/convert/pdf/xlsx", files=files, data={"pageNumbers": "all"})
            if res and len(res) > 200 and res[:4] == b"PK\x03\x04":
                return res
        except Exception:
            pass

        # 2. Use Stirling's native /api/v1/convert/pdf/csv endpoint
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        csv_bytes = await self._post_multipart("/api/v1/convert/pdf/csv", files=files, data={"pageNumbers": "all"})

        # 3. Parse CSV (single or ZIP of multiple CSVs) into an authentic Excel .xlsx workbook
        import csv
        import zipfile
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Border, Side

        wb = openpyxl.Workbook()
        wb.remove(wb.active)

        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
        thin_border = Border(
            left=Side(style="thin", color="D9D9D9"),
            right=Side(style="thin", color="D9D9D9"),
            top=Side(style="thin", color="D9D9D9"),
            bottom=Side(style="thin", color="D9D9D9")
        )

        csv_items = []
        if csv_bytes.startswith(b"PK\x03\x04"):
            with zipfile.ZipFile(io.BytesIO(csv_bytes), "r") as zf:
                for name in zf.namelist():
                    if name.lower().endswith(".csv"):
                        csv_items.append((name, zf.read(name).decode("utf-8", errors="replace")))
        else:
            csv_items.append(("Page_1", csv_bytes.decode("utf-8", errors="replace")))

        for sheet_idx, (name, content) in enumerate(csv_items, start=1):
            sheet_title = f"Sheet{sheet_idx}"
            ws = wb.create_sheet(title=sheet_title)
            reader = csv.reader(io.StringIO(content))
            for row_idx, row in enumerate(reader, start=1):
                for col_idx, val in enumerate(row, start=1):
                    clean_val = val.strip()
                    parsed = clean_val
                    if clean_val.replace(".", "", 1).replace("-", "", 1).isdigit():
                        try:
                            parsed = float(clean_val) if "." in clean_val else int(clean_val)
                        except Exception:
                            pass
                    cell = ws.cell(row=row_idx, column=col_idx, value=parsed)
                    cell.border = thin_border
                    if row_idx == 1:
                        cell.font = header_font
                        cell.fill = header_fill

            for col in ws.columns:
                max_len = max(len(str(c.value or "")) for c in col) if col else 0
                col_letter = col[0].column_letter
                ws.column_dimensions[col_letter].width = max(10, min(50, max_len + 3))

        if not wb.sheetnames:
            ws = wb.create_sheet(title="Sheet1")
            ws.cell(row=1, column=1, value="No tabular text identified.")

        out_io = io.BytesIO()
        wb.save(out_io)
        return out_io.getvalue()

    async def edit_pdf(self, pdf_bytes: bytes, annotations: Optional[Any] = None) -> bytes:
        """
        Execute PDF editing / annotation via Stirling-PDF API.
        Applies watermark text or repair structure.
        """
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        if annotations:
            text = str(annotations) if isinstance(annotations, str) else "Edited Document"
            data = {
                "watermarkType": "text",
                "watermarkText": text,
                "alphabet": "roman",
                "customColor": "#d3d3d3",
                "convertPDFToImage": "false",
                "fontSize": "16",
                "opacity": "0.9",
                "rotation": "0"
            }
            try:
                return await self._post_multipart("/api/v1/security/add-watermark", files=files, data=data)
            except Exception:
                pass
        return await self._post_multipart("/api/v1/misc/repair", files=files)

    async def images_to_pdf(self, images_bytes: List[bytes], filenames: Optional[List[str]] = None) -> bytes:
        """Endpoint: POST /api/v1/convert/img/pdf"""
        files = []
        for i, b in enumerate(images_bytes):
            original = filenames[i] if (filenames and i < len(filenames)) else f"img_{i+1}.jpg"
            ext = Path(original).suffix.lower()
            if ext not in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tiff"):
                fname = f"{i:04d}_image_{i+1}.jpg"
                mime = "image/jpeg"
            else:
                fname = f"{i:04d}_{original}"
                mime = _get_mime_for_filename(original)
            files.append(("fileInput", (fname, b, mime)))
        data = {
            "fitOption": "fillPage",
            "colorType": "color",
            "autoRotate": "false"
        }
        return await self._post_multipart("/api/v1/convert/img/pdf", files=files, data=data)

    async def html_to_pdf(self, html_bytes: Optional[bytes] = None, url: Optional[str] = None) -> bytes:
        """Endpoint: POST /api/v1/convert/html/pdf or url/pdf"""
        if url:
            files = [("fileInput", ("empty.html", b"<html></html>", "text/html"))]
            data = {"urlInput": url}
            return await self._post_multipart("/api/v1/convert/url/pdf", files=files, data=data)
        else:
            files = [("fileInput", ("document.html", html_bytes or b"", "text/html"))]
            data = {"zoom": "1"}
            return await self._post_multipart("/api/v1/convert/html/pdf", files=files, data=data)

    async def pdf_to_pdfa(self, pdf_bytes: bytes, conformance: str = "pdfa-2b") -> bytes:
        """Endpoint: POST /api/v1/convert/pdf/pdfa"""
        files = [("fileInput", ("document.pdf", pdf_bytes, "application/pdf"))]
        data = {"outputFormat": conformance}
        return await self._post_multipart("/api/v1/convert/pdf/pdfa", files=files, data=data)


# Global singleton instance
stirling_client = StirlingClient()
