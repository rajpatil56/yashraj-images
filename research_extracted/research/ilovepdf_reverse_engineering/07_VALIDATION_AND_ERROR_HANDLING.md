# 07 — Validation Rules, Security Sandboxing & Error Handling Matrix

This document provides the exhaustive specification for input file validation, binary sanitization, security controls, structured error codes, and HTTP responses across all PDF tools.

---

## 1. Multi-Layer Input Validation Architecture

To defend against malicious payloads, zip bombs, denial-of-service, and corrupted files, validation occurs across three distinct pipeline stages:

```
[ Incoming Request ]
        |
        v
[ Stage 1: Transport & Network Validation ]
  - HTTP Content-Length header check
  - Number of uploaded files vs tool limit
  - Extension check (case-insensitive whitelist)
        |
        v
[ Stage 2: Deep Binary Inspection ]
  - Magic byte signature verification (reading first 1024 bytes)
  - Zip bomb / compression ratio check (for DOCX/XLSX/PPTX)
  - Encryption detection & password requirement check
        |
        v
[ Stage 3: Domain & Parameter Validation ]
  - Page range syntax parser (1 <= page <= total_pages)
  - Coordinate space boundary check (within MediaBox)
  - Hex color & typography verification
        |
        v
[ Hand off to Processing Worker ]
```

---

## 2. Magic Byte Signature Matrix

Filename extensions are trivial to spoof. The server must read the initial 4 to 1024 bytes of every uploaded file stream and verify against authoritative magic signatures before invoking processing libraries:

| Target Format | Expected Extension | Magic Byte Signature (Hex / ASCII) | Offset | Python Detection Logic |
| :--- | :--- | :--- | :--- | :--- |
| **PDF** | `.pdf` | `%PDF-` (`25 50 44 46 2D`) | 0–1024 bytes | `stream[:1024].find(b"%PDF-") != -1` |
| **Office OpenXML (DOCX, PPTX, XLSX)** | `.docx`, `.pptx`, `.xlsx` | `PK\x03\x04` (`50 4B 03 04`) | 0 bytes | `stream.startswith(b"PK\x03\x04")` and contains `[Content_Types].xml` |
| **Legacy Office (DOC, PPT, XLS)** | `.doc`, `.ppt`, `.xls` | `\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1` | 0 bytes | `stream.startswith(b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1")` |
| **JPEG** | `.jpg`, `.jpeg` | `\xFF\xD8\xFF` (`FF D8 FF`) | 0 bytes | `stream.startswith(b"\xFF\xD8\xFF")` |
| **PNG** | `.png` | `\x89PNG\r\n\x1a\n` (`89 50 4E 47 0D 0A 1A 0A`) | 0 bytes | `stream.startswith(b"\x89PNG\r\n\x1a\n")` |
| **TIFF** | `.tiff`, `.tif` | `II*\x00` (Little Endian) or `MM\x00*` (Big Endian) | 0 bytes | `stream.startswith((b"II*\x00", b"MM\x00*"))` |
| **BMP** | `.bmp` | `BM` (`42 4D`) | 0 bytes | `stream.startswith(b"BM")` |

---

## 3. Strict Limits per Tool (Yashraj Images Implementation)

