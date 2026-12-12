import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from backend.config import BASE_DIR, CORS_ORIGINS, DEBUG
from backend.utils.exceptions import PDFProcessingError, pdf_exception_handler, generic_exception_handler
from backend.utils.file_manager import cleanup_old_files
from backend.routes.pdf_routes import router as pdf_router
from backend.routes.job_routes import router as job_router
from backend.routes.image_routes import router as image_router
from backend.i18n.languages import NON_EN_CODES
from backend.i18n.localizer import render_localized_html, render_lang_sitemap, render_sitemap_index

@asynccontextmanager
async def lifespan(app: FastAPI):
    cleanup_old_files()
    yield

app = FastAPI(
    title="Yashraj Images & PDF Suite Engine",
    description="High-performance Python FastAPI engine for genuine PDF manipulation, conversions, and background jobs.",
    version="2.0.0",
    docs_url="/api/docs" if DEBUG else None,
    redoc_url=None,
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "x-original-size", "x-compressed-size", "x-savings-percent", "x-match-percentage", "x-differences-count", "x-saved-bytes", "x-already-optimized", "x-compress-message", "x-output-size", "x-output-width", "x-output-height", "x-output-filename", "x-detected-faces", "x-censored-regions"]
)

@app.middleware("http")
async def no_cache_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path.lower()
    if path.endswith(".html") or path == "/" or not any(path.endswith(ext) for ext in [".js", ".css", ".png", ".jpg", ".svg", ".woff", ".woff2", ".ttf"]):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

# Error handlers
app.add_exception_handler(PDFProcessingError, pdf_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# Include API Routers
app.include_router(pdf_router)
app.include_router(job_router)
app.include_router(image_router)


from backend.services.stirling_client import stirling_client

# Health check
@app.get("/api/health")
async def health_check():
    stirling_status = await stirling_client.check_health()
    engines = {
        "pymupdf": True,
        "pikepdf": True,
        "pypdfium2": True,
        "pdfplumber": True
    }
    return {
        "status": "ok",
        "service": "ImageLover PDF Processing Gateway",
        "backend": "FastAPI (Python 3.11)",
        "stirling_pdf": stirling_status,
        "pdf_engines": engines,
        "native_engines": engines
    }


# Static Folders
assets_dir = BASE_DIR / "assets"
font_dir = BASE_DIR / "font"
img_dir = BASE_DIR / "img"

if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
if font_dir.exists():
    app.mount("/font", StaticFiles(directory=str(font_dir)), name="font")
if img_dir.exists():
    app.mount("/img", StaticFiles(directory=str(img_dir)), name="img")





# Technical SEO Endpoints (robots.txt & sitemap.xml)
@app.get("/robots.txt", include_in_schema=False)
async def serve_robots(request: Request):
    robots_file = BASE_DIR / "robots.txt"
    if robots_file.is_file():
        return PlainTextResponse(robots_file.read_text(encoding="utf-8"))
    base_url = os.getenv("SITE_URL", str(request.base_url).rstrip("/")).rstrip("/")
    content = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /api/\n"
        "Disallow: /backend/\n"
        "Disallow: /tests/\n"
        f"Sitemap: {base_url}/sitemap.xml\n"
    )
    return PlainTextResponse(content)


def _get_base_url(request: Request) -> str:
    return os.getenv("SITE_URL", str(request.base_url).rstrip("/")).rstrip("/")


def _safe_static_under_base(rel_path: str):
    candidate = (BASE_DIR / rel_path).resolve()
    base_resolved = BASE_DIR.resolve()
    try:
        candidate.relative_to(base_resolved)
    except ValueError:
        return None
    if candidate.is_file():
        return candidate
    return None


@app.get("/sitemap.xml", include_in_schema=False)
async def serve_sitemap(request: Request):
    xml = render_sitemap_index(_get_base_url(request))
    return Response(content=xml, media_type="application/xml")


