from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
import logging

logger = logging.getLogger(__name__)


class PDFProcessingError(HTTPException):
    def __init__(self, message: str, status_code: int = 400, details: str = None):
        super().__init__(status_code=status_code, detail=message)
        self.message = message
        self.details = details


class ValidationError(PDFProcessingError):
    def __init__(self, message: str, details: str = None):
        super().__init__(message=message, status_code=422, details=details)


class FileTooLargeError(PDFProcessingError):
    def __init__(self, message: str = "Uploaded file exceeds maximum permitted size."):
        super().__init__(message=message, status_code=413)


class PasswordRequiredError(PDFProcessingError):
    def __init__(self, message: str = "Document is encrypted and requires a valid password."):
        super().__init__(message=message, status_code=401)


class ResourceNotFoundError(PDFProcessingError):
    def __init__(self, message: str = "Requested resource or job not found."):
        super().__init__(message=message, status_code=404)


async def pdf_exception_handler(request: Request, exc: PDFProcessingError):
    logger.error(f"PDFProcessingError on {request.url.path}: {exc.message}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "message": exc.message,
            "details": exc.details,
            "code": exc.status_code,
        },
    )


async def generic_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled server error on {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "An internal server error occurred while processing the document.",
            "details": str(exc),
            "code": 500,
        },
    )
