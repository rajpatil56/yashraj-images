import io
import os
import re
import cv2
import base64
import numpy as np
from PIL import Image, ImageOps, ImageFilter
from typing import Dict, Any, List, Optional, Tuple, Set
from urllib.parse import urlparse

MAX_FILE_SIZE = 50 * 1024 * 1024  # Support up to 50MB modern camera photos
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".jfif"}

def _classify_content(content: str) -> Dict[str, Any]:
    """Classify decoded QR content as PDF URL, Document URL, Website URL, or Plain Text."""
    parsed = urlparse(content.strip())
    is_valid_url = parsed.scheme.lower() in ("http", "https") and bool(parsed.netloc)

    content_type = "text"
    type_label = "Plain Text"

    if is_valid_url:
        path_lower = parsed.path.lower()
        if path_lower.endswith(".pdf") or "application/pdf" in content.lower():
            content_type = "pdf"
            type_label = "PDF Document URL"
        elif path_lower.endswith((".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls", ".odt", ".rtf", ".csv")):
            content_type = "document"
            type_label = "Document File URL"
        else:
            content_type = "website"
            type_label = "Website URL"

    return {
        "content_type": content_type,
        "type_label": type_label,
        "is_url": is_valid_url,
        "url": content.strip() if is_valid_url else None
    }

def _crop_to_base64_thumbnail(image_bgr: np.ndarray, pts: Optional[np.ndarray] = None) -> Optional[str]:
    """Extract detected QR code region as base64 PNG thumbnail."""
    try:
        h, w = image_bgr.shape[:2]
        if pts is not None and len(pts) >= 4:
            pts_int = np.int32(pts)
            x, y, bw, bh = cv2.boundingRect(pts_int)
            pad_x = max(15, int(bw * 0.18))
            pad_y = max(15, int(bh * 0.18))
            x1, y1 = max(0, x - pad_x), max(0, y - pad_y)
            x2, y2 = min(w, x + bw + pad_x), min(h, y + bh + pad_y)
            crop = image_bgr[y1:y2, x1:x2]
        else:
            crop = image_bgr

        if crop.size == 0:
            return None

        # Resize to standard preview thumbnail
        th_h, th_w = crop.shape[:2]
        max_dim = 280
        if max(th_h, th_w) > max_dim:
            scale = max_dim / max(th_h, th_w)
            crop = cv2.resize(crop, (int(th_w * scale), int(th_h * scale)), interpolation=cv2.INTER_AREA)

        success, buf = cv2.imencode('.png', crop)
        if success:
            return "data:image/png;base64," + base64.b64encode(buf).decode('ascii')
    except Exception:
        pass
    return None

