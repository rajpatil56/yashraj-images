import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent

# Load .env file
load_dotenv(BASE_DIR / ".env")

# Temp storage
TEMP_DIR = BACKEND_DIR / "temp_storage"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# Stirling-PDF Processing Engine Configuration
STIRLING_URL = os.getenv("STIRLING_URL", "http://localhost:8080").rstrip("/")
STIRLING_API_KEY = os.getenv("STIRLING_API_KEY", "").strip()
STIRLING_TIMEOUT_SECONDS = int(os.getenv("STIRLING_TIMEOUT_SECONDS", "120"))

# Redis and Celery configuration
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", REDIS_URL)

# Queues
QUEUE_LIGHTWEIGHT = "lightweight_queue"
QUEUE_CONVERSIONS = "conversions_queue"
QUEUE_HEAVY = "heavy_queue"

# File limits
MAX_FILE_SIZE_BYTES = 100 * 1024 * 1024  # 100 MB
ALLOWED_PDF_EXTENSIONS = {".pdf"}
ALLOWED_OFFICE_EXTENSIONS = {".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff", ".jfif"}
ALLOWED_EXTENSIONS = (
    ALLOWED_PDF_EXTENSIONS | ALLOWED_OFFICE_EXTENSIONS | ALLOWED_IMAGE_EXTENSIONS | {".html", ".htm"}
)

# Server settings
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
DEBUG = os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")

# CORS Configuration - Strict whitelist to prevent wildcard with credentials
CORS_ORIGINS_RAW = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:8000,http://127.0.0.1:8000,http://localhost:3000,http://127.0.0.1:3000,http://localhost:8080,http://127.0.0.1:8080"
)
CORS_ORIGINS = [origin.strip() for origin in CORS_ORIGINS_RAW.split(",") if origin.strip() and origin.strip() != "*"]
