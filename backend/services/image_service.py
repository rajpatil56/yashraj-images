import io
import json
import math
from collections import deque
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from backend.config import MAX_FILE_SIZE_BYTES
from backend.utils.exceptions import FileTooLargeError, ValidationError


FONT_MAP = {
    "sans": "/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf",
    "sans-regular": "/usr/share/fonts/opentype/urw-base35/NimbusSans-Regular.otf",
    "serif": "/usr/share/fonts/opentype/urw-base35/NimbusRoman-Bold.otf",
    "mono": "/usr/share/fonts/opentype/urw-base35/NimbusMonoPS-Bold.otf",
    "script": "/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf",
}


def _load_font(family: str, size: int) -> ImageFont.FreeTypeFont:
    size = max(8, int(size))
    path = FONT_MAP.get(family, FONT_MAP["sans"])
    if Path(path).exists():
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            pass
    for fallback in FONT_MAP.values():
        if Path(fallback).exists():
            try:
                return ImageFont.truetype(fallback, size=size)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _parse_hex_color(hex_str: str, default: Tuple[int, int, int] = (255, 255, 255)) -> Tuple[int, int, int]:
    if not hex_str:
        return default
    s = hex_str.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        return default
    try:
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    except ValueError:
        return default


def _open_pillow_image(file_bytes: bytes) -> Image.Image:
    if not file_bytes:
        raise ValidationError("Uploaded image file is empty.")
    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise FileTooLargeError("Uploaded image exceeds maximum permitted size (100 MB).")
    try:
        img = Image.open(io.BytesIO(file_bytes))
        img = ImageOps.exif_transpose(img)
        img.load()
        return img
    except Exception as exc:
        raise ValidationError("Could not decode uploaded image.", details=str(exc))


def _normalize_format(fmt: str, original_pil_format: Optional[str] = None) -> Tuple[str, str, str]:
    raw = (fmt or "png").strip().lower()
    if raw == "auto" or raw == "same":
        orig = (original_pil_format or "png").lower()
        raw = orig if orig in {"png", "jpeg", "jpg", "webp", "gif", "tiff"} else "png"
    aliases = {
        "image/png": "png",
        "png": "png",
        "image/webp": "webp",
        "webp": "webp",
        "image/gif": "gif",
        "gif": "gif",
        "image/tiff": "tiff",
        "tiff": "tiff",
        "tif": "tiff",
        "image/jpeg": "jpeg",
        "image/jpg": "jpeg",
        "jpeg": "jpeg",
        "jpg": "jpeg",
    }
    norm = aliases.get(raw)
    if not norm:
        raise ValidationError(f"Unsupported output format: '{fmt}'.")
    meta = {
        "png": ("PNG", "image/png", "png"),
        "webp": ("WEBP", "image/webp", "webp"),
        "gif": ("GIF", "image/gif", "gif"),
        "tiff": ("TIFF", "image/tiff", "tiff"),
        "jpeg": ("JPEG", "image/jpeg", "jpg"),
    }
    return meta[norm]


def _encode_pillow_image(img: Image.Image, target_fmt: str, quality: int = 92) -> Tuple[bytes, str, str]:
    pil_fmt, mime, ext = _normalize_format(target_fmt, img.format)
    q = max(1, min(100, int(quality)))
    buf = io.BytesIO()

    if pil_fmt == "JPEG":
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[3])
            out_img = bg
        else:
            out_img = img.convert("RGB")
        out_img.save(buf, format="JPEG", quality=q, optimize=True)
    elif pil_fmt == "WEBP":
        out_img = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
        out_img.save(buf, format="WEBP", quality=q, method=4)
    elif pil_fmt == "GIF":
        rgba = img.convert("RGBA")
        alpha = np.array(rgba.split()[3])
        has_transp = bool(np.any(alpha < 128))
        rgb = rgba.convert("RGB")
        pal = rgb.quantize(colors=255 if has_transp else 256, method=Image.Quantize.MEDIANCUT)
        if has_transp:
            mask = Image.fromarray((alpha < 128).astype(np.uint8) * 255)
            pal.paste(255, mask=mask)
            pal.save(buf, format="GIF", transparency=255, disposal=2, optimize=True)
        else:
            pal.save(buf, format="GIF", optimize=True)
    elif pil_fmt == "TIFF":
        out_img = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
        out_img.save(buf, format="TIFF", compression="tiff_deflate")
    else:
        out_img = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
        out_img.save(buf, format="PNG", optimize=True)

    return buf.getvalue(), mime, ext


def _stem(filename: str) -> str:
    return Path(filename or "image").stem or "image"


# ---------------------------------------------------------------------------
# 1. Convert from JPG (supports PNG, GIF, TIFF, WEBP)
# ---------------------------------------------------------------------------
def convert_from_jpg(
    file_bytes: bytes,
    filename: str,
    target_format: str = "png",
    quality: int = 92,
) -> dict:
    img = _open_pillow_image(file_bytes)
    out_bytes, mime, ext = _encode_pillow_image(img, target_format, quality)
    out_name = f"{_stem(filename)}.{ext}"
    return {
        "bytes": out_bytes,
        "mime": mime,
        "filename": out_name,
        "width": img.width,
        "height": img.height,
        "original_size": len(file_bytes),
        "output_size": len(out_bytes),
        "format": ext.upper(),
    }


