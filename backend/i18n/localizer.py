"""Server-Side HTML Localization & International SEO Engine for Yashraj Images.
Safely localizes all 52 canonical pages (+ aliases) across all 28 languages without altering any inline tool scripts.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from backend.config import BASE_DIR
from backend.i18n.languages import (
    ALL_LANG_CODES,
    LANGUAGES,
    LANG_MAP,
    localized_abs_url,
    localized_path,
)
from backend.i18n.content_builder import (
    ALL_PACKS,
    EN_UI,
    GUIDES_META,
    TOOL_META,
    get_guides_info,
    get_portal_info,
    get_tool_info,
    get_ui,
)

# Canonical alias mapping (mirrors verified English SEO inventory)
CANONICAL_ALIAS_MAP: Dict[str, str] = {
    "add-pdf-page-number.html": "page-numbers-pdf.html",
    "add_pdf_page_number.html": "page-numbers-pdf.html",
    "page_numbers_pdf.html": "page-numbers-pdf.html",
    "pdf-add-watermark.html": "watermark-pdf.html",
    "pdf_add_watermark.html": "watermark-pdf.html",
    "watermark_pdf.html": "watermark-pdf.html",
    "convert-pdf-to-pdfa.html": "pdf-to-pdfa.html",
    "convert_pdf_to_pdfa.html": "pdf-to-pdfa.html",
    "pdf_to_pdfa.html": "pdf-to-pdfa.html",
    "convert-from-jpg.html": "jpg-to-image.html",
    "convert_from_jpg.html": "jpg-to-image.html",
    "jpg_to_image.html": "jpg-to-image.html",
    "blur_face.html": "blur-face.html",
    "compare_pdf.html": "compare-pdf.html",
    "compress_image.html": "compress-image.html",
    "compress_pdf.html": "compress-pdf.html",
    "convert_to_jpg.html": "convert-to-jpg.html",
    "crop_image.html": "crop-image.html",
    "crop_pdf.html": "crop-pdf.html",
    "edit_pdf.html": "edit-pdf.html",
    "excel_to_pdf.html": "excel-to-pdf.html",
    "html_to_image.html": "html-to-image.html",
    "html_to_pdf.html": "html-to-pdf.html",
    "jpg_to_pdf.html": "jpg-to-pdf.html",
    "meme_generator.html": "meme-generator.html",
    "merge_pdf.html": "merge-pdf.html",
    "ocr_pdf.html": "ocr-pdf.html",
    "organize_pdf.html": "organize-pdf.html",
    "pdf_to_excel.html": "pdf-to-excel.html",
    "pdf_to_jpg.html": "pdf-to-jpg.html",
    "pdf_to_powerpoint.html": "pdf-to-powerpoint.html",
    "pdf_to_word.html": "pdf-to-word.html",
    "photo_editor.html": "photo-editor.html",
    "powerpoint_to_pdf.html": "powerpoint-to-pdf.html",
    "protect_pdf.html": "protect-pdf.html",
    "redact_pdf.html": "redact-pdf.html",
    "remove_background.html": "remove-background.html",
    "repair_pdf.html": "repair-pdf.html",
    "resize_image.html": "resize-image.html",
    "rotate_image.html": "rotate-image.html",
    "rotate_pdf.html": "rotate-pdf.html",
    "scan_pdf.html": "scan-pdf.html",
    "sign_pdf.html": "sign-pdf.html",
    "split_pdf.html": "split-pdf.html",
    "unlock_pdf.html": "unlock-pdf.html",
    "upscale_image.html": "upscale-image.html",
    "watermark_image.html": "watermark-image.html",
    "word_to_pdf.html": "word-to-pdf.html",
}

GUIDE_SLUGS = {g["slug"] for g in GUIDES_META}
PORTAL_FILES = {"index.html", "pdf.html", "img.html", "about.html", "contact.html", "guides.html"}
INDEXABLE_PAGES: List[str] = (
    ["index.html", "pdf.html", "img.html"]
    + sorted([k for k, v in TOOL_META.items() if v["group"] == "pdf"])
    + sorted([k for k, v in TOOL_META.items() if v["group"] == "img"])
    + ["guides.html"]
    + [g["slug"] for g in GUIDES_META]
    + ["about.html", "contact.html"]
)

# In-memory HTML cache: {(raw_fname, lang, base_url): rendered_html}
_HTML_CACHE: Dict[Tuple[str, str, str], str] = {}

# Exact English tool names for header/nav/footer/button replacement per tool key
_EN_DROPDOWN_LABELS = {
    "merge-pdf.html": ["Merge PDF"],
    "split-pdf.html": ["Split PDF"],
    "compress-pdf.html": ["Compress PDF"],
    "organize-pdf.html": ["Organize PDF"],
    "rotate-pdf.html": ["Rotate PDF"],
    "crop-pdf.html": ["Crop PDF"],
    "page-numbers-pdf.html": ["Page Numbers PDF", "Page Numbers"],
    "compare-pdf.html": ["Compare PDF"],
    "repair-pdf.html": ["Repair PDF"],
    "pdf-to-jpg.html": ["PDF to JPG"],
    "jpg-to-pdf.html": ["JPG to PDF"],
    "pdf-to-word.html": ["PDF to Word"],
    "word-to-pdf.html": ["Word to PDF"],
    "pdf-to-powerpoint.html": ["PDF to PowerPoint"],
    "powerpoint-to-pdf.html": ["PowerPoint to PDF"],
    "pdf-to-excel.html": ["PDF to Excel"],
    "excel-to-pdf.html": ["Excel to PDF"],
    "pdf-to-pdfa.html": ["PDF to PDF/A"],
    "html-to-pdf.html": ["HTML to PDF"],
    "sign-pdf.html": ["Sign PDF"],
    "watermark-pdf.html": ["Watermark PDF"],
    "protect-pdf.html": ["Protect PDF"],
    "unlock-pdf.html": ["Unlock PDF"],
    "edit-pdf.html": ["Edit PDF"],
    "redact-pdf.html": ["Redact PDF"],
    "ocr-pdf.html": ["OCR PDF"],
    "scan-pdf.html": ["Scan to PDF", "QR Code Scanner PDF"],
    "compress-image.html": ["Compress IMAGE"],
    "resize-image.html": ["Resize IMAGE"],
    "crop-image.html": ["Crop IMAGE"],
    "convert-to-jpg.html": ["Convert to JPG"],
    "jpg-to-image.html": ["Convert from JPG"],
    "photo-editor.html": ["Photo Editor Studio", "Photo Editor"],
    "upscale-image.html": ["Upscale Image"],
    "remove-background.html": ["Remove Background"],
    "watermark-image.html": ["Watermark IMAGE"],
    "meme-generator.html": ["Meme Generator"],
    "rotate-image.html": ["Rotate IMAGE"],
    "html-to-image.html": ["HTML to Image", "HTML to IMAGE"],
    "blur-face.html": ["Blur Face"],
}

_GLOBE_SVG = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="12" cy="12" r="10"></circle>'
    '<line x1="2" y1="12" x2="22" y2="12"></line>'
    '<path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"></path>'
    '</svg>'
)


def resolve_canonical_fname(raw_fname: str) -> str:
    fname = raw_fname.strip("/")
    if not fname:
        return "index.html"
    if not fname.endswith(".html") and (BASE_DIR / f"{fname}.html").is_file():
        fname = f"{fname}.html"
    return CANONICAL_ALIAS_MAP.get(fname, fname)


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def build_hreflang_links(base_url: str, canonical_fname: str) -> str:
    lines = [
        f'  <link rel="alternate" hreflang="x-default" href="{esc(localized_abs_url(base_url, "en", canonical_fname))}">'
    ]
    for item in LANGUAGES:
        href = localized_abs_url(base_url, item["code"], canonical_fname)
        lines.append(f'  <link rel="alternate" hreflang="{esc(item["hreflang"])}" href="{esc(href)}">')
    return "\n".join(lines)


def render_language_selector_html(current_lang: str, canonical_fname: str) -> str:
    ui = get_ui(current_lang)
    cur_meta = LANG_MAP.get(current_lang, LANG_MAP["en"])
    full_label = cur_meta["native"]
    links = []
    for item in LANGUAGES:
        lc = item["code"]
        href = localized_path(lc, canonical_fname)
        cur_attr = ' aria-current="true"' if lc == current_lang else ""
        links.append(
            f'<a class="yri-lang-item" href="{esc(href)}" hreflang="{esc(item["hreflang"])}"{cur_attr}>'
            f'<span>{esc(item["native"])}</span>'
            f"</a>"
        )
    return (
        f'<div class="yri-lang-switcher" data-current-lang="{esc(current_lang)}">\n'
        f'  <button type="button" class="yri-lang-btn" aria-haspopup="true" aria-expanded="false" '
        f'title="{esc(ui["language"])}: {esc(full_label)}">\n'
        f'    {_GLOBE_SVG}\n'
        f'    <span class="yri-lang-btn__label">{esc(full_label)}</span>\n'
        f'    <span aria-hidden="true" style="font-size:9px;">&#9662;</span>\n'
        f"  </button>\n"
        f'  <div class="yri-lang-panel" role="dialog" aria-label="{esc(ui["language"])}">\n'
        f'    <div class="yri-lang-panel__head">{esc(ui["language"])}</div>\n'
        f'    <div class="yri-lang-grid">{"".join(links)}</div>\n'
        f"  </div>\n"
        f"</div>"
    )


def render_footer_lang_bar(current_lang: str, canonical_fname: str) -> str:
    ui = get_ui(current_lang)
    anchors = []
    for item in LANGUAGES:
        lc = item["code"]
        href = localized_path(lc, canonical_fname)
        cur_attr = ' aria-current="true"' if lc == current_lang else ""
        anchors.append(
            f'<a href="{esc(href)}" hreflang="{esc(item["hreflang"])}"{cur_attr}>{esc(item["native"])}</a>'
        )
    return (
        f'<div class="seo-lang-footer-bar">\n'
        f'  <strong style="font-size:12px;">{esc(ui["language"])}:</strong>\n'
        f'  {" ".join(anchors)}\n'
        f'</div>'
    )


def _inject_switcher_and_script(doc: str, current_lang: str, canonical_fname: str) -> str:
    switcher = render_language_selector_html(current_lang, canonical_fname)
    # Place inside header nav/right bar so it stays visible on both desktop and mobile
    if '<div class="header-badge-group">' in doc:
        doc = doc.replace('<div class="header-badge-group">', switcher + '\n    <div class="header-badge-group">', 1)
    elif '<div class="header__right">' in doc:
        doc = doc.replace('<div class="header__right">', '<div class="header__right">\n        ' + switcher, 1)
    elif '<button id="mobileMenuBtn"' in doc:
        doc = doc.replace('<button id="mobileMenuBtn"', switcher + '\n      <button id="mobileMenuBtn"', 1)
    elif "</nav>" in doc:
        doc = doc.replace("</nav>", switcher + "\n  </nav>", 1)

    # Also add language crawl bar inside footer bottom area
    footer_bar = render_footer_lang_bar(current_lang, canonical_fname)
    if '<div class="seo-portal-footer__bottom">' in doc:
        doc = doc.replace('<div class="seo-portal-footer__bottom">', footer_bar + '\n      <div class="seo-portal-footer__bottom">', 1)
    elif '<div class="footer__bottom"' in doc:
        doc = doc.replace('<div class="footer__bottom"', footer_bar + '\n    <div class="footer__bottom"', 1)

    # Inject client runtime helper before </body>
    ui = get_ui(current_lang)
    runtime_map = {}
    if current_lang != "en":
        runtime_map = {
            "Please select a file first.": ui["toast_select"],
            "Please select a PDF file first.": ui["toast_select"],
            "Please select an image first.": ui["toast_select"],
            "Download started!": ui["toast_dl"],
            "Processing your files...": ui["processing"],
            "Processing your PDF...": ui["processing"],
            "Processing your image...": ui["processing"],
        }
    cfg = json.dumps({"lang": current_lang, "runtime_map": runtime_map}, ensure_ascii=False)
    cfg_tag = f'  <script type="application/json" id="yri-i18n-cfg">{cfg}</script>\n'
    js_tag = f'{cfg_tag}  <script defer src="/assets/js/i18n-ui.js"></script>\n'
    if "</head>" in doc:
        doc = doc.replace("</head>", cfg_tag + "</head>", 1)
    if "</body>" in doc:
        doc = doc.replace("</body>", '  <script defer src="/assets/js/i18n-ui.js"></script>\n</body>', 1)
    else:
        doc += js_tag
    return doc


def _protect_non_seo_scripts_and_styles(raw: str):
    """Extract functional <script> (excluding JSON-LD) and <style> blocks so tool code stays byte-identical."""
    scripts: List[str] = []
    styles: List[str] = []

    def _repl_script(match: re.Match) -> str:
        full = match.group(0)
        attrs = match.group(1) or ""
        if "application/ld+json" in attrs.lower():
            return full
        idx = len(scripts)
        scripts.append(full)
        return f"__YRI_SCRIPT_TOKEN_{idx}__"

    def _repl_style(match: re.Match) -> str:
        full = match.group(0)
        idx = len(styles)
        styles.append(full)
        return f"__YRI_STYLE_TOKEN_{idx}__"

    protected = re.sub(r"<script\b([^>]*)>[\s\S]*?</script>", _repl_script, raw, flags=re.I)
    protected = re.sub(r"<style\b[^>]*>[\s\S]*?</style>", _repl_style, protected, flags=re.I)
    return protected, scripts, styles


def _restore_protected(doc: str, scripts: List[str], styles: List[str]) -> str:
    for idx, block in enumerate(styles):
        doc = doc.replace(f"__YRI_STYLE_TOKEN_{idx}__", block)
    for idx, block in enumerate(scripts):
        doc = doc.replace(f"__YRI_SCRIPT_TOKEN_{idx}__", block)
    return doc


def _update_head_localized(doc: str, lang: str, canonical_fname: str, base_url: str, title: str, desc: str, kw: str, og_type: str, is_indexable: bool, jsonld_obj: dict) -> str:
    lang_info = LANG_MAP[lang]
    # Update <html lang dir>
    doc = re.sub(
        r"<html\b[^>]*>",
        f'<html lang="{esc(lang_info["hreflang"])}" dir="{esc(lang_info["dir"])}">',
        doc,
        count=1,
        flags=re.I,
    )
    # Remove old SEO tags from <head> cleanly while keeping stylesheets, favicon, vendor CSS
    doc = re.sub(r"<title>[\s\S]*?</title>", f"<title>{esc(title)}</title>", doc, count=1, flags=re.I)
    doc = re.sub(r'<meta\s+name="description"[^>]*>', f'<meta name="description" content="{esc(desc)}">', doc, count=1, flags=re.I)
    doc = re.sub(r'<meta\s+name="keywords"[^>]*>\s*', "", doc, flags=re.I)
    doc = re.sub(r'<meta\s+name="robots"[^>]*>\s*', "", doc, flags=re.I)
    doc = re.sub(r'<link\s+rel="canonical"[^>]*>\s*', "", doc, flags=re.I)
    doc = re.sub(r'<link\s+rel="alternate"\s+hreflang="[^"]*"[^>]*>\s*', "", doc, flags=re.I)
    doc = re.sub(r'<meta\s+property="og:[^"]*"[^>]*>\s*', "", doc, flags=re.I)
    doc = re.sub(r'<meta\s+name="twitter:[^"]*"[^>]*>\s*', "", doc, flags=re.I)
    doc = re.sub(r'\s*<script\s+type="application/ld\+json">[\s\S]*?</script>', "", doc, flags=re.I)

    abs_url = localized_abs_url(base_url, lang, canonical_fname)
    og_img = f"{base_url.rstrip('/')}/assets/img/og-yashraj.png"
    robots_val = "index, follow" if is_indexable else "noindex, follow"
    hreflang_block = build_hreflang_links(base_url, canonical_fname) if is_indexable else ""

    head_seo = (
        f'  <meta name="keywords" content="{esc(kw)}">\n'
        f'  <meta name="robots" content="{robots_val}">\n'
        f'  <link rel="canonical" href="{esc(abs_url)}">\n'
        f"{hreflang_block}\n"
        f'  <meta property="og:site_name" content="Yashraj Images">\n'
        f'  <meta property="og:locale" content="{esc(lang_info["og_locale"])}">\n'
        f'  <meta property="og:title" content="{esc(title)}">\n'
        f'  <meta property="og:description" content="{esc(desc)}">\n'
        f'  <meta property="og:type" content="{esc(og_type)}">\n'
        f'  <meta property="og:url" content="{esc(abs_url)}">\n'
        f'  <meta property="og:image" content="{esc(og_img)}">\n'
        f'  <meta property="og:image:width" content="1200">\n'
        f'  <meta property="og:image:height" content="630">\n'
        f'  <meta name="twitter:card" content="summary_large_image">\n'
        f'  <meta name="twitter:title" content="{esc(title)}">\n'
        f'  <meta name="twitter:description" content="{esc(desc)}">\n'
        f'  <meta name="twitter:image" content="{esc(og_img)}">\n'
        f'  <script type="application/ld+json">\n{json.dumps(jsonld_obj, ensure_ascii=False, indent=2)}\n  </script>\n'
    )
    if 'href="assets/css/seo.css"' not in doc and 'href="/assets/css/seo.css"' not in doc:
        head_seo = '  <link rel="stylesheet" href="assets/css/seo.css">\n' + head_seo
    doc = doc.replace("</head>", head_seo + "</head>", 1)
    return doc


def _translate_header_and_nav(doc: str, lang: str) -> str:
    ui = get_ui(lang)
    pack = ALL_PACKS[lang]
    tools_map = pack["tools"]
    home_href = localized_path(lang, "index.html")

    def _sub_header(match: re.Match) -> str:
        hdr = match.group(0)
        # Replace suite switcher and dropdown labels carefully inside <header>
        hdr = hdr.replace('href="index.html"', f'href="{esc(home_href)}"')
        hdr = re.sub(r"(>\s*)All Tools \(40\)(\s*<)", rf"\1{esc(ui['all_tools'])}\2", hdr)
        hdr = re.sub(r"(>\s*)PDF Tools \(27\)(\s*<)", rf"\1{esc(ui['pdf_tools'])}\2", hdr)
        hdr = re.sub(r"(>\s*)PDF Suite \(27\)(\s*<)", rf"\1{esc(ui['pdf_suite'])}\2", hdr)
        hdr = re.sub(r"(>\s*)Image Tools \(13\)(\s*<)", rf"\1{esc(ui['img_tools'])}\2", hdr)
        hdr = re.sub(r"(>\s*)Image Suite \(13\)(\s*<)", rf"\1{esc(ui['img_suite'])}\2", hdr)
        hdr = hdr.replace("All Tools <i", f"{esc(ui['all_tools_dd'])} <i")
        hdr = hdr.replace("Organize &amp; Optimize PDF", esc(ui["col_org"]))
        hdr = hdr.replace("Organize & Optimize PDF", esc(ui["col_org"]))
        hdr = hdr.replace("Convert PDF", esc(ui["col_conv"]))
        hdr = hdr.replace("Security &amp; Edit PDF", esc(ui["col_sec"]))
        hdr = hdr.replace("Security & Edit PDF", esc(ui["col_sec"]))
        hdr = hdr.replace("Image Tools Suite", esc(ui["col_img"]))
        hdr = hdr.replace("Free &amp; Open", esc(ui["free_open"]))
        hdr = hdr.replace("Free & Open", esc(ui["free_open"]))
        hdr = hdr.replace("Secure Server Processing", esc(ui["secure_proc"]))
        hdr = hdr.replace("100% Local Client Engine (Zero Server Uploads)", esc(ui["mode_browser"]))
        hdr = hdr.replace("FastAPI Server Engine", esc(ui["cloud_engine"]))
        hdr = hdr.replace(">How-To Guides<", f">{esc(ui['guides'])}<")
        hdr = hdr.replace(">GUIDES<", f">{esc(ui['guides'])}<")
        hdr = hdr.replace(">Guides<", f">{esc(ui['guides'])}<")

        # Translate each tool link inside <header> by its href target
        def _repl_a(m: re.Match) -> str:
            pre, href, mid, text, post = m.groups()
            c = resolve_canonical_fname(href)
            if c in tools_map:
                return f"{pre}{href}{mid}{esc(tools_map[c][0])}{post}"
            return m.group(0)

        hdr = re.sub(r'(<a\b[^>]*href=")([^"]+\.html)("[^>]*>)([^<]+)(</a>)', _repl_a, hdr)
        return hdr

    doc = re.sub(r"<header\b[\s\S]*?</header>", _sub_header, doc, count=1, flags=re.I)

    # Also translate mobile drawer if present on index/hubs
    def _sub_drawer(match: re.Match) -> str:
        dr = match.group(0)
        dr = dr.replace('href="index.html"', f'href="{esc(home_href)}"')
        dr = dr.replace("All Tools (40)", esc(ui["all_tools"]))
        dr = dr.replace("PDF Suite (27)", esc(ui["pdf_suite"]))
        dr = dr.replace("PDF Tools (27)", esc(ui["pdf_tools"]))
        dr = dr.replace("Image Suite (13)", esc(ui["img_suite"]))
        dr = dr.replace("Image Tools (13)", esc(ui["img_tools"]))
        dr = dr.replace("How-To Guides", esc(ui["guides"]))
        return dr

    doc = re.sub(r'<div[^>]*id="mobileNavDrawer"[\s\S]*?</div>\s*(?=<main|<section)', _sub_drawer, doc, count=1, flags=re.I)
    return doc


def _translate_footer(doc: str, lang: str) -> str:
    ui = get_ui(lang)
    tools_map = ALL_PACKS[lang]["tools"]
    home_href = localized_path(lang, "index.html")

    def _sub_footer(match: re.Match) -> str:
        ft = match.group(0)
        ft = ft.replace('href="index.html"', f'href="{esc(home_href)}"')
        ft = ft.replace("Organize &amp; Optimize PDF", esc(ui["f_org"]))
        ft = ft.replace("Convert &amp; Security PDF", esc(ui["f_conv"]))
        ft = ft.replace("Convert &amp; Secure PDF", esc(ui["f_conv"]))
        ft = ft.replace("Image Editing &amp; AI", esc(ui["f_img"]))
        ft = ft.replace("Guides &amp; Info", esc(ui["f_info"]))
        ft = ft.replace("Popular PDF Tools", esc(ui["f_org"]))
        ft = ft.replace("Image Tools", esc(ui["img_tools"]))
        ft = ft.replace("Convert Tools", esc(ui["f_conv"]))
        ft = ft.replace("About &amp; Info", esc(ui["f_info"]))

        def _repl_fa(m: re.Match) -> str:
            pre, href, mid, text, post = m.groups()
            c = resolve_canonical_fname(href)
            if c in tools_map:
                return f"{pre}{href}{mid}{esc(tools_map[c][0])}{post}"
            if c == "pdf.html":
                return f"{pre}{href}{mid}{esc(ui['pdf_tools'])}{post}"
            if c == "img.html":
                return f"{pre}{href}{mid}{esc(ui['img_tools'])}{post}"
            if c == "guides.html":
                return f"{pre}{href}{mid}{esc(ui['guides'])}{post}"
            return m.group(0)

        ft = re.sub(r'(<a\b[^>]*href=")([^"]+\.html)("[^>]*>)([^<]+)(</a>)', _repl_fa, ft)
        ft = re.sub(
            r'(<(?:div class="copyright"[^>]*|span)>)\s*&copy; 2026 Yashraj Images[^<]*(</(?:div|span)>)',
            rf"\g<1>{esc(ui['f_copy'])}\g<2>",
            ft,
            count=1,
        )
        return ft

    doc = re.sub(r'<footer\b[^>]*>[\s\S]*?</footer>', _sub_footer, doc, count=1, flags=re.I)
    return doc


def _translate_breadcrumbs(doc: str, lang: str, items: List[Tuple[str, Optional[str]]]) -> str:
    lis = []
    for idx, (label, href) in enumerate(items):
        sep = '<span class="seo-breadcrumbs__sep" aria-hidden="true">/</span>' if idx > 0 else ""
        if href:
            target = localized_path(lang, "index.html") if href == "index.html" else href
            lis.append(f'<li>{sep}<a href="{esc(target)}">{esc(label)}</a></li>')
        else:
            lis.append(f'<li>{sep}<span aria-current="page">{esc(label)}</span></li>')
    nav = f'<nav class="seo-breadcrumbs" aria-label="Breadcrumb">\n      <ol>{"".join(lis)}</ol>\n    </nav>'
    return re.sub(r'<nav class="seo-breadcrumbs"[^>]*>[\s\S]*?</nav>', nav, doc, count=1)


def _localize_portal_cards(doc: str, lang: str) -> str:
    tools_map = ALL_PACKS[lang]["tools"]

    def _repl_card(m: re.Match) -> str:
        block = m.group(0)
        href = m.group(1)
        canon = resolve_canonical_fname(href)
        if canon not in tools_map:
            return block
        name, card_desc, *_ = tools_map[canon]
        block = re.sub(r"(<h3\b[^>]*>)[\s\S]*?(</h3>)", rf"\g<1>{esc(name)}\g<2>", block, count=1)
        block = re.sub(r"(<p\b[^>]*>)[\s\S]*?(</p>)", rf"\g<1>{esc(card_desc)}\g<2>", block, count=1)
        return block

    # Match both <a ... class="tool-card" href="...">...</a> and <a href="..." class="tool-card"...>...</a>
    doc = re.sub(
        r'<a\b(?=[^>]*\btool-card\b)[^>]*href="([^"]+)"[^>]*>[\s\S]*?</a>',
        _repl_card,
        doc,
    )
    return doc


def _build_localized_tool_seo_section(lang: str, canonical_fname: str, info: dict) -> str:
    ui = get_ui(lang)
    pack_tools = ALL_PACKS[lang]["tools"]
    feats_li = "".join(f"<li>{esc(x)}</li>" for x in info["features"])
    fmts_badges = " ".join(f'<span class="seo-format-badge">{esc(x)}</span>' for x in info["formats"])
    uses_li = "".join(f"<li>{esc(x)}</li>" for x in info["use_cases"])
    steps_cards = "".join(
        f'<div class="seo-step-card"><div class="seo-step-card__num">{i}</div>'
        f'<div class="seo-step-card__title">{esc(st)}</div>'
        f'<div class="seo-step-card__desc">{esc(sd)}</div></div>'
        for i, (st, sd) in enumerate(info["steps"], 1)
    )
    faq_cards = "".join(
        f'<div class="seo-faq-item"><h3>{esc(q)}</h3><p>{esc(a)}</p></div>'
        for q, a in info["faqs"]
    )
    rel_cards = []
    for rfname in info["related"]:
        if rfname in pack_tools:
            rt = pack_tools[rfname]
            rel_cards.append(
                f'<a class="seo-related-card" href="{esc(rfname)}">'
                f'<span class="seo-related-card__title">{esc(rt[0])}</span>'
                f'<span class="seo-related-card__desc">{esc(rt[1])}</span></a>'
            )
    return (
        f'<section class="seo-tool-section" aria-label="{esc(info["name"])}">\n'
        f'  <div class="seo-tool-section__inner">\n'
        f'    <div class="seo-tool-overview">\n'
        f'      <h2>{esc(ui["h_what"].format(name=info["name"]))}</h2>\n'
        f'      <p>{esc(info["overview"])}</p>\n'
        f'    </div>\n'
        f'    <div class="seo-tool-grid-2">\n'
        f'      <div class="seo-panel">\n'
        f'        <h3>{esc(ui["h_features"])}</h3>\n'
        f'        <ul>{feats_li}</ul>\n'
        f'      </div>\n'
        f'      <div class="seo-panel">\n'
        f'        <h3>{esc(ui["h_formats"])}</h3>\n'
        f'        <div class="seo-format-badges">{fmts_badges}</div>\n'
        f'        <p style="font-size:13.5px; color:#475569; margin:0 0 12px;"><strong>{esc(ui["h_mode"])}</strong> {esc(info["mode_label"])}</p>\n'
        f'        <h3 style="margin-top:8px;">{esc(ui["h_uses"])}</h3>\n'
        f'        <ul>{uses_li}</ul>\n'
        f'      </div>\n'
        f'    </div>\n'
        f'    <h2 class="seo-tool-steps-title">{esc(ui["h_steps"].format(name=info["name"]))}</h2>\n'
        f'    <div class="seo-steps-grid">{steps_cards}</div>\n'
        f'    <div class="seo-faq-wrap">\n'
        f'      <h2 class="seo-tool-steps-title">{esc(ui["h_faq"])}</h2>\n'
        f'      <div class="seo-faq-list">{faq_cards}</div>\n'
        f'    </div>\n'
        f'    <div class="seo-related-wrap">\n'
        f'      <h2 class="seo-tool-steps-title">{esc(ui["h_related"])}</h2>\n'
        f'      <div class="seo-related-grid">{"".join(rel_cards)}</div>\n'
        f'    </div>\n'
        f'  </div>\n'
        f'</section>'
    )


def _localize_tool_workspace_ui(doc: str, lang: str, canonical_fname: str, info: dict) -> str:
    """Safely localize visible tool UI text without modifying JS behavior or touching option-tab text on split-pdf.html."""
    ui = get_ui(lang)
    # 1. Breadcrumbs
    parent_label = ui["pdf_tools"] if info["group"] == "pdf" else ui["img_tools"]
    parent_href = "pdf.html" if info["group"] == "pdf" else "img.html"
    doc = _translate_breadcrumbs(doc, lang, [(ui["home"], "index.html"), (parent_label, parent_href), (info["name"], None)])

    # 2. Uploader view (#uploaderView): H1, subtitle H2, select button span, drop text, sample button
    def _sub_uploader(m: re.Match) -> str:
        blk = m.group(0)
        blk = re.sub(r'(<h1\b[^>]*>)[\s\S]*?(</h1>)', rf'\g<1>{esc(info["name"])}\g<2>', blk, count=1)
        blk = re.sub(r'(<h2\b[^>]*class="tool__header__subtitle"[^>]*>)[\s\S]*?(</h2>)', rf'\g<1>{esc(info["card_desc"])}\g<2>', blk, count=1)
        sel_txt = ui["sel_pdf"] if info["group"] == "pdf" else ui["sel_img"]
        drop_txt = ui["drop_pdf"] if info["group"] == "pdf" else ui["drop_img"]
        samp_txt = ui["try_pdf"] if info["group"] == "pdf" else ui["try_img"]
        blk = re.sub(r'(<button\b[^>]*id="selectBtn"[^>]*>[\s\S]*?<span>)[\s\S]*?(</span>)', rf'\g<1>{esc(sel_txt)}\g<2>', blk, count=1)
        blk = re.sub(r'(<div\b[^>]*class="uploader__droptxt"[^>]*>)[\s\S]*?(</div>)', rf'\g<1>{esc(drop_txt)}\g<2>', blk, count=1)
        blk = re.sub(r'(<button\b[^>]*id="trySampleBtn"[^>]*>)[\s\S]*?(</button>)', rf'\g<1>{esc(samp_txt)}\g<2>', blk, count=1)
        return blk

    doc = re.sub(r'<div id="uploaderView"[\s\S]*?(?=\n\s*<!-- State 2|<div id="workspaceView")', _sub_uploader, doc, count=1)

    # 3. Safe workspace UI chrome (Change PDF / Add more / Sidebar header / Primary process button)
    chg_txt = ui["change_pdf"] if info["group"] == "pdf" else ui["change_img"]
    doc = re.sub(
        r'(<button\b[^>]*id="changeImgBtn"[^>]*>)[\s\S]*?(</button>)',
        rf'\g<1>{esc(chg_txt)}\g<2>',
        doc,
        count=1,
    )
    doc = re.sub(
        r'(<button\b[^>]*id="addMorePdfsBtn"[^>]*>)[\s\S]*?(</button>)',
        rf'\g<1>{esc(ui["add_more"])}\g<2>',
        doc,
        count=1,
    )
    doc = re.sub(
        r'(<div class="sidebar-header">\s*<h2>)[\s\S]*?(</h2>)',
        rf'\g<1>{esc(info["name"])}\g<2>',
        doc,
        count=1,
    )
    doc = re.sub(
        r'(<button\b[^>]*id="processTaskBtn"[^>]*>\s*<span>)[\s\S]*?(</span>)',
        rf'\g<1>{esc(info["name"])}\g<2>',
        doc,
        count=1,
    )

    # 4. Translate common sidebar labels safely EXCEPT split-pdf.html where inline JS checks tab.textContent.includes('Extract All')
    if canonical_fname != "split-pdf.html":
        safe_label_swaps = [
            (">Compression Level<", f">{esc(ui['opt_comp_lvl'])}<"),
            (">Resize Mode<", f">{esc(ui['opt_resize_mode'])}<"),
            (">By Pixels<", f">{esc(ui['opt_by_px'])}<"),
            (">By Percentage<", f">{esc(ui['opt_by_pct'])}<"),
            (">Width (px)<", f">{esc(ui['opt_w'])}<"),
            (">Height (px)<", f">{esc(ui['opt_h'])}<"),
            (">Output Format<", f">{esc(ui['opt_fmt'])}<"),
            (">Quality<", f">{esc(ui['opt_qual'])}<"),
            (">Page Orientation<", f">{esc(ui['opt_orient'])}<"),
            (">Portrait<", f">{esc(ui['opt_port'])}<"),
            (">Landscape<", f">{esc(ui['opt_land'])}<"),
            (">Page Size<", f">{esc(ui['opt_psize'])}<"),
            (">Opacity<", f">{esc(ui['opt_opacity'])}<"),
            (">Clear All<", f">{esc(ui['opt_clear'])}<"),
        ]
        for old_s, new_s in safe_label_swaps:
            doc = doc.replace(old_s, new_s)

    # 5. Processing modal & Success screen
    doc = re.sub(r'(<h3\b[^>]*id="processingTitle"[^>]*>)[\s\S]*?(</h3>)', rf'\g<1>{esc(ui["processing"])}\g<2>', doc, count=1)
    wait_txt = ui["wait_local"] if TOOL_META[canonical_fname]["mode"] == "browser" else ui["wait_server"]
    doc = re.sub(r'(<p\b[^>]*id="processingSubtitle"[^>]*>)[\s\S]*?(</p>)', rf'\g<1>{esc(wait_txt)}\g<2>', doc, count=1)
    doc = re.sub(
        r'(<a\b[^>]*id="downloadResultBtn"[^>]*>(?:\s*<svg[\s\S]*?</svg>\s*)?)[\s\S]*?(</a>)',
        rf'\g<1>{esc(ui["download_res"])}\g<2>',
        doc,
        count=1,
    )
    doc = re.sub(
        r'(<button\b[^>]*id="restartBtn"[^>]*>)[\s\S]*?(</button>)',
        rf'\g<1>{esc(ui["process_another"])}\g<2>',
        doc,
        count=1,
    )
    doc = doc.replace(">Original Size<", f">{esc(ui['orig_size'])}<")
    doc = doc.replace(">Compressed<", f">{esc(ui['comp_size'])}<")
    doc = doc.replace(">Saved<", f">{esc(ui['saved'])}<")

    # 6. Replace <section class="seo-tool-section">...</section> cleanly with full native localized SEO content
    seo_sec = _build_localized_tool_seo_section(lang, canonical_fname, info)
    doc = re.sub(r'<section class="seo-tool-section"[\s\S]*?</section>', seo_sec, doc, count=1)
    return doc


def _localize_portal_body(doc: str, lang: str, canonical_fname: str) -> str:
    ui = get_ui(lang)
    key = canonical_fname.replace(".html", "")
    pinfo = get_portal_info(lang, key)
    if key in ("index", "pdf", "img"):
        if key == "pdf":
            doc = _translate_breadcrumbs(doc, lang, [(ui["home"], "index.html"), (ui["pdf_tools"], None)])
        elif key == "img":
            doc = _translate_breadcrumbs(doc, lang, [(ui["home"], "index.html"), (ui["img_tools"], None)])

        doc = re.sub(r'(<h1\b[^>]*class="hero__title"[^>]*>)[\s\S]*?(</h1>)', rf'\g<1>{esc(pinfo["h1"])}\g<2>', doc, count=1)
        doc = re.sub(r'(<p\b[^>]*class="hero__subtitle"[^>]*>)[\s\S]*?(</p>)', rf'\g<1>{esc(pinfo["sub"])}\g<2>', doc, count=1)
        # Filter bar pills
        filter_swaps = [
            (">All Tools (40)<", f">{esc(ui['cat_all'])}<"),
            (">All (40)<", f">{esc(ui['cat_all'])}<"),
            (">PDF Tools (27)<", f">{esc(ui['cat_pdf'])}<"),
            (">PDF (27)<", f">{esc(ui['cat_pdf'])}<"),
            (">Image Tools (13)<", f">{esc(ui['cat_img'])}<"),
            (">Image (13)<", f">{esc(ui['cat_img'])}<"),
            (">Organize<", f">{esc(ui['cat_org'])}<"),
            (">Optimize<", f">{esc(ui['cat_opt'])}<"),
            (">Convert<", f">{esc(ui['cat_conv'])}<"),
            (">Edit &amp; Effects<", f">{esc(ui['cat_edit'])}<"),
            (">Security<", f">{esc(ui['cat_sec'])}<"),
        ]
        for a, b in filter_swaps:
            doc = doc.replace(a, b)
        doc = _localize_portal_cards(doc, lang)
        doc = re.sub(
            r'(<h2\b[^>]*class="seo-section-heading"[^>]*>)[\s\S]*?(</h2>)',
            rf'\g<1>{esc(pinfo.get("sec_h2", pinfo["h1"]))}\g<2>',
            doc,
            count=1,
        )
        # Localize .seo-portal-section if present
        sec_lead = pinfo.get("sec_lead") or pinfo["sub"]
        sec_h2 = pinfo.get("sec_h2") or pinfo["h1"]
        doc = re.sub(
            r'(<section class="seo-portal-section">\s*<h2>)[\s\S]*?(</h2>\s*<p class="seo-portal-section__lead">)[\s\S]*?(</p>)',
            rf'\g<1>{esc(sec_h2)}\g<2>{esc(sec_lead)}\g<3>',
            doc,
            count=1,
        )
    elif key == "guides":
        doc = _translate_breadcrumbs(doc, lang, [(ui["home"], "index.html"), (ui["guides"], None)])
        doc = re.sub(r'(<h1\b[^>]*>)[\s\S]*?(</h1>)', rf'\g<1>{esc(pinfo["h1"])}\g<2>', doc, count=1)
        doc = re.sub(r'(<p class="seo-portal-section__lead">)[\s\S]*?(</p>)', rf'\g<1>{esc(pinfo["sub"])}\g<2>', doc, count=1)
        guides = get_guides_info(lang)
        ptools = ALL_PACKS[lang]["tools"]
        cards_html = []
        for g in guides:
            badges = " ".join(f'<span class="seo-format-badge">{esc(ptools[r][0])}</span>' for r in g["related_tools"] if r in ptools)
            cards_html.append(
                f'<a class="seo-related-card" href="{esc(g["slug"])}" style="padding:22px;">'
                f'<span class="seo-related-card__title" style="font-size:17px; margin-bottom:8px;">{esc(g["h1"])}</span>'
                f'<span class="seo-related-card__desc" style="font-size:14px; margin-bottom:12px;">{esc(g["summary"])}</span>'
                f'<div class="seo-format-badges">{badges}</div></a>'
            )
        doc = re.sub(
            r'(<div class="seo-tool-grid-2">)[\s\S]*?(</div>\s*</section>)',
            rf'\g<1>{"".join(cards_html)}\g<2>',
            doc,
            count=1,
        )
    elif key in ("about", "contact"):
        doc = _translate_breadcrumbs(doc, lang, [(ui["home"], "index.html"), (pinfo["h1"], None)])
        doc = re.sub(r'(<h1\b[^>]*>)[\s\S]*?(</h1>)', rf'\g<1>{esc(pinfo["h1"])}\g<2>', doc, count=1)
    return doc


def _localize_guide_article(doc: str, lang: str, canonical_fname: str) -> str:
    ui = get_ui(lang)
    guides = get_guides_info(lang)
    g = next((x for x in guides if x["slug"] == canonical_fname), None)
    if not g:
        return doc
    ptools = ALL_PACKS[lang]["tools"]
    doc = _translate_breadcrumbs(doc, lang, [(ui["home"], "index.html"), (ui["guides"], "guides.html"), (g["h1"], None)])

    primary_tool = g["related_tools"][0]
    primary_name = ptools[primary_tool][0] if primary_tool in ptools else primary_tool
    sample_tinfo = get_tool_info(lang, primary_tool)
    open_cta = sample_tinfo["open_tool"].format(name=primary_name)
    back_cta = sample_tinfo["back_guides"]

    sec_html = "".join(f"<h2>{esc(sh)}</h2>\n<p>{esc(sp)}</p>\n" for sh, sp in g["sections"])
    rel_cards = "".join(
        f'<a class="seo-related-card" href="{esc(rf)}"><span class="seo-related-card__title">{esc(ptools[rf][0])}</span>'
        f'<span class="seo-related-card__desc">{esc(ptools[rf][1])}</span></a>'
        for rf in g["related_tools"] if rf in ptools
    )
    article_inner = (
        f'<div class="seo-article-card">\n'
        f'  <h1>{esc(g["h1"])}</h1>\n'
        f'  <div class="seo-article-meta">Yashraj Images &bull; {esc(ui["guides"])}</div>\n'
        f'  <p>{esc(g["summary"])}</p>\n'
        f'  <a class="seo-article-cta" href="{esc(primary_tool)}">{esc(open_cta)}</a>\n'
        f'  {sec_html}'
        f'  <h2>{esc(ui["h_related"])}</h2>\n'
        f'  <div class="seo-related-grid">{rel_cards}</div>\n'
        f'  <p style="margin-top:24px;"><a href="guides.html" style="color:#4a7aab; font-weight:600; text-decoration:none;">{esc(back_cta)}</a></p>\n'
        f'</div>'
    )
    doc = re.sub(r'<div class="seo-article-card">[\s\S]*?(?=\s*</article>)', article_inner, doc, count=1)
    return doc


def render_localized_html(raw_fname: str, lang: str, base_url: str) -> Optional[str]:
    canonical_fname = resolve_canonical_fname(raw_fname)
    file_path = BASE_DIR / (raw_fname.strip("/") or "index.html")
    if not file_path.is_file():
        return None
    if lang not in LANG_MAP:
        return None

    base_clean = base_url.rstrip("/")
    cache_key = (raw_fname.strip("/") or "index.html", lang, base_clean)
    if cache_key in _HTML_CACHE:
        return _HTML_CACHE[cache_key]

    raw = file_path.read_text(encoding="utf-8")
    is_indexable = (raw_fname.strip("/") or "index.html") == canonical_fname and canonical_fname in INDEXABLE_PAGES

    # Always protect inline tool JS and <style> first
    doc, scripts, styles = _protect_non_seo_scripts_and_styles(raw)

    if lang == "en":
        # Add hreflang alternates to <head> if indexable
        if is_indexable:
            hreflang_block = build_hreflang_links(base_clean, canonical_fname) + "\n"
            doc = doc.replace("</head>", hreflang_block + "</head>", 1)
        doc = _inject_switcher_and_script(doc, "en", canonical_fname)
        final_html = _restore_protected(doc, scripts, styles)
        _HTML_CACHE[cache_key] = final_html
        return final_html

    # Non-English SSR localization
    lang_info = LANG_MAP[lang]
    ui = get_ui(lang)
    abs_url = localized_abs_url(base_clean, lang, canonical_fname)

    if canonical_fname in TOOL_META:
        tinfo = get_tool_info(lang, canonical_fname)
        title, desc, kw = tinfo["title"], tinfo["desc"], tinfo["kw"]
        og_type = "website"
        parent_label = ui["pdf_tools"] if tinfo["group"] == "pdf" else ui["img_tools"]
        parent_href = "pdf.html" if tinfo["group"] == "pdf" else "img.html"
        jsonld_obj = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "SoftwareApplication",
                    "name": f'{tinfo["name"]} - Yashraj Images',
                    "applicationCategory": "UtilitiesApplication",
                    "operatingSystem": "Any",
                    "inLanguage": lang_info["hreflang"],
                    "url": abs_url,
                    "description": desc,
                    "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
                },
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": ui["home"], "item": localized_abs_url(base_clean, lang, "index.html")},
                        {"@type": "ListItem", "position": 2, "name": parent_label, "item": localized_abs_url(base_clean, lang, parent_href)},
                        {"@type": "ListItem", "position": 3, "name": tinfo["name"]},
                    ],
                },
                {
                    "@type": "FAQPage",
                    "inLanguage": lang_info["hreflang"],
                    "mainEntity": [
                        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                        for q, a in tinfo["faqs"]
                    ],
                },
            ],
        }
        doc = _update_head_localized(doc, lang, canonical_fname, base_clean, title, desc, kw, og_type, is_indexable, jsonld_obj)
        doc = _translate_header_and_nav(doc, lang)
        doc = _localize_tool_workspace_ui(doc, lang, canonical_fname, tinfo)
        doc = _translate_footer(doc, lang)

    elif canonical_fname in PORTAL_FILES:
        key = canonical_fname.replace(".html", "")
        pinfo = get_portal_info(lang, key)
        title, desc, kw = pinfo["title"], pinfo["desc"], pinfo["kw"]
        jsonld_obj = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebSite" if key == "index" else "CollectionPage",
                    "name": title,
                    "inLanguage": lang_info["hreflang"],
                    "url": abs_url,
                    "description": desc,
                }
            ],
        }
        doc = _update_head_localized(doc, lang, canonical_fname, base_clean, title, desc, kw, "website", is_indexable, jsonld_obj)
        doc = _translate_header_and_nav(doc, lang)
        doc = _localize_portal_body(doc, lang, canonical_fname)
        doc = _translate_footer(doc, lang)

    elif canonical_fname in GUIDE_SLUGS:
        guides = get_guides_info(lang)
        g = next(x for x in guides if x["slug"] == canonical_fname)
        title, desc = g["title"], g["desc"]
        kw = f'{g["h1"]}, Yashraj Images'
        jsonld_obj = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "Article",
                    "headline": g["h1"],
                    "description": desc,
                    "inLanguage": lang_info["hreflang"],
                    "url": abs_url,
                    "image": f"{base_clean}/assets/img/og-yashraj.png",
                    "publisher": {"@type": "Organization", "name": "Yashraj Images"},
                },
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": ui["home"], "item": localized_abs_url(base_clean, lang, "index.html")},
                        {"@type": "ListItem", "position": 2, "name": ui["guides"], "item": localized_abs_url(base_clean, lang, "guides.html")},
                        {"@type": "ListItem", "position": 3, "name": g["h1"]},
                    ],
                },
            ],
        }
        doc = _update_head_localized(doc, lang, canonical_fname, base_clean, title, desc, kw, "article", is_indexable, jsonld_obj)
        doc = _translate_header_and_nav(doc, lang)
        doc = _localize_guide_article(doc, lang, canonical_fname)
        doc = _translate_footer(doc, lang)

    doc = _inject_switcher_and_script(doc, lang, canonical_fname)
    final_html = _restore_protected(doc, scripts, styles)
    _HTML_CACHE[cache_key] = final_html
    return final_html


def render_sitemap_index(base_url: str) -> str:
    base_clean = base_url.rstrip("/")
    entries = []
    for item in LANGUAGES:
        lc = item["code"]
        entries.append(f"  <sitemap>\n    <loc>{esc(base_clean)}/sitemaps/sitemap-{esc(lc)}.xml</loc>\n  </sitemap>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(entries)
        + "\n</sitemapindex>\n"
    )


def render_lang_sitemap(lang: str, base_url: str) -> Optional[str]:
    if lang not in LANG_MAP:
        return None
    base_clean = base_url.rstrip("/")
    url_blocks = []
    for cname in INDEXABLE_PAGES:
        loc = localized_abs_url(base_clean, lang, cname)
        prio = "1.0" if cname == "index.html" else ("0.9" if cname in ("pdf.html", "img.html") else "0.8")
        alternates = [
            f'    <xhtml:link rel="alternate" hreflang="x-default" href="{esc(localized_abs_url(base_clean, "en", cname))}"/>'
        ]
        for item in LANGUAGES:
            alternates.append(
                f'    <xhtml:link rel="alternate" hreflang="{esc(item["hreflang"])}" href="{esc(localized_abs_url(base_clean, item["code"], cname))}"/>'
            )
        url_blocks.append(
            "  <url>\n"
            f"    <loc>{esc(loc)}</loc>\n"
            + "\n".join(alternates)
            + f"\n    <changefreq>weekly</changefreq>\n    <priority>{prio}</priority>\n  </url>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(url_blocks)
        + "\n</urlset>\n"
    )