def detect_and_decode_qr(image_bytes: bytes, filename: str = "upload.png") -> Dict[str, Any]:
    """
    Automatic QR Code Detection and Decoding Pipeline:
    - Automatically scans entire uploaded photograph or image.
    - Operates without requiring manual cropping.
    - Detects QR codes regardless of size, position (corners, center, edges), or background clutter.
    - Utilizes multi-scale pyramids, image enhancements (CLAHE, unsharp masking, adaptive thresholds),
      overlapping tile/quadrant search, contour candidate extraction, and perspective correction.
    - Supports multiple QR codes in a single image.
    """
    # 1. Validation
    if not image_bytes or len(image_bytes) == 0:
        return {
            "success": False,
            "status": "error",
            "message": "Uploaded image file is empty. Please select a valid JPG, JPEG or PNG image."
        }

    if len(image_bytes) > MAX_FILE_SIZE:
        return {
            "success": False,
            "status": "error",
            "message": f"File size exceeds the {MAX_FILE_SIZE // (1024*1024)}MB limit. Please upload a smaller image file."
        }

    ext = os.path.splitext(filename)[1].lower()
    if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
        return {
            "success": False,
            "status": "error",
            "message": f"Unsupported file format '{ext}'. Allowed image formats: JPG, JPEG, and PNG."
        }

    # 2. Decode image into OpenCV BGR matrix
    cv_img = None
    try:
        np_arr = np.frombuffer(image_bytes, np.uint8)
        cv_img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    except Exception:
        pass

    if cv_img is None:
        try:
            pil_img = Image.open(io.BytesIO(image_bytes))
            # Auto-orient based on EXIF tag if photo from smartphone
            pil_img = ImageOps.exif_transpose(pil_img)
            if pil_img.mode != "RGB":
                pil_img = pil_img.convert("RGB")
            cv_img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        except Exception as e:
            return {
                "success": False,
                "status": "error",
                "message": f"Invalid or damaged image file: {str(e)}"
            }

    if cv_img is None or cv_img.size == 0:
        return {
            "success": False,
            "status": "error",
            "message": "Failed to decode image data. Please ensure the file is an undamaged image."
        }

    orig_h, orig_w = cv_img.shape[:2]

    # Initialize detectors
    detectors = [cv2.QRCodeDetector()]
    if hasattr(cv2, 'QRCodeDetectorAruco'):
        detectors.append(cv2.QRCodeDetectorAruco())

    discovered_codes: Dict[str, Dict[str, Any]] = {}

    def _try_detect_in_image(img_candidate: np.ndarray, offset_x: int = 0, offset_y: int = 0, scale_factor: float = 1.0):
        """Helper to run detection strategies on an image or sub-region."""
        if img_candidate is None or img_candidate.size == 0:
            return

        for det in detectors:
            # 1. Multi-detection
            try:
                ret, decoded_info, points, _ = det.detectAndDecodeMulti(img_candidate)
                if ret and decoded_info:
                    for idx, txt in enumerate(decoded_info):
                        if txt and txt.strip():
                            clean_txt = txt.strip()
                            if clean_txt not in discovered_codes:
                                # Map points back to original image coordinates
                                orig_pts = None
                                if points is not None and idx < len(points):
                                    p = points[idx]
                                    if p is not None and len(p) >= 4:
                                        p_orig = p / scale_factor
                                        p_orig[:, 0] += offset_x
                                        p_orig[:, 1] += offset_y
                                        orig_pts = p_orig
                                thumb = _crop_to_base64_thumbnail(cv_img, orig_pts)
                                meta = _classify_content(clean_txt)
                                discovered_codes[clean_txt] = {
                                    "qr_data": clean_txt,
                                    "thumbnail": thumb,
                                    **meta
                                }
            except Exception:
                pass

            # 2. Single detection
            try:
                txt, points, _ = det.detectAndDecode(img_candidate)
                if txt and txt.strip():
                    clean_txt = txt.strip()
                    if clean_txt not in discovered_codes:
                        orig_pts = None
                        if points is not None and len(points) >= 4:
                            p_orig = points[0] if len(points.shape) == 3 else points
                            p_orig = p_orig / scale_factor
                            p_orig[:, 0] += offset_x
                            p_orig[:, 1] += offset_y
                            orig_pts = p_orig
                        thumb = _crop_to_base64_thumbnail(cv_img, orig_pts)
                        meta = _classify_content(clean_txt)
                        discovered_codes[clean_txt] = {
                            "qr_data": clean_txt,
                            "thumbnail": thumb,
                            **meta
                        }
            except Exception:
                pass

    # =========================================================================
    # STRATEGY 1: Full-Image Direct Scan (Original Resolution)
    # =========================================================================
    _try_detect_in_image(cv_img)

    # =========================================================================
    # STRATEGY 2: Multi-Scale Image Pyramid
    # High-resolution smartphone photos (e.g. 3000x2000) often fail direct pattern
    # search due to pixel density. Downscaling to standard ranges succeeds reliably.
    # =========================================================================
    if not discovered_codes:
        for target_dim in [2000, 1500, 1100, 800, 600]:
            if max(orig_h, orig_w) > target_dim:
                scale = target_dim / max(orig_h, orig_w)
                scaled_w = max(10, int(orig_w * scale))
                scaled_h = max(10, int(orig_h * scale))
                resized = cv2.resize(cv_img, (scaled_w, scaled_h), interpolation=cv2.INTER_AREA)
                _try_detect_in_image(resized, scale_factor=scale)
                if discovered_codes:
                    break

    # Upscaling for very small images or tiny QR codes
    if not discovered_codes and max(orig_h, orig_w) < 1000:
        for scale in [1.5, 2.0]:
            scaled_w = int(orig_w * scale)
            scaled_h = int(orig_h * scale)
            upscaled = cv2.resize(cv_img, (scaled_w, scaled_h), interpolation=cv2.INTER_CUBIC)
            _try_detect_in_image(upscaled, scale_factor=scale)
            if discovered_codes:
                break

    # =========================================================================
    # STRATEGY 3: Image Enhancement & Filtering
    # Handles low-contrast, shadows, uneven lighting, or blurred camera captures.
    # =========================================================================
    if not discovered_codes:
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)

        # 3.1 CLAHE (Contrast Limited Adaptive Histogram Equalization)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        enhanced_gray = clahe.apply(gray)
        _try_detect_in_image(enhanced_gray)

        # 3.2 Sharpening / Unsharp Masking
        if not discovered_codes:
            blur = cv2.GaussianBlur(enhanced_gray, (0, 0), 2.0)
            sharpened = cv2.addWeighted(enhanced_gray, 1.6, blur, -0.6, 0)
            _try_detect_in_image(sharpened)

        # 3.3 Adaptive & Otsu Thresholding
        if not discovered_codes:
            thresh_adapt = cv2.adaptiveThreshold(enhanced_gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 25, 4)
            _try_detect_in_image(thresh_adapt)

        if not discovered_codes:
            _, thresh_otsu = cv2.threshold(enhanced_gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            _try_detect_in_image(thresh_otsu)

    # =========================================================================
    # STRATEGY 4: Overlapping Tile / Quadrant Scanning
    # Detects QR codes situated in corners, along borders, or in center of posters/badges.
    # =========================================================================
    if not discovered_codes:
        step_w = int(orig_w * 0.58)
        step_h = int(orig_h * 0.58)

        tiles_spec = [
            (0, 0, step_w, step_h),                                   # Top-Left
            (orig_w - step_w, 0, orig_w, step_h),                     # Top-Right
            (0, orig_h - step_h, step_w, orig_h),                     # Bottom-Left
            (orig_w - step_w, orig_h - step_h, orig_w, orig_h),       # Bottom-Right
            (int(orig_w * 0.2), int(orig_h * 0.2), int(orig_w * 0.8), int(orig_h * 0.8)), # Center
            (0, 0, orig_w, int(orig_h * 0.35)),                      # Top Strip
            (0, int(orig_h * 0.65), orig_w, orig_h),                 # Bottom Strip
            (0, 0, int(orig_w * 0.35), orig_h),                      # Left Strip
            (int(orig_w * 0.65), 0, orig_w, orig_h),                 # Right Strip
        ]

        for x1, y1, x2, y2 in tiles_spec:
            tile = cv_img[y1:y2, x1:x2]
            _try_detect_in_image(tile, offset_x=x1, offset_y=y1)
            if discovered_codes:
                break
            # Also test enhanced version of tile
            tile_gray = cv2.cvtColor(tile, cv2.COLOR_BGR2GRAY)
            tile_clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(6, 6)).apply(tile_gray)
            _try_detect_in_image(tile_clahe, offset_x=x1, offset_y=y1)
            if discovered_codes:
                break

    # =========================================================================
    # STRATEGY 5: Contour Hierarchy & Finder Pattern Region Extraction
    # Automatically locates 3 concentric squares characteristic of QR finder patterns.
    # =========================================================================
    if not discovered_codes:
        try:
            gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
            edges = cv2.Canny(gray, 80, 200)
            contours, hierarchy = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            if hierarchy is not None:
                finder_boxes = []
                for idx, h_info in enumerate(hierarchy[0]):
                    child = h_info[2]
                    if child != -1 and hierarchy[0][child][2] != -1:
                        # Nested concentric finder pattern
                        bx, by, bw, bh = cv2.boundingRect(contours[idx])
                        aspect = float(bw) / float(bh) if bh > 0 else 0
                        if 0.65 <= aspect <= 1.45 and (bw * bh) > 60:
                            finder_boxes.append((bx, by, bw, bh))

                if finder_boxes:
                    min_x = max(0, min(b[0] for b in finder_boxes) - 50)
                    min_y = max(0, min(b[1] for b in finder_boxes) - 50)
                    max_x = min(orig_w, max(b[0] + b[2] for b in finder_boxes) + 50)
                    max_y = min(orig_h, max(b[1] + b[3] for b in finder_boxes) + 50)

                    crop = cv_img[min_y:max_y, min_x:max_x]
                    if crop.size > 0:
                        _try_detect_in_image(crop, offset_x=min_x, offset_y=min_y)
                        if not discovered_codes:
                            scaled_crop = cv2.resize(crop, (450, 450), interpolation=cv2.INTER_CUBIC)
                            scale_c = 450.0 / max(crop.shape[:2])
                            _try_detect_in_image(scaled_crop, offset_x=min_x, offset_y=min_y, scale_factor=scale_c)
        except Exception:
            pass

    # =========================================================================
    # STRATEGY 6: Perspective Correction on Quadrilateral Candidates
    # Corrects camera skew / perspective tilt on rotated documents and posters.
    # =========================================================================
    if not discovered_codes:
        try:
            gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > 1200:
                    peri = cv2.arcLength(cnt, True)
                    approx = cv2.approxPolyDP(cnt, 0.03 * peri, True)
                    if len(approx) == 4:
                        pts = approx.reshape(4, 2)
                        s = pts.sum(axis=1)
                        diff = np.diff(pts, axis=1)
                        tl = pts[np.argmin(s)]
                        br = pts[np.argmax(s)]
                        tr = pts[np.argmin(diff)]
                        bl = pts[np.argmax(diff)]

                        rect_src = np.float32([tl, tr, br, bl])
                        dst_sz = 420
                        margin = 35
                        rect_dst = np.float32([
                            [margin, margin],
                            [dst_sz - margin, margin],
                            [dst_sz - margin, dst_sz - margin],
                            [margin, dst_sz - margin]
                        ])
                        M = cv2.getPerspectiveTransform(rect_src, rect_dst)
                        rectified = cv2.warpPerspective(cv_img, M, (dst_sz, dst_sz), borderValue=(255, 255, 255))
                        _try_detect_in_image(rectified)
                        if discovered_codes:
                            break
        except Exception:
            pass

    # 3. Results Formatting
    if not discovered_codes:
        return {
            "success": False,
            "status": "error",
            "message": "No QR code detected in the uploaded image. Please ensure the photograph contains a visible, unblurred QR code and try again."
        }

    codes_list = list(discovered_codes.values())
    primary = codes_list[0]

    return {
        "success": True,
        "status": "success",
        "qr_data": primary["qr_data"],
        "content_type": primary["content_type"],
        "type_label": primary["type_label"],
        "is_url": primary["is_url"],
        "url": primary["url"],
        "thumbnail": primary["thumbnail"],
        "total_detected": len(codes_list),
        "all_qr_codes": codes_list,
        "filename": filename,
        "message": f"Automatically detected and decoded {len(codes_list)} QR code{'s' if len(codes_list) > 1 else ''} successfully."
    }