# ---------------------------------------------------------------------------
# 2. Photo Editor (brightness, contrast, saturation, blur, filters, frames, stickers)
# ---------------------------------------------------------------------------
def _apply_preset_filter(rgb_img: Image.Image, preset: str) -> Image.Image:
    p = (preset or "normal").strip().lower()
    if p in ("", "normal", "none"):
        return rgb_img
    if p in ("bw", "grayscale", "b & w"):
        return ImageOps.grayscale(rgb_img).convert("RGB")
    if p == "invert":
        return ImageOps.invert(rgb_img)

    arr = np.asarray(rgb_img, dtype=np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    if p == "sepia":
        nr = 0.393 * r + 0.769 * g + 0.189 * b
        ng = 0.349 * r + 0.686 * g + 0.168 * b
        nb = 0.272 * r + 0.534 * g + 0.131 * b
        arr = np.stack([nr, ng, nb], axis=-1)
    elif p == "vintage":
        nr = (0.393 * r + 0.769 * g + 0.189 * b) * 0.65 + r * 0.35 + 10.0
        ng = (0.349 * r + 0.686 * g + 0.168 * b) * 0.65 + g * 0.35 + 5.0
        nb = (0.272 * r + 0.534 * g + 0.131 * b) * 0.65 + b * 0.35 - 5.0
        arr = np.stack([nr, ng, nb], axis=-1)
        arr = (arr - 128.0) * 0.92 + 128.0
    elif p == "warm":
        arr = np.stack([r * 1.12 + 6.0, g * 1.03, b * 0.88], axis=-1)
    elif p == "cool":
        arr = np.stack([r * 0.90, g * 1.02, b * 1.14 + 6.0], axis=-1)
    elif p == "vibrant":
        img_vib = ImageEnhance.Color(rgb_img).enhance(1.45)
        img_vib = ImageEnhance.Contrast(img_vib).enhance(1.08)
        return img_vib

    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def _apply_frame(img: Image.Image, style: str, color_hex: str, border_px: int) -> Image.Image:
    s = (style or "none").strip().lower()
    if s in ("", "none"):
        return img

    bw = max(6, min(240, int(border_px)))
    rgb_color = _parse_hex_color(color_hex, (255, 255, 255))
    rgba = img.convert("RGBA")
    w, h = rgba.size

    if s == "classic":
        framed = Image.new("RGBA", (w + 2 * bw, h + 2 * bw), rgb_color + (255,))
        framed.paste(rgba, (bw, bw), rgba)
        return framed

    if s == "polaroid":
        bottom_bw = bw * 3
        framed = Image.new("RGBA", (w + 2 * bw, h + bw + bottom_bw), rgb_color + (255,))
        draw = ImageDraw.Draw(framed)
        draw.rectangle([bw - 1, bw - 1, bw + w, bw + h], outline=(210, 214, 220, 255), width=1)
        framed.paste(rgba, (bw, bw), rgba)
        return framed

    if s == "dark":
        framed = Image.new("RGBA", (w + 2 * bw, h + 2 * bw), (22, 27, 34, 255))
        draw = ImageDraw.Draw(framed)
        pad = max(2, bw // 3)
        draw.rectangle([pad, pad, w + 2 * bw - 1 - pad, h + 2 * bw - 1 - pad], outline=(148, 163, 184, 255), width=2)
        framed.paste(rgba, (bw, bw), rgba)
        return framed

    if s == "accent":
        accent_col = rgb_color if rgb_color != (255, 255, 255) else (229, 62, 62)
        inner = max(3, bw // 4)
        framed = Image.new("RGBA", (w + 2 * bw, h + 2 * bw), accent_col + (255,))
        draw = ImageDraw.Draw(framed)
        draw.rectangle(
            [bw - inner, bw - inner, bw + w + inner - 1, bw + h + inner - 1],
            fill=(255, 255, 255, 255),
        )
        framed.paste(rgba, (bw, bw), rgba)
        return framed

    return rgba


def _draw_vector_sticker(kind: str, px_size: int, color_hex: str) -> Image.Image:
    ss = 3
    s = max(24, int(px_size)) * ss
    layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx, cy = s / 2.0, s / 2.0
    r = s * 0.40
    k = (kind or "star").strip().lower()
    col = _parse_hex_color(color_hex, (250, 204, 21))

    if k == "star":
        if not color_hex:
            col = (250, 204, 21)
        pts = []
        for i in range(10):
            ang = math.radians(-90 + i * 36)
            rad = r if i % 2 == 0 else r * 0.44
            pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
        draw.polygon(pts, fill=col + (255,), outline=(180, 120, 0, 255))
    elif k == "heart":
        col = _parse_hex_color(color_hex, (239, 68, 68)) if color_hex else (239, 68, 68)
        pts = []
        for deg in range(0, 360, 5):
            t = math.radians(deg)
            hx = 16 * (math.sin(t) ** 3)
            hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + (hx / 17.0) * r, cy + (hy / 17.0) * r))
        draw.polygon(pts, fill=col + (255,), outline=(153, 27, 27, 255))
    elif k == "sparkle":
        col = _parse_hex_color(color_hex, (56, 189, 248)) if color_hex else (56, 189, 248)
        pts = [
            (cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
            (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
            (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
            (cx - r, cy), (cx - r * 0.28, cy - r * 0.28),
        ]
        draw.polygon(pts, fill=col + (255,), outline=(14, 116, 144, 255))
    elif k == "crown":
        col = _parse_hex_color(color_hex, (245, 158, 11)) if color_hex else (245, 158, 11)
        pts = [
            (cx - r * 0.9, cy + r * 0.55),
            (cx - r * 0.95, cy - r * 0.35),
            (cx - r * 0.4, cy + r * 0.05),
            (cx, cy - r * 0.7),
            (cx + r * 0.4, cy + r * 0.05),
            (cx + r * 0.95, cy - r * 0.35),
            (cx + r * 0.9, cy + r * 0.55),
        ]
        draw.polygon(pts, fill=col + (255,), outline=(146, 64, 14, 255))
    elif k == "smile":
        col = _parse_hex_color(color_hex, (250, 204, 21)) if color_hex else (250, 204, 21)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (255,), outline=(161, 98, 7, 255), width=max(2, int(r * 0.08)))
        ew, eh = r * 0.14, r * 0.18
        draw.ellipse([cx - r * 0.38 - ew, cy - r * 0.22 - eh, cx - r * 0.38 + ew, cy - r * 0.22 + eh], fill=(30, 41, 59, 255))
        draw.ellipse([cx + r * 0.38 - ew, cy - r * 0.22 - eh, cx + r * 0.38 + ew, cy - r * 0.22 + eh], fill=(30, 41, 59, 255))
        draw.arc([cx - r * 0.52, cy - r * 0.2, cx + r * 0.52, cy + r * 0.55], start=15, end=165, fill=(30, 41, 59, 255), width=max(3, int(r * 0.1)))
    elif k == "check":
        col = _parse_hex_color(color_hex, (34, 197, 94)) if color_hex else (34, 197, 94)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (255,), outline=(21, 128, 61, 255), width=max(2, int(r * 0.08)))
        draw.line(
            [(cx - r * 0.42, cy + r * 0.02), (cx - r * 0.12, cy + r * 0.35), (cx + r * 0.46, cy - r * 0.32)],
            fill=(255, 255, 255, 255),
            width=max(4, int(r * 0.18)),
            joint="curve",
        )
    elif k == "fire":
        col = _parse_hex_color(color_hex, (249, 115, 22)) if color_hex else (249, 115, 22)
        outer = [
            (cx, cy - r), (cx + r * 0.48, cy - r * 0.25), (cx + r * 0.72, cy + r * 0.25),
            (cx + r * 0.45, cy + r * 0.85), (cx, cy + r * 0.95), (cx - r * 0.45, cy + r * 0.85),
            (cx - r * 0.72, cy + r * 0.25), (cx - r * 0.45, cy - r * 0.35),
        ]
        draw.polygon(outer, fill=col + (255,), outline=(194, 65, 12, 255))
        inner = [
            (cx, cy - r * 0.2), (cx + r * 0.3, cy + r * 0.35),
            (cx, cy + r * 0.8), (cx - r * 0.3, cy + r * 0.35),
        ]
        draw.polygon(inner, fill=(253, 224, 71, 255))
    else:
        badge_text = (kind or "TOP")[:8].upper()
        font = _load_font("sans", int(s * 0.26))
        draw.rounded_rectangle([cx - r, cy - r * 0.55, cx + r, cy + r * 0.55], radius=int(r * 0.25), fill=(229, 62, 62, 255), outline=(255, 255, 255, 255), width=max(2, int(r * 0.08)))
        draw.text((cx, cy), badge_text, font=font, fill=(255, 255, 255, 255), anchor="mm")

    target = max(16, int(px_size))
    return layer.resize((target, target), Image.Resampling.LANCZOS)


def edit_photo(
    file_bytes: bytes,
    filename: str,
    brightness: float = 100.0,
    contrast: float = 100.0,
    saturation: float = 100.0,
    preset_filter: str = "normal",
    blur: float = 0.0,
    frame_style: str = "none",
    frame_color: str = "#ffffff",
    frame_width: int = 28,
    stickers_json: str = "[]",
    sticker_bytes: Optional[bytes] = None,
    sticker_x: float = 0.5,
    sticker_y: float = 0.5,
    sticker_scale: float = 25.0,
    output_format: str = "png",
    quality: int = 92,
) -> dict:
    base = _open_pillow_image(file_bytes)
    orig_format = base.format
    has_alpha = base.mode in ("RGBA", "LA")
    alpha_band = base.convert("RGBA").split()[3] if has_alpha else None
    rgb = base.convert("RGB")

    # Brightness, Contrast, Saturation (100 = 1.0)
    b_val = max(0.0, min(3.0, float(brightness) / 100.0))
    c_val = max(0.0, min(3.0, float(contrast) / 100.0))
    s_val = max(0.0, min(3.0, float(saturation) / 100.0))
    if abs(b_val - 1.0) > 1e-3:
        rgb = ImageEnhance.Brightness(rgb).enhance(b_val)
    if abs(c_val - 1.0) > 1e-3:
        rgb = ImageEnhance.Contrast(rgb).enhance(c_val)
    if abs(s_val - 1.0) > 1e-3:
        rgb = ImageEnhance.Color(rgb).enhance(s_val)

    rgb = _apply_preset_filter(rgb, preset_filter)

    blur_r = max(0.0, min(20.0, float(blur)))
    if blur_r > 0:
        rgb = rgb.filter(ImageFilter.GaussianBlur(radius=blur_r))

    working = rgb.convert("RGBA")
    if alpha_band is not None:
        working.putalpha(alpha_band)

    # Render stickers on top of photo before framing
    try:
        stickers = json.loads(stickers_json or "[]")
    except Exception:
        stickers = []

    if isinstance(stickers, list):
        min_dim = min(working.width, working.height)
        for item in stickers[:24]:
            if not isinstance(item, dict):
                continue
            xr = max(0.0, min(1.0, float(item.get("xRatio", 0.5))))
            yr = max(0.0, min(1.0, float(item.get("yRatio", 0.5))))
            sr = max(0.04, min(0.8, float(item.get("sizeRatio", 0.16))))
            rot = float(item.get("rotation", 0.0))
            kind = str(item.get("kind", "star"))
            col = str(item.get("color", ""))
            st_img = _draw_vector_sticker(kind, int(min_dim * sr), col)
            if abs(rot) > 0.1:
                st_img = st_img.rotate(-rot, expand=True, resample=Image.Resampling.BICUBIC)
            px = int(round(xr * working.width - st_img.width / 2.0))
            py = int(round(yr * working.height - st_img.height / 2.0))
            working.alpha_composite(st_img, (px, py))

    # Optional uploaded custom sticker image
    if sticker_bytes:
        try:
            ov = _open_pillow_image(sticker_bytes).convert("RGBA")
            sc = max(5.0, min(90.0, float(sticker_scale))) / 100.0
            target_w = max(16, int(round(working.width * sc)))
            ratio = ov.height / max(1, ov.width)
            target_h = max(16, int(round(target_w * ratio)))
            ov = ov.resize((target_w, target_h), Image.Resampling.LANCZOS)
            px = int(round(max(0.0, min(1.0, float(sticker_x))) * working.width - ov.width / 2.0))
            py = int(round(max(0.0, min(1.0, float(sticker_y))) * working.height - ov.height / 2.0))
            working.alpha_composite(ov, (px, py))
        except Exception as exc:
            raise ValidationError("Invalid custom sticker image.", details=str(exc))

    # Apply frame last
    working = _apply_frame(working, frame_style, frame_color, frame_width)

    out_bytes, mime, ext = _encode_pillow_image(working, output_format or orig_format or "png", quality)
    return {
        "bytes": out_bytes,
        "mime": mime,
        "filename": f"edited_{_stem(filename)}.{ext}",
        "width": working.width,
        "height": working.height,
        "original_size": len(file_bytes),
        "output_size": len(out_bytes),
        "format": ext.upper(),
    }


# ---------------------------------------------------------------------------
# 3. Upscale Image (2x / 4x super-resolution & edge sharpening)
# ---------------------------------------------------------------------------
def upscale_image(
    file_bytes: bytes,
    filename: str,
    scale: int = 2,
    sharpen: str = "medium",
    output_format: str = "png",
    quality: int = 94,
) -> dict:
    sc = 4 if int(scale) >= 4 else 2
    pil_orig = _open_pillow_image(file_bytes)
    orig_w, orig_h = pil_orig.size

    # Cap max output dimension to protect server memory while honoring scale
    max_dim = 8192
    target_w = orig_w * sc
    target_h = orig_h * sc
    if max(target_w, target_h) > max_dim:
        cap_ratio = max_dim / float(max(target_w, target_h))
        target_w = max(orig_w, int(round(target_w * cap_ratio)))
        target_h = max(orig_h, int(round(target_h * cap_ratio)))

    rgba = pil_orig.convert("RGBA") if pil_orig.mode in ("RGBA", "LA", "P") else pil_orig.convert("RGB")
    arr = np.array(rgba)

    if sc == 4:
        mid_w = max(1, (orig_w + target_w) // 2)
        mid_h = max(1, (orig_h + target_h) // 2)
        stage1 = cv2.resize(arr, (mid_w, mid_h), interpolation=cv2.INTER_LANCZOS4)
        up = cv2.resize(stage1, (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)
    else:
        up = cv2.resize(arr, (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)

    sharp_amt = {"low": 0.15, "medium": 0.32, "high": 0.55}.get((sharpen or "medium").lower(), 0.32)
    if sharp_amt > 0:
        if up.shape[2] == 4:
            rgb_part = up[:, :, :3]
            alpha_part = up[:, :, 3:4]
        else:
            rgb_part = up
            alpha_part = None

        blurred = cv2.GaussianBlur(rgb_part, (0, 0), sigmaX=1.15)
        crisp = cv2.addWeighted(rgb_part, 1.0 + sharp_amt, blurred, -sharp_amt, 0)
        up = np.concatenate([crisp, alpha_part], axis=2) if alpha_part is not None else crisp

    out_mode = "RGBA" if up.shape[2] == 4 else "RGB"
    out_img = Image.fromarray(up, mode=out_mode)
    out_bytes, mime, ext = _encode_pillow_image(out_img, output_format or "png", quality)
    return {
        "bytes": out_bytes,
        "mime": mime,
        "filename": f"upscaled_{sc}x_{_stem(filename)}.{ext}",
        "width": out_img.width,
        "height": out_img.height,
        "original_size": len(file_bytes),
        "output_size": len(out_bytes),
        "scale": sc,
    }


# ---------------------------------------------------------------------------
# 4. Remove Background (Auto Edge Detection GrabCut + Flood Fill + Chroma Key)
# ---------------------------------------------------------------------------
def _flood_fill_mask(rgb: np.ndarray, target_rgb: Tuple[int, int, int], tol: int) -> np.ndarray:
    h, w, _ = rgb.shape
    tr, tg, tb = float(target_rgb[0]), float(target_rgb[1]), float(target_rgb[2])
    diff = np.sqrt(
        (rgb[:, :, 0].astype(np.float32) - tr) ** 2
        + (rgb[:, :, 1].astype(np.float32) - tg) ** 2
        + (rgb[:, :, 2].astype(np.float32) - tb) ** 2
    )
    feather = float(tol) + 22.0
    visited = np.zeros((h, w), dtype=np.uint8)
    alpha = np.full((h, w), 255, dtype=np.uint8)
    q = deque()

    def try_seed(y: int, x: int):
        if visited[y, x] == 0 and diff[y, x] <= tol:
            visited[y, x] = 1
            q.append((y, x))

    for x in range(w):
        try_seed(0, x)
        try_seed(h - 1, x)
    for y in range(1, h - 1):
        try_seed(y, 0)
        try_seed(y, w - 1)

    while q:
        cy, cx = q.popleft()
        d = diff[cy, cx]
        if d <= tol:
            alpha[cy, cx] = 0
        elif d <= feather:
            alpha[cy, cx] = int(round(((d - tol) / 22.0) * 255.0))

        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and visited[ny, nx] == 0:
                if diff[ny, nx] <= feather:
                    visited[ny, nx] = 1
                    q.append((ny, nx))

    return alpha


def _auto_edge_remove_bg(rgb: np.ndarray, tol: int = 35) -> np.ndarray:
    h, w, _ = rgb.shape
    # Sample border color median to detect solid/studio backgrounds
    border_pixels = np.concatenate([
        rgb[0, :, :],
        rgb[-1, :, :],
        rgb[:, 0, :],
        rgb[:, -1, :],
    ], axis=0)
    median_bg = np.median(border_pixels, axis=0)
    border_spread = float(np.mean(np.std(border_pixels, axis=0)))

    # Fast path for clean studio / graphic / uniform backgrounds
    if border_spread < 18.0:
        flood_alpha = _flood_fill_mask(
            rgb,
            (int(median_bg[0]), int(median_bg[1]), int(median_bg[2])),
            max(18, min(65, int(tol))),
        )
        fg_frac = float(np.mean(flood_alpha > 128))
        if 0.03 <= fg_frac <= 0.96:
            return cv2.GaussianBlur(flood_alpha, (3, 3), 0)

    # Automated GrabCut + edge saliency on downscaled proxy for speed & precision
    max_side = 700
    scale = min(1.0, max_side / float(max(h, w)))
    sw = max(16, int(round(w * scale)))
    sh = max(16, int(round(h * scale)))
    small_bgr = cv2.cvtColor(cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR)

    # Edge energy to focus bounding rect around main subject
    gray = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 30, 110)
    # Remove 2px border noise from edges
    edges[:2, :] = 0
    edges[-2:, :] = 0
    edges[:, :2] = 0
    edges[:, -2:] = 0

    ys, xs = np.where(edges > 0)
    margin_x = max(2, int(sw * 0.04))
    margin_y = max(2, int(sh * 0.04))
    if len(xs) > 30:
        x1 = max(margin_x, int(np.percentile(xs, 2)) - margin_x)
        y1 = max(margin_y, int(np.percentile(ys, 2)) - margin_y)
        x2 = min(sw - margin_x, int(np.percentile(xs, 98)) + margin_x)
        y2 = min(sh - margin_y, int(np.percentile(ys, 98)) + margin_y)
        if (x2 - x1) < sw * 0.2 or (y2 - y1) < sh * 0.2:
            x1, y1, x2, y2 = margin_x, margin_y, sw - margin_x, sh - margin_y
    else:
        x1, y1, x2, y2 = margin_x, margin_y, sw - margin_x, sh - margin_y

    gc_mask = np.full((sh, sw), cv2.GC_PR_BGD, dtype=np.uint8)
    gc_mask[y1:y2, x1:x2] = cv2.GC_PR_FGD
    # Strong background prior on outermost rim
    rim = max(2, int(min(sw, sh) * 0.025))
    gc_mask[:rim, :] = cv2.GC_BGD
    gc_mask[-rim:, :] = cv2.GC_BGD
    gc_mask[:, :rim] = cv2.GC_BGD
    gc_mask[:, -rim:] = cv2.GC_BGD
    # Probable foreground prior in dilated central edges
    dil = cv2.dilate(edges, np.ones((7, 7), np.uint8), iterations=1)
    cx1, cy1 = max(rim, int(sw * 0.22)), max(rim, int(sh * 0.22))
    cx2, cy2 = min(sw - rim, int(sw * 0.78)), min(sh - rim, int(sh * 0.78))
    core_mask = (dil > 0)
    core_mask[:cy1, :] = False
    core_mask[cy2:, :] = False
    core_mask[:, :cx1] = False
    core_mask[:, cx2:] = False
    gc_mask[core_mask] = cv2.GC_FGD

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(small_bgr, gc_mask, (x1, y1, max(4, x2 - x1), max(4, y2 - y1)), bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_MASK)
        fg_small = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    except Exception:
        fg_small = np.zeros((sh, sw), dtype=np.uint8)

    fg_ratio = float(np.mean(fg_small > 0))
    if fg_ratio < 0.02 or fg_ratio > 0.98:
        # Fallback to border-color flood fill
        return _flood_fill_mask(
            rgb,
            (int(median_bg[0]), int(median_bg[1]), int(median_bg[2])),
            max(25, int(tol)),
        )

    # Clean small islands & feather edge smoothly
    k_morph = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    fg_small = cv2.morphologyEx(fg_small, cv2.MORPH_CLOSE, k_morph, iterations=1)
    fg_small = cv2.morphologyEx(fg_small, cv2.MORPH_OPEN, k_morph, iterations=1)

    alpha_full = cv2.resize(fg_small, (w, h), interpolation=cv2.INTER_LINEAR)
    alpha_full = cv2.GaussianBlur(alpha_full, (5, 5), 0)
    return alpha_full


def _remove_bg_u2net(png_bytes: bytes) -> Image.Image:
    """Run local U2-Net background removal via backgroundremover, falling back cleanly if alpha matting fails."""
    from backgroundremover.bg import remove as bg_remove

    try:
        out_bytes = bg_remove(
            png_bytes,
            model_name="u2net",
            alpha_matting=True,
            alpha_matting_foreground_threshold=240,
            alpha_matting_background_threshold=10,
            alpha_matting_erode_structure_size=10,
            alpha_matting_base_size=1000,
        )
    except Exception:
        out_bytes = bg_remove(
            png_bytes,
            model_name="u2net",
            alpha_matting=False,
        )
    return Image.open(io.BytesIO(out_bytes)).convert("RGBA")


def remove_background(
    file_bytes: bytes,
    filename: str,
    mode: str = "auto",
    bg_color: str = "#ffffff",
    tolerance: int = 35,
) -> dict:
    img = _open_pillow_image(file_bytes).convert("RGBA")
    arr = np.array(img)
    rgb = arr[:, :, :3]
    orig_alpha = arr[:, :, 3]
    tol = max(0, min(150, int(tolerance)))
    m = (mode or "auto").strip().lower()

    if m == "global":
        tr, tg, tb = _parse_hex_color(bg_color, (255, 255, 255))
        dist = np.sqrt(
            (rgb[:, :, 0].astype(np.float32) - tr) ** 2
            + (rgb[:, :, 1].astype(np.float32) - tg) ** 2
            + (rgb[:, :, 2].astype(np.float32) - tb) ** 2
        )
        new_alpha = np.full(rgb.shape[:2], 255, dtype=np.uint8)
        new_alpha[dist <= tol] = 0
        feather_mask = (dist > tol) & (dist <= tol + 22)
        new_alpha[feather_mask] = np.clip(((dist[feather_mask] - tol) / 22.0) * 255.0, 0, 255).astype(np.uint8)
        combined_alpha = np.minimum(orig_alpha, new_alpha)
        out_arr = np.dstack([rgb, combined_alpha])
        out_img = Image.fromarray(out_arr, mode="RGBA")
    elif m == "flood":
        target = _parse_hex_color(bg_color, (int(rgb[0, 0, 0]), int(rgb[0, 0, 1]), int(rgb[0, 0, 2])))
        new_alpha = _flood_fill_mask(rgb, target, tol)
        combined_alpha = np.minimum(orig_alpha, new_alpha)
        out_arr = np.dstack([rgb, combined_alpha])
        out_img = Image.fromarray(out_arr, mode="RGBA")
    else:
        try:
            # Encode EXIF-transposed RGB image so U2-Net predicts on the upright orientation.
            in_buf = io.BytesIO()
            img.convert("RGB").save(in_buf, format="PNG")
            ai_img = _remove_bg_u2net(in_buf.getvalue())
            if ai_img.size != img.size:
                ai_img = ai_img.resize(img.size, Image.Resampling.LANCZOS)
            ai_arr = np.array(ai_img)
            combined_alpha = np.minimum(orig_alpha, ai_arr[:, :, 3])
            out_arr = np.dstack([rgb, combined_alpha])
            out_img = Image.fromarray(out_arr, mode="RGBA")
        except Exception:
            new_alpha = _auto_edge_remove_bg(rgb, tol)
            combined_alpha = np.minimum(orig_alpha, new_alpha)
            out_arr = np.dstack([rgb, combined_alpha])
            out_img = Image.fromarray(out_arr, mode="RGBA")

    out_bytes, mime, ext = _encode_pillow_image(out_img, "png", 100)
    return {
        "bytes": out_bytes,
        "mime": mime,
        "filename": f"nobg_{_stem(filename)}.png",
        "width": out_img.width,
        "height": out_img.height,
        "original_size": len(file_bytes),
        "output_size": len(out_bytes),
    }


# ---------------------------------------------------------------------------
# 5. Watermark Image (Text & Image Watermarks with typography, opacity, position)
# ---------------------------------------------------------------------------
def _compute_anchor_center(position: str, w: int, h: int, stamp_w: int, stamp_h: int, pad: int, x_ratio: float, y_ratio: float) -> Tuple[int, int]:
    pos = (position or "center").strip().lower()
    if pos == "custom":
        cx = int(round(max(0.0, min(1.0, float(x_ratio))) * w))
        cy = int(round(max(0.0, min(1.0, float(y_ratio))) * h))
        return cx, cy

    half_w = stamp_w / 2.0
    half_h = stamp_h / 2.0
    col_map = {
        "left": pad + half_w,
        "center": w / 2.0,
        "right": w - pad - half_w,
    }
    row_map = {
        "top": pad + half_h,
        "center": h / 2.0,
        "bottom": h - pad - half_h,
    }
    if pos == "center":
        return int(round(w / 2.0)), int(round(h / 2.0))
    parts = pos.split("-")
    v_key = parts[0] if parts[0] in row_map else "center"
    h_key = parts[1] if len(parts) > 1 and parts[1] in col_map else ("center" if parts[0] not in col_map else parts[0])
    return int(round(col_map[h_key])), int(round(row_map[v_key]))


def watermark_image(
    file_bytes: bytes,
    filename: str,
    wm_type: str = "text",
    text: str = "Yashraj Images",
    font_size: int = 48,
    font_family: str = "sans",
    color: str = "#ffffff",
    opacity: int = 50,
    position: str = "center",
    x_ratio: float = 0.5,
    y_ratio: float = 0.5,
    rotation: int = -30,
    tile: bool = False,
    watermark_bytes: Optional[bytes] = None,
    wm_scale: int = 25,
    output_format: str = "auto",
    quality: int = 92,
) -> dict:
    base = _open_pillow_image(file_bytes)
    orig_format = base.format
    rgba = base.convert("RGBA")
    w, h = rgba.size
    alpha_factor = max(0.01, min(1.0, float(opacity) / 100.0))
    angle = float(rotation)

    # Build the watermark stamp layer (RGBA)
    stamp: Optional[Image.Image] = None
    if (wm_type or "text").strip().lower() == "image" and watermark_bytes:
        wm_img = _open_pillow_image(watermark_bytes).convert("RGBA")
        scale_frac = max(0.05, min(0.90, float(wm_scale) / 100.0))
        target_w = max(16, int(round(w * scale_frac)))
        target_h = max(16, int(round(target_w * (wm_img.height / max(1, wm_img.width)))))
        stamp = wm_img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    else:
        wm_text = (text or "").strip() or "Yashraj Images"
        f_size = max(10, min(int(max(w, h) * 0.35), int(font_size)))
        font = _load_font(font_family, f_size)
        rgb_col = _parse_hex_color(color, (255, 255, 255))

        dummy = Image.new("RGBA", (8, 8))
        ddraw = ImageDraw.Draw(dummy)
        bbox = ddraw.textbbox((0, 0), wm_text, font=font)
        tw = max(4, bbox[2] - bbox[0])
        th = max(4, bbox[3] - bbox[1])
        pad_box = max(6, int(f_size * 0.25))
        stamp = Image.new("RGBA", (tw + pad_box * 2, th + pad_box * 2), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(stamp)
        # Subtle shadow for visibility across bright/dark areas
        lum = 0.299 * rgb_col[0] + 0.587 * rgb_col[1] + 0.114 * rgb_col[2]
        shadow_col = (0, 0, 0, 90) if lum > 128 else (255, 255, 255, 70)
        offset = max(1, int(round(f_size * 0.04)))
        sdraw.text((pad_box - bbox[0] + offset, pad_box - bbox[1] + offset), wm_text, font=font, fill=shadow_col)
        sdraw.text((pad_box - bbox[0], pad_box - bbox[1]), wm_text, font=font, fill=rgb_col + (255,))

    # Apply opacity and rotation to the stamp
    r_ch, g_ch, b_ch, a_ch = stamp.split()
    a_ch = a_ch.point(lambda p: int(round(p * alpha_factor)))
    stamp = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))
    if abs(angle) > 0.1:
        stamp = stamp.rotate(-angle, expand=True, resample=Image.Resampling.BICUBIC)

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if tile:
        step_x = max(stamp.width + max(24, int(w * 0.06)), int(stamp.width * 1.45))
        step_y = max(stamp.height + max(24, int(h * 0.06)), int(stamp.height * 1.65))
        for row_idx, cy in enumerate(range(-stamp.height // 2, h + stamp.height, step_y)):
            shift_x = (step_x // 2) if (row_idx % 2 == 1) else 0
            for cx in range(-stamp.width // 2 + shift_x, w + stamp.width, step_x):
                px = cx - stamp.width // 2
                py = cy - stamp.height // 2
                overlay.alpha_composite(stamp, (px, py))
    else:
        pad = max(16, int(min(w, h) * 0.03))
        cx, cy = _compute_anchor_center(position, w, h, stamp.width, stamp.height, pad, x_ratio, y_ratio)
        px = int(round(cx - stamp.width / 2.0))
        py = int(round(cy - stamp.height / 2.0))
        overlay.alpha_composite(stamp, (px, py))

    result = Image.alpha_composite(rgba, overlay)
    out_bytes, mime, ext = _encode_pillow_image(result, output_format or orig_format or "png", quality)
    return {
        "bytes": out_bytes,
        "mime": mime,
        "filename": f"watermarked_{_stem(filename)}.{ext}",
        "width": result.width,
        "height": result.height,
        "original_size": len(file_bytes),
        "output_size": len(out_bytes),
    }


# ---------------------------------------------------------------------------
# 6. Meme Generator
# ---------------------------------------------------------------------------
def _wrap_meme_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    paragraphs = (text or "").splitlines() or [""]
    lines: list[str] = []
    for para in paragraphs:
        words = para.split()
        if not words:
            lines.append("")
            continue
        cur = ""
        for word in words:
            candidate = f"{cur} {word}" if cur else word
            bbox = draw.textbbox((0, 0), candidate, font=font)
            if (bbox[2] - bbox[0]) > max_width and cur:
                lines.append(cur)
                cur = word
            else:
                cur = candidate
        if cur:
            lines.append(cur)
    return [ln for ln in lines if ln] or []


def generate_meme(
    file_bytes: bytes,
    filename: str,
    top_text: str = "",
    bottom_text: str = "",
    font_size: int = 0,
    stroke_width: int = 3,
    text_color: str = "#ffffff",
    stroke_color: str = "#000000",
    uppercase: bool = True,
    output_format: str = "png",
    quality: int = 92,
) -> dict:
    base = _open_pillow_image(file_bytes)
    orig_format = base.format
    rgba = base.convert("RGBA")
    w, h = rgba.size

    f_size = int(font_size) if int(font_size or 0) > 0 else max(16, int(round(w / 10.0)))
    f_size = max(12, min(max(180, w // 3), f_size))
    s_width = max(0, min(30, int(stroke_width)))
    font = _load_font("sans", f_size)

    txt_rgb = _parse_hex_color(text_color, (255, 255, 255))
    stk_rgb = _parse_hex_color(stroke_color, (0, 0, 0))
    fill_col = txt_rgb + (255,)
    stroke_col = stk_rgb + (255,)

    top_str = (top_text or "").strip()
    bot_str = (bottom_text or "").strip()
    if uppercase:
        top_str = top_str.upper()
        bot_str = bot_str.upper()

    draw = ImageDraw.Draw(rgba)
    max_text_w = max(40, int(w * 0.90))
    line_step = int(round(f_size * 1.15))
    pad_y = max(10, int(round(f_size * 0.30)))

    if top_str:
        top_lines = _wrap_meme_lines(draw, top_str, font, max_text_w)
        y = pad_y
        for line in top_lines:
            bbox = draw.textbbox((0, 0), line, font=font, stroke_width=s_width)
            lw = bbox[2] - bbox[0]
            x = int(round((w - lw) / 2.0)) - bbox[0]
            draw.text(
                (x, y - bbox[1]),
                line,
                font=font,
                fill=fill_col,
                stroke_width=s_width,
                stroke_fill=stroke_col,
            )
            y += line_step

    if bot_str:
        bot_lines = _wrap_meme_lines(draw, bot_str, font, max_text_w)
        total_h = (len(bot_lines) - 1) * line_step + f_size
        y = max(pad_y, h - pad_y - total_h)
        for line in bot_lines:
            bbox = draw.textbbox((0, 0), line, font=font, stroke_width=s_width)
            lw = bbox[2] - bbox[0]
            x = int(round((w - lw) / 2.0)) - bbox[0]
            draw.text(
                (x, y - bbox[1]),
                line,
                font=font,
                fill=fill_col,
                stroke_width=s_width,
                stroke_fill=stroke_col,
            )
            y += line_step

    out_bytes, mime, ext = _encode_pillow_image(rgba, output_format or orig_format or "png", quality)
    return {
        "bytes": out_bytes,
        "mime": mime,
        "filename": f"meme_{_stem(filename)}.{ext}",
        "width": rgba.width,
        "height": rgba.height,
        "original_size": len(file_bytes),
        "output_size": len(out_bytes),
    }


# ---------------------------------------------------------------------------
# 7. Rotate & Flip Image (single and batch)
# ---------------------------------------------------------------------------
def rotate_image(
    file_bytes: bytes,
    filename: str,
    angle: int = 90,
    flip_h: bool = False,
    flip_v: bool = False,
    output_format: str = "auto",
    quality: int = 92,
) -> dict:
    img = _open_pillow_image(file_bytes)
    orig_format = img.format

    if flip_h:
        img = ImageOps.mirror(img)
    if flip_v:
        img = ImageOps.flip(img)

    norm_angle = int(angle) % 360
    if norm_angle == 90:
        img = img.transpose(Image.Transpose.ROTATE_270)
    elif norm_angle == 180:
        img = img.transpose(Image.Transpose.ROTATE_180)
    elif norm_angle == 270:
        img = img.transpose(Image.Transpose.ROTATE_90)
    elif norm_angle != 0:
        rgba = img.convert("RGBA")
        img = rgba.rotate(-norm_angle, expand=True, resample=Image.Resampling.BICUBIC)

    out_bytes, mime, ext = _encode_pillow_image(img, output_format or orig_format or "png", quality)
    return {
        "bytes": out_bytes,
        "mime": mime,
        "filename": f"rotated_{_stem(filename)}.{ext}",
        "width": img.width,
        "height": img.height,
        "original_size": len(file_bytes),
        "output_size": len(out_bytes),
    }


def rotate_images_batch(
    items: list[Tuple[bytes, str]],
    angle: int = 90,
    flip_h: bool = False,
    flip_v: bool = False,
    output_format: str = "auto",
    quality: int = 92,
) -> bytes:
    import zipfile

    if not items:
        raise ValidationError("No images provided for batch rotation.")
    buf = io.BytesIO()
    used_names: set[str] = set()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for idx, (file_bytes, fname) in enumerate(items, 1):
            res = rotate_image(
                file_bytes=file_bytes,
                filename=fname or f"image_{idx}.png",
                angle=angle,
                flip_h=flip_h,
                flip_v=flip_v,
                output_format=output_format,
                quality=quality,
            )
            out_name = res["filename"]
            if out_name in used_names:
                stem = Path(out_name).stem
                suf = Path(out_name).suffix
                out_name = f"{stem}_{idx}{suf}"
            used_names.add(out_name)
            zf.writestr(out_name, res["bytes"])
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 8. HTML to Image (Local Chromium Playwright Renderer)
# ---------------------------------------------------------------------------
def html_to_image(
    html_content: str = "",
    url: Optional[str] = None,
    filename: str = "webpage",
    output_format: str = "png",
    viewport_width: int = 1280,
    viewport_height: int = 800,
    full_page: bool = True,
    quality: int = 92,
) -> dict:
    clean_url = (url or "").strip()
    clean_html = (html_content or "").strip()
    if clean_url and not clean_url.startswith(("http://", "https://")):
        if "." in clean_url and "<" not in clean_url:
            clean_url = "https://" + clean_url
        else:
            clean_url = ""

    if not clean_url and not clean_html:
        raise ValidationError("Please provide a valid URL (http:// or https://) or HTML markup.")

    vw = max(320, min(2560, int(viewport_width)))
    vh = max(240, min(2000, int(viewport_height)))

    from playwright.sync_api import sync_playwright

    shot_png: bytes
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ],
            )
            try:
                page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=1)
                if clean_url:
                    try:
                        page.goto(clean_url, wait_until="networkidle", timeout=20000)
                    except Exception:
                        page.goto(clean_url, wait_until="domcontentloaded", timeout=15000)
                else:
                    page.set_content(clean_html, wait_until="load", timeout=15000)
                page.wait_for_timeout(300)
                shot_png = page.screenshot(full_page=bool(full_page), type="png")
            finally:
                browser.close()
    except Exception as exc:
        raise ValidationError(
            "Unable to render URL/HTML to image. Ensure URL is reachable or paste HTML code for offline rendering.",
            details=str(exc),
        )

    img = Image.open(io.BytesIO(shot_png))
    out_bytes, mime, ext = _encode_pillow_image(img, output_format or "png", quality)
    stem = _stem(filename) if filename and filename != "webpage" else "webpage_snapshot"
    if clean_url and stem == "webpage_snapshot":
        from urllib.parse import urlparse

        host = (urlparse(clean_url).hostname or "webpage").replace(".", "_")
        stem = f"{host}_snapshot"

    orig_size = len(clean_html.encode("utf-8")) if clean_html else len(clean_url.encode("utf-8"))
    return {
        "bytes": out_bytes,
        "mime": mime,
        "filename": f"{stem}.{ext}",
        "width": img.width,
        "height": img.height,
        "original_size": orig_size,
        "output_size": len(out_bytes),
    }


# ---------------------------------------------------------------------------
# 9. Blur Face & Censor Regions (Local YuNet + OpenCV Haar + Manual Boxes)
# ---------------------------------------------------------------------------
_YUNET_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "face_detection_yunet_2023mar.onnx"


def _iou(box_a: Tuple[int, int, int, int], box_b: Tuple[int, int, int, int]) -> float:
    ax, ay, aw, ah = box_a
    bx, by, bw, bh = box_b
    ix1, iy1 = max(ax, bx), max(ay, by)
    ix2, iy2 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
    iw, ih = max(0, ix2 - ix1), max(0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    union = aw * ah + bw * bh - inter
    return inter / max(1.0, float(union))


def _dedup_boxes(boxes: list[Tuple[int, int, int, int]], iou_thresh: float = 0.35) -> list[Tuple[int, int, int, int]]:
    kept: list[Tuple[int, int, int, int]] = []
    for box in sorted(boxes, key=lambda b: b[2] * b[3], reverse=True):
        if not any(_iou(box, k) > iou_thresh for k in kept):
            kept.append(box)
    return kept


def _detect_face_boxes(bgr_img: np.ndarray) -> list[Tuple[int, int, int, int]]:
    h, w = bgr_img.shape[:2]
    boxes: list[Tuple[int, int, int, int]] = []

    # Scale huge images down slightly for fast inference, then map back
    max_side = max(w, h)
    scale = 1.0 if max_side <= 1280 else (1280.0 / float(max_side))
    if scale < 1.0:
        det_w, det_h = max(32, int(round(w * scale))), max(32, int(round(h * scale)))
        det_img = cv2.resize(bgr_img, (det_w, det_h), interpolation=cv2.INTER_AREA)
    else:
        det_w, det_h = w, h
        det_img = bgr_img

    # 1. Primary: Local YuNet ONNX neural face detector
    if _YUNET_MODEL_PATH.exists() and hasattr(cv2, "FaceDetectorYN"):
        try:
            detector = cv2.FaceDetectorYN.create(str(_YUNET_MODEL_PATH), "", (det_w, det_h), 0.58, 0.3, 5000)
            _, faces = detector.detect(det_img)
            if faces is not None:
                for f in faces:
                    fx, fy, fw, fh = float(f[0]) / scale, float(f[1]) / scale, float(f[2]) / scale, float(f[3]) / scale
                    if fw >= 8 and fh >= 8:
                        boxes.append((int(round(fx)), int(round(fy)), int(round(fw)), int(round(fh))))
        except Exception:
            pass

    # 2. Secondary fallback: OpenCV Haar cascades
    if not boxes and hasattr(cv2, "CascadeClassifier"):
        gray = cv2.cvtColor(det_img, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        for xml_name in ("haarcascade_frontalface_default.xml", "haarcascade_frontalface_alt2.xml"):
            xml_path = Path(cv2.data.haarcascades) / xml_name
            if xml_path.exists():
                cascade = cv2.CascadeClassifier(str(xml_path))
                found = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(24, 24))
                for (fx, fy, fw, fh) in found:
                    boxes.append((
                        int(round(fx / scale)),
                        int(round(fy / scale)),
                        int(round(fw / scale)),
                        int(round(fh / scale)),
                    ))
                if boxes:
                    break

    return _dedup_boxes(boxes)


def detect_faces(file_bytes: bytes) -> list[dict]:
    img = _open_pillow_image(file_bytes).convert("RGB")
    bgr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    return [{"x": x, "y": y, "w": w, "h": h} for (x, y, w, h) in _detect_face_boxes(bgr)]


def blur_faces(
    file_bytes: bytes,
    filename: str,
    mode: str = "blur",
    intensity: int = 18,
    expand_pct: int = 10,
    auto_detect: bool = True,
    manual_boxes_json: str = "[]",
    output_format: str = "auto",
    quality: int = 92,
) -> dict:
    base = _open_pillow_image(file_bytes)
    orig_format = base.format
    rgba = base.convert("RGBA")
    arr = np.array(rgba)
    rgb = arr[:, :, :3].copy()
    alpha = arr[:, :, 3]
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    h, w = bgr.shape[:2]

    regions: list[Tuple[int, int, int, int]] = []
    detected_count = 0
    if auto_detect:
        auto_boxes = _detect_face_boxes(bgr)
        detected_count = len(auto_boxes)
        exp = max(-0.2, min(0.6, float(expand_pct) / 100.0))
        for (fx, fy, fw, fh) in auto_boxes:
            ex = int(round(fw * exp))
            ey = int(round(fh * exp))
            rx = max(0, fx - ex)
            ry = max(0, fy - ey)
            rw = min(w - rx, fw + ex * 2)
            rh = min(h - ry, fh + ey * 2)
            if rw > 1 and rh > 1:
                regions.append((rx, ry, rw, rh))

    try:
        manual_items = json.loads(manual_boxes_json or "[]")
    except Exception:
        manual_items = []
    if isinstance(manual_items, list):
        for item in manual_items:
            if not isinstance(item, dict):
                continue
            rx = max(0, int(round(float(item.get("x", 0)))))
            ry = max(0, int(round(float(item.get("y", 0)))))
            rw = min(w - rx, int(round(float(item.get("w", 0)))))
            rh = min(h - ry, int(round(float(item.get("h", 0)))))
            if rw > 1 and rh > 1:
                regions.append((rx, ry, rw, rh))

    eff = (mode or "blur").strip().lower()
    lvl = max(1, min(30, int(intensity)))

    for (rx, ry, rw, rh) in regions:
        roi = bgr[ry:ry + rh, rx:rx + rw]
        if roi.size == 0:
            continue
        if eff == "pixelate":
            block = max(4, int(round(min(rw, rh) * (0.06 + lvl / 110.0))))
            sw = max(1, rw // block)
            sh = max(1, rh // block)
            small = cv2.resize(roi, (sw, sh), interpolation=cv2.INTER_LINEAR)
            bgr[ry:ry + rh, rx:rx + rw] = cv2.resize(small, (rw, rh), interpolation=cv2.INTER_NEAREST)
        elif eff == "blackbox":
            bgr[ry:ry + rh, rx:rx + rw] = 0
        else:
            k = max(15, int(round(min(rw, rh) * (0.20 + lvl / 40.0))))
            if k % 2 == 0:
                k += 1
            k = min(k, 199)
            blurred = cv2.GaussianBlur(roi, (k, k), 0)
            if lvl >= 12:
                blurred = cv2.GaussianBlur(blurred, (k, k), 0)
            bgr[ry:ry + rh, rx:rx + rw] = blurred

    out_rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    out_arr = np.dstack([out_rgb, alpha])
    out_img = Image.fromarray(out_arr, mode="RGBA")
    out_bytes, mime, ext = _encode_pillow_image(out_img, output_format or orig_format or "png", quality)
    return {
        "bytes": out_bytes,
        "mime": mime,
        "filename": f"blurred_{_stem(filename)}.{ext}",
        "width": out_img.width,
        "height": out_img.height,
        "original_size": len(file_bytes),
        "output_size": len(out_bytes),
        "detected_faces": detected_count,
        "censored_regions": len(regions),
    }
