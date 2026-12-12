from typing import List, Optional
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Response, UploadFile

from backend.services import image_service

router = APIRouter(prefix="/api", tags=["Image Engine Tools"])


def _build_image_response(result: dict) -> Response:
    fname = result["filename"]
    ascii_name = "".join(c if 32 <= ord(c) < 127 and c not in '"\\' else "_" for c in fname)
    headers = {
        "Content-Disposition": f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(fname)}',
        "x-original-size": str(result["original_size"]),
        "x-output-size": str(result["output_size"]),
        "x-output-width": str(result["width"]),
        "x-output-height": str(result["height"]),
        "x-output-filename": fname,
    }
    if "detected_faces" in result:
        headers["x-detected-faces"] = str(result["detected_faces"])
    if "censored_regions" in result:
        headers["x-censored-regions"] = str(result["censored_regions"])
    return Response(content=result["bytes"], media_type=result["mime"], headers=headers)


@router.post("/convert-from-jpg")
async def convert_from_jpg_endpoint(
    file: UploadFile = File(...),
    target_format: str = Form("png"),
    quality: int = Form(92),
):
    raw = await file.read()
    res = image_service.convert_from_jpg(
        file_bytes=raw,
        filename=file.filename or "image.jpg",
        target_format=target_format,
        quality=quality,
    )
    return _build_image_response(res)


@router.post("/photo-editor")
async def photo_editor_endpoint(
    file: UploadFile = File(...),
    brightness: float = Form(100.0),
    contrast: float = Form(100.0),
    saturation: float = Form(100.0),
    preset_filter: str = Form("normal"),
    blur: float = Form(0.0),
    frame_style: str = Form("none"),
    frame_color: str = Form("#ffffff"),
    frame_width: int = Form(28),
    stickers: str = Form("[]"),
    sticker_file: Optional[UploadFile] = File(None),
    sticker_x: float = Form(0.5),
    sticker_y: float = Form(0.5),
    sticker_scale: float = Form(25.0),
    output_format: str = Form("png"),
    quality: int = Form(92),
):
    raw = await file.read()
    st_bytes = await sticker_file.read() if sticker_file is not None else None
    res = image_service.edit_photo(
        file_bytes=raw,
        filename=file.filename or "photo.png",
        brightness=brightness,
        contrast=contrast,
        saturation=saturation,
        preset_filter=preset_filter,
        blur=blur,
        frame_style=frame_style,
        frame_color=frame_color,
        frame_width=frame_width,
        stickers_json=stickers,
        sticker_bytes=st_bytes,
        sticker_x=sticker_x,
        sticker_y=sticker_y,
        sticker_scale=sticker_scale,
        output_format=output_format,
        quality=quality,
    )
    return _build_image_response(res)


@router.post("/upscale-image")
async def upscale_image_endpoint(
    file: UploadFile = File(...),
    scale: int = Form(2),
    sharpen: str = Form("medium"),
    output_format: str = Form("png"),
    quality: int = Form(94),
):
    raw = await file.read()
    res = image_service.upscale_image(
        file_bytes=raw,
        filename=file.filename or "image.png",
        scale=scale,
        sharpen=sharpen,
        output_format=output_format,
        quality=quality,
    )
    return _build_image_response(res)


@router.post("/remove-background")
async def remove_background_endpoint(
    file: UploadFile = File(...),
    mode: str = Form("auto"),
    bg_color: str = Form("#ffffff"),
    tolerance: int = Form(35),
):
    raw = await file.read()
    res = image_service.remove_background(
        file_bytes=raw,
        filename=file.filename or "image.png",
        mode=mode,
        bg_color=bg_color,
        tolerance=tolerance,
    )
    return _build_image_response(res)


@router.post("/watermark-image")
async def watermark_image_endpoint(
    file: UploadFile = File(...),
    wm_type: str = Form("text"),
    text: str = Form("Yashraj Images"),
    font_size: int = Form(48),
    font_family: str = Form("sans"),
    color: str = Form("#ffffff"),
    opacity: int = Form(50),
    position: str = Form("center"),
    x_ratio: float = Form(0.5),
    y_ratio: float = Form(0.5),
    rotation: int = Form(-30),
    tile: bool = Form(False),
    watermark_file: Optional[UploadFile] = File(None),
    wm_scale: int = Form(25),
    output_format: str = Form("auto"),
    quality: int = Form(92),
):
    raw = await file.read()
    wm_bytes = await watermark_file.read() if watermark_file is not None else None
    res = image_service.watermark_image(
        file_bytes=raw,
        filename=file.filename or "image.png",
        wm_type=wm_type,
        text=text,
        font_size=font_size,
        font_family=font_family,
        color=color,
        opacity=opacity,
        position=position,
        x_ratio=x_ratio,
        y_ratio=y_ratio,
        rotation=rotation,
        tile=tile,
        watermark_bytes=wm_bytes,
        wm_scale=wm_scale,
        output_format=output_format,
        quality=quality,
    )
    return _build_image_response(res)