| Tool Name | Max Upload Size (Free) | Max File Count | Max Pages (if applicable) | Permitted File Types |
| :--- | :--- | :--- | :--- | :--- |
| **Merge PDF** | 100 MB | 25 | 1,000 pages total | `.pdf` |
| **Split PDF** | 100 MB | 1 | 1,000 pages | `.pdf` |
| **Compress PDF** | 200 MB | 2 | N/A | `.pdf` |
| **PDF to Word** | 30 MB | 1 | 100 pages | `.pdf` |
| **Word to PDF** | 25 MB | 1 | N/A | `.doc`, `.docx` |
| **PDF to PowerPoint** | 30 MB | 1 | 100 pages | `.pdf` |
| **PowerPoint to PDF** | 25 MB | 1 | N/A | `.ppt`, `.pptx` |
| **PDF to Excel** | 30 MB | 1 | 300 pages | `.pdf` |
| **Excel to PDF** | 25 MB | 1 | N/A | `.xls`, `.xlsx` |
| **Edit PDF** | 100 MB | 1 | N/A | `.pdf` |
| **PDF to JPG** | 50 MB | 2 | 200 pages | `.pdf` |
| **JPG to PDF** | 50 MB | 20 | N/A | `.jpg`, `.jpeg`, `.png`, `.bmp`, `.tiff` |
| **Sign PDF** | 50 MB | 3 | N/A | `.pdf` |
| **Watermark PDF** | 100 MB | 2 | N/A | `.pdf` |
| **Rotate PDF** | 100 MB | 20 | N/A | `.pdf` |
| **HTML to PDF** | N/A | 1 URL | N/A | HTTP/HTTPS URL |
| **Unlock PDF** | 100 MB | 2 | N/A | `.pdf` |
| **Protect PDF** | 100 MB | 2 | N/A | `.pdf` |
| **Organize PDF** | 100 MB | 5 | 500 pages total | `.pdf` |
| **PDF to PDF/A** | 100 MB | 1 | N/A | `.pdf` |
| **Repair PDF** | 100 MB | 1 | N/A | `.pdf` |
| **Page Numbers** | 100 MB | 2 | N/A | `.pdf` |
| **Scan to PDF** | 50 MB | 20 | N/A | `.jpg`, `.jpeg`, `.png` |
| **OCR PDF** | 30 MB | 1 | 50 pages | `.pdf` |
| **Compare PDF** | 100 MB | 2 | 100 pages each | `.pdf` |
| **Redact PDF** | 200 MB | 1 | N/A | `.pdf` |
| **Crop PDF** | 100 MB | 1 | N/A | `.pdf` |
| **PDF Forms** | 30 MB | 1 | N/A | `.pdf` |

---

## 4. Path Traversal & Filename Sanitization

Clients frequently send raw paths containing directory traversal vectors (`../../../etc/passwd` or `C:\Windows\System32\...`).
- **Sanitization Rule:** The server must discard all path components and extract only the strict basename via `pathlib.Path(filename).name`.
- **Character Whitelist:** The filename is cleaned to retain only alphanumeric characters, underscores, dashes, and periods:
  ```python
  import re
  clean_name = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', Path(raw_filename).name)
  ```
- **Internal Storage:** Uploaded files are saved strictly using randomly generated UUIDs (`f"{uuid.uuid4().hex}.pdf"`) inside the task sandbox, completely decoupling disk storage from user-supplied filenames.

---

## 5. Standard Error Codes & HTTP Response Schema

When a validation or processing failure occurs, the API returns a structured JSON error response conforming to RFC 7807:

```json
{
  "success": false,
  "error_code": "PASSWORD_REQUIRED",
  "message": "The uploaded PDF document is encrypted with a password.",
  "details": {
    "file": "financial_records.pdf",
    "encrypted": true,
    "encryption_type": "AES-256"
  }
}
```

### Authoritative Error Code Dictionary:

| Error Code | HTTP Status | Trigger Condition | Recommended User Action |
| :--- | :--- | :--- | :--- |
| `INVALID_FILE_TYPE` | 415 Unsupported Media Type | Magic bytes do not match expected signature for the tool. | Prompt user to upload a valid file matching the tool format. |
| `FILE_TOO_LARGE` | 413 Payload Too Large | Single file or aggregate upload size exceeds tool limit. | Ask user to compress the file or upgrade limits. |
| `MAX_FILES_EXCEEDED` | 400 Bad Request | Number of uploaded files exceeds tool ceiling. | Instruct user to reduce the number of selected files. |
| `PASSWORD_REQUIRED` | 401 Unauthorized | PDF has User password encryption and no password was provided. | Display inline password prompt modal. |
| `INVALID_PASSWORD` | 403 Forbidden | Provided password failed decryption verification. | Ask user to re-enter the correct document password. |
| `FILE_CORRUPT` | 422 Unprocessable Entity | File cannot be opened by PDF parsers due to severe byte corruption. | Recommend using the **Repair PDF** tool first. |
| `PAGE_RANGE_OUT_OF_BOUNDS` | 422 Unprocessable Entity | Requested page index exceeds total page count of document. | Highlight invalid page range in UI. |
| `INVALID_COORDINATES` | 422 Unprocessable Entity | Crop or annotation coordinates lie completely outside page bounds. | Reset coordinates to page boundaries. |
| `TABLES_NOT_FOUND` | 422 Unprocessable Entity | PDF to Excel failed to find tabular data structures. | Suggest OCR mode or raw text extraction. |
| `PROCESSING_TIMEOUT` | 504 Gateway Timeout | Subprocess or Celery task exceeded maximum runtime limit (e.g. 180s). | Advise user to try smaller page batches. |
| `INTERNAL_PROCESSING_ERROR` | 500 Internal Server Error | Unhandled library exception during stream manipulation. | Log full traceback internally; return generic client notice. |