@app.get("/sitemaps/sitemap-{lang}.xml", include_in_schema=False)
async def serve_lang_sitemap(lang: str, request: Request):
    xml = render_lang_sitemap(lang, _get_base_url(request))
    if xml is None:
        return JSONResponse(status_code=404, content={"status": "error", "message": f"Sitemap for '{lang}' not found."})
    return Response(content=xml, media_type="application/xml")


# Canonical English redirects (/en/... -> /...)
@app.get("/en", include_in_schema=False)
@app.get("/en/", include_in_schema=False)
async def redirect_en_root():
    return RedirectResponse(url="/", status_code=301)


@app.get("/en/{rest_path:path}", include_in_schema=False)
async def redirect_en_subpath(rest_path: str):
    if rest_path == "index.html":
        return RedirectResponse(url="/", status_code=301)
    return RedirectResponse(url=f"/{rest_path}", status_code=301)


# Root page (English canonical)
@app.get("/")
async def serve_index(request: Request):
    html_out = render_localized_html("index.html", "en", _get_base_url(request))
    if html_out is not None:
        return HTMLResponse(content=html_out)
    return JSONResponse({"status": "running"})


# PDF Portal
@app.get("/pdf")
@app.get("/pdf.html")
async def serve_pdf_portal(request: Request):
    html_out = render_localized_html("pdf.html", "en", _get_base_url(request))
    if html_out is not None:
        return HTMLResponse(content=html_out)
    return FileResponse(str(BASE_DIR / "index.html"))


# Localized language prefix routes (27 non-English languages)
@app.get("/{lang}/{rest_path:path}", include_in_schema=False)
async def serve_localized_subpath(lang: str, rest_path: str, request: Request):
    if lang not in NON_EN_CODES:
        return JSONResponse(status_code=404, content={"status": "error", "message": f"Page '/{lang}/{rest_path}' not found."})

    # Static assets passthrough so relative paths inside unmodified tool scripts work under /{lang}/
    if rest_path.startswith(("assets/", "img/", "font/")):
        static_file = _safe_static_under_base(rest_path)
        if static_file is not None:
            return FileResponse(str(static_file))
        return JSONResponse(status_code=404, content={"status": "error", "message": "Asset not found."})

    base_url = _get_base_url(request)
    if rest_path == "":
        html_out = render_localized_html("index.html", lang, base_url)
        return HTMLResponse(content=html_out)

    if rest_path == "index.html":
        return RedirectResponse(url=f"/{lang}/", status_code=301)

    target_name = rest_path if rest_path.endswith(".html") else f"{rest_path}.html"
    if (BASE_DIR / target_name).is_file():
        html_out = render_localized_html(target_name, lang, base_url)
        if html_out is not None:
            return HTMLResponse(content=html_out)

    static_file = _safe_static_under_base(rest_path)
    if static_file is not None:
        return FileResponse(str(static_file))

    return JSONResponse(status_code=404, content={"status": "error", "message": f"Page '/{lang}/{rest_path}' not found."})


# Serve single-segment HTML pages OR language homepages (/es, /hi, /zh-cn, etc.)
@app.get("/{page_name}")
async def serve_html_page(page_name: str, request: Request):
    base_url = _get_base_url(request)
    if page_name in NON_EN_CODES:
        return RedirectResponse(url=f"/{page_name}/", status_code=301)

    target = BASE_DIR / page_name
    if target.is_file():
        if target.suffix.lower() == ".html":
            html_out = render_localized_html(target.name, "en", base_url)
            if html_out is not None:
                return HTMLResponse(content=html_out)
        return FileResponse(str(target))

    if not page_name.endswith(".html"):
        target_html = BASE_DIR / f"{page_name}.html"
        if target_html.is_file():
            html_out = render_localized_html(target_html.name, "en", base_url)
            if html_out is not None:
                return HTMLResponse(content=html_out)

    return JSONResponse(status_code=404, content={"status": "error", "message": f"Page '{page_name}' not found."})