@router.post("/meme-generator")
async def meme_generator_endpoint(
    file: UploadFile = File(...),
    top_text: str = Form(""),
    bottom_text: str = Form(""),
    font_size: int = Form(0),
    stroke_width: int = Form(3),
    text_color: str = Form("#ffffff"),
    stroke_color: str = Form("#000000"),
    uppercase: bool = Form(True),
    output_format: str = Form("png"),
    quality: int = Form(92),
):
    raw = await file.read()
    res = image_service.generate_meme(
        file_bytes=raw,
        filename=file.filename or "meme.png",
        top_text=top_text,
        bottom_text=bottom_text,
        font_size=font_size,
        stroke_width=stroke_width,
        text_color=text_color,
        stroke_color=stroke_color,
        uppercase=uppercase,
        output_format=output_format,
        quality=quality,
    )
    return _build_image_response(res)


@router.post("/rotate-image")
async def rotate_image_endpoint(
    file: UploadFile = File(...),
    angle: int = Form(90),
    flip_h: bool = Form(False),
    flip_v: bool = Form(False),
    output_format: str = Form("auto"),
    quality: int = Form(92),
):
    raw = await file.read()
    res = image_service.rotate_image(
        file_bytes=raw,
        filename=file.filename or "image.png",
        angle=angle,
        flip_h=flip_h,
        flip_v=flip_v,
        output_format=output_format,
        quality=quality,
    )
    return _build_image_response(res)


@router.post("/rotate-image-batch")
async def rotate_image_batch_endpoint(
    files: List[UploadFile] = File(...),
    angle: int = Form(90),
    flip_h: bool = Form(False),
    flip_v: bool = Form(False),
    output_format: str = Form("auto"),
    quality: int = Form(92),
):
    items = []
    for f in files:
        items.append((await f.read(), f.filename or "image.png"))
    zip_bytes = image_service.rotate_images_batch(
        items=items,
        angle=angle,
        flip_h=flip_h,
        flip_v=flip_v,
        output_format=output_format,
        quality=quality,
    )
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="rotated_images.zip"',
            "x-output-filename": "rotated_images.zip",
            "x-output-size": str(len(zip_bytes)),
        },
    )


@router.post("/html-to-image")
async def html_to_image_endpoint(
    file: Optional[UploadFile] = File(None),
    url: str = Form(""),
    html: str = Form(""),
    output_format: str = Form("png"),
    viewport_width: int = Form(1280),
    viewport_height: int = Form(800),
    full_page: bool = Form(True),
    quality: int = Form(92),
):
    html_code = html
    fname = "webpage"
    if file is not None:
        raw = await file.read()
        fname = file.filename or "webpage.html"
        if not html_code.strip() and raw:
            html_code = raw.decode("utf-8", errors="replace")
    res = image_service.html_to_image(
        html_content=html_code,
        url=url,
        filename=fname,
        output_format=output_format,
        viewport_width=viewport_width,
        viewport_height=viewport_height,
        full_page=full_page,
        quality=quality,
    )
    return _build_image_response(res)


@router.post("/detect-faces")
async def detect_faces_endpoint(file: UploadFile = File(...)):
    raw = await file.read()
    faces = image_service.detect_faces(raw)
    return {"faces": faces, "count": len(faces)}


@router.post("/blur-face")
async def blur_face_endpoint(
    file: UploadFile = File(...),
    mode: str = Form("blur"),
    intensity: int = Form(18),
    expand_pct: int = Form(10),
    auto_detect: bool = Form(True),
    manual_boxes: str = Form("[]"),
    output_format: str = Form("auto"),
    quality: int = Form(92),
):
    raw = await file.read()
    res = image_service.blur_faces(
        file_bytes=raw,
        filename=file.filename or "image.png",
        mode=mode,
        intensity=intensity,
        expand_pct=expand_pct,
        auto_detect=auto_detect,
        manual_boxes_json=manual_boxes,
        output_format=output_format,
        quality=quality,
    )
    return _build_image_response(res)
