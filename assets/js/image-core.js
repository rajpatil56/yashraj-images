/**
 * Yashraj Images - Pure Vanilla ES6+ Client-Side Image Processing Engine
 * High-performance, zero-framework, offline-capable canvas manipulation
 */

const ImageCore = (() => {
  // Utility: format file bytes
  function formatBytes(bytes, decimals = 1) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const dm = decimals < 0 ? 0 : decimals;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
  }

  // Utility: load image from File, Blob, or URL
  async function loadImage(source) {
    if (typeof source === 'string') {
      try {
        const resp = await fetch(source);
        const blob = await resp.blob();
        return await loadImage(blob);
      } catch (e) {
        console.warn('Fetch image fallback:', e);
      }
    }
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => {
        resolve({
          element: img,
          width: img.naturalWidth || img.width || 800,
          height: img.naturalHeight || img.height || 600,
          src: img.src
        });
      };
      img.onerror = (err) => reject(new Error('Failed to load image.'));

      if (source instanceof File || source instanceof Blob) {
        img.src = URL.createObjectURL(source);
      } else if (typeof source === 'string') {
        img.src = source;
      } else {
        reject(new Error('Unsupported image source.'));
      }
    });
  }

  // Utility: download a Blob or Canvas
  function downloadBlob(blobOrCanvas, filename = 'image.jpg') {
    if (blobOrCanvas instanceof HTMLCanvasElement) {
      blobOrCanvas.toBlob((blob) => {
        downloadBlob(blob, filename);
      });
      return;
    }
    const url = URL.createObjectURL(blobOrCanvas);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => {
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }, 100);
  }

  // Core 1: Compress Image
  async function compressImage(imgElement, quality = 0.7, format = 'image/jpeg') {
    const canvas = document.createElement('canvas');
    canvas.width = imgElement.naturalWidth || imgElement.width;
    canvas.height = imgElement.naturalHeight || imgElement.height;
    const ctx = canvas.getContext('2d');

    // Fill white background for JPEG
    if (format === 'image/jpeg') {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }
    ctx.drawImage(imgElement, 0, 0, canvas.width, canvas.height);

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL(format, quality),
          width: canvas.width,
          height: canvas.height,
          size: blob.size
        });
      }, format, quality);
    });
  }

  // Core 2: Resize Image
  async function resizeImage(imgElement, targetWidth, targetHeight, format = 'image/png', quality = 0.92) {
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(targetWidth);
    canvas.height = Math.round(targetHeight);
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';

    if (format === 'image/jpeg') {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    ctx.drawImage(imgElement, 0, 0, canvas.width, canvas.height);

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL(format, quality),
          width: canvas.width,
          height: canvas.height,
          size: blob.size
        });
      }, format, quality);
    });
  }

  // Core 3: Crop Image
  async function cropImage(imgElement, cropX, cropY, cropW, cropH, format = 'image/png', quality = 0.95) {
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(cropW);
    canvas.height = Math.round(cropH);
    const ctx = canvas.getContext('2d');

    if (format === 'image/jpeg') {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    ctx.drawImage(
      imgElement,
      cropX, cropY, cropW, cropH,
      0, 0, canvas.width, canvas.height
    );

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL(format, quality),
          width: canvas.width,
          height: canvas.height,
          size: blob.size
        });
      }, format, quality);
    });
  }

  // Core 4: Convert Format
  async function convertFormat(imgElement, targetMimeType = 'image/jpeg', quality = 0.9, bgColor = '#ffffff') {
    const canvas = document.createElement('canvas');
    canvas.width = imgElement.naturalWidth || imgElement.width;
    canvas.height = imgElement.naturalHeight || imgElement.height;
    const ctx = canvas.getContext('2d');

    if (targetMimeType === 'image/jpeg') {
      ctx.fillStyle = bgColor || '#ffffff';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    ctx.drawImage(imgElement, 0, 0);

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL(targetMimeType, quality),
          width: canvas.width,
          height: canvas.height,
          size: blob.size
        });
      }, targetMimeType, quality);
    });
  }

  // Core 5: Rotate & Flip
  async function rotateAndFlip(imgElement, degrees = 0, flipH = false, flipV = false, format = 'image/png') {
    const canvas = document.createElement('canvas');
    const rad = (degrees * Math.PI) / 180;
    const isQuarter = (degrees % 180 !== 0);

    const origW = imgElement.naturalWidth || imgElement.width;
    const origH = imgElement.naturalHeight || imgElement.height;

    canvas.width = isQuarter ? origH : origW;
    canvas.height = isQuarter ? origW : origH;

    const ctx = canvas.getContext('2d');
    ctx.translate(canvas.width / 2, canvas.height / 2);
    ctx.rotate(rad);
    ctx.scale(flipH ? -1 : 1, flipV ? -1 : 1);
    ctx.drawImage(imgElement, -origW / 2, -origH / 2);

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL(format, 0.95),
          width: canvas.width,
          height: canvas.height,
          size: blob.size
        });
      }, format, 0.95);
    });
  }

  // Core 6: Upscale Image (2x, 4x with bicubic & sharpening)
  async function upscaleImage(imgElement, scale = 2) {
    const origW = imgElement.naturalWidth || imgElement.width;
    const origH = imgElement.naturalHeight || imgElement.height;
    const targetW = Math.round(origW * scale);
    const targetH = Math.round(origH * scale);

    // Multi-step upscaling for sharp anti-aliasing
    const canvas = document.createElement('canvas');
    canvas.width = targetW;
    canvas.height = targetH;
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(imgElement, 0, 0, targetW, targetH);

    // Unsharp mask sharpening kernel pass
    const imgData = ctx.getImageData(0, 0, targetW, targetH);
    const data = imgData.data;
    const weights = [
       0, -0.2,  0,
      -0.2, 1.8, -0.2,
       0, -0.2,  0
    ];
    // Fast convolution for edge enhancement
    const side = 3;
    const half = Math.floor(side / 2);
    const output = ctx.createImageData(targetW, targetH);
    const dst = output.data;

    for (let y = 0; y < targetH; y++) {
      for (let x = 0; x < targetW; x++) {
        const dstOff = (y * targetW + x) * 4;
        let r = 0, g = 0, b = 0;
        for (let cy = 0; cy < side; cy++) {
          for (let cx = 0; cx < side; cx++) {
            const scy = Math.min(targetH - 1, Math.max(0, y + cy - half));
            const scx = Math.min(targetW - 1, Math.max(0, x + cx - half));
            const srcOff = (scy * targetW + scx) * 4;
            const wt = weights[cy * side + cx];
            r += data[srcOff] * wt;
            g += data[srcOff + 1] * wt;
            b += data[srcOff + 2] * wt;
          }
        }
        dst[dstOff] = Math.min(255, Math.max(0, r));
        dst[dstOff + 1] = Math.min(255, Math.max(0, g));
        dst[dstOff + 2] = Math.min(255, Math.max(0, b));
        dst[dstOff + 3] = data[dstOff + 3];
      }
    }
    ctx.putImageData(output, 0, 0);

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL('image/png'),
          width: targetW,
          height: targetH,
          size: blob.size
        });
      }, 'image/png');
    });
  }

  // Core 7: Watermark
  async function applyWatermark(imgElement, {
    text = '',
    fontSize = 36,
    color = '#ffffff',
    opacity = 0.8,
    position = 'center', // tl, tc, tr, cl, center, cr, bl, bc, br
    rotation = 0,
    watermarkImage = null,
    watermarkScale = 0.25
  }) {
    const canvas = document.createElement('canvas');
    const w = imgElement.naturalWidth || imgElement.width;
    const h = imgElement.naturalHeight || imgElement.height;
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d');

    // Draw main image
    ctx.drawImage(imgElement, 0, 0);
    ctx.save();
    ctx.globalAlpha = opacity;

    // Helper: calculate position
    function getCoords(targetW, targetH, padding = 40) {
      let x = padding;
      let y = padding;
      if (position.includes('c') && position !== 'cl' && position !== 'cr') {
        x = (w - targetW) / 2;
      } else if (position.includes('r')) {
        x = w - targetW - padding;
      }
      if (position === 'center' || position === 'cl' || position === 'cr') {
        y = (h - targetH) / 2;
      } else if (position.includes('b')) {
        y = h - targetH - padding;
      }
      return { x, y };
    }

    if (watermarkImage) {
      const wmImg = watermarkImage.element || watermarkImage;
      const wmAspect = (wmImg.naturalWidth || wmImg.width) / (wmImg.naturalHeight || wmImg.height);
      const wmW = w * watermarkScale;
      const wmH = wmW / wmAspect;
      const { x, y } = getCoords(wmW, wmH);

      ctx.translate(x + wmW / 2, y + wmH / 2);
      ctx.rotate((rotation * Math.PI) / 180);
      ctx.drawImage(wmImg, -wmW / 2, -wmH / 2, wmW, wmH);
    } else if (text) {
      ctx.font = `bold ${fontSize}px 'Graphik', sans-serif`;
      const textMetrics = ctx.measureText(text);
      const textW = textMetrics.width;
      const textH = fontSize;
      const { x, y } = getCoords(textW, textH);

      ctx.translate(x + textW / 2, y + textH / 2);
      ctx.rotate((rotation * Math.PI) / 180);
      ctx.fillStyle = color;
      ctx.shadowColor = 'rgba(0,0,0,0.6)';
      ctx.shadowBlur = 6;
      ctx.shadowOffsetX = 2;
      ctx.shadowOffsetY = 2;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(text, 0, 0);
    }

    ctx.restore();

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL('image/png'),
          width: canvas.width,
          height: canvas.height,
          size: blob.size
        });
      }, 'image/png');
    });
  }

  // Core 8: Meme Generator
  async function generateMeme(imgElement, topText = '', bottomText = '', {
    fontSize = 44,
    fontColor = '#ffffff',
    strokeColor = '#000000',
    strokeWidth = 6
  } = {}) {
    const canvas = document.createElement('canvas');
    const w = imgElement.naturalWidth || imgElement.width;
    const h = imgElement.naturalHeight || imgElement.height;
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d');

    ctx.drawImage(imgElement, 0, 0);

    ctx.font = `900 ${fontSize}px Impact, sans-serif`;
    ctx.textAlign = 'center';
    ctx.fillStyle = fontColor;
    ctx.strokeStyle = strokeColor;
    ctx.lineWidth = strokeWidth;
    ctx.lineJoin = 'miter';
    ctx.miterLimit = 2;

    if (topText) {
      const topLines = topText.toUpperCase().split('\n');
      topLines.forEach((line, idx) => {
        const y = fontSize * (idx + 1) + 20;
        ctx.strokeText(line, w / 2, y);
        ctx.fillText(line, w / 2, y);
      });
    }

    if (bottomText) {
      const bottomLines = bottomText.toUpperCase().split('\n');
      bottomLines.reverse().forEach((line, idx) => {
        const y = h - 30 - idx * (fontSize * 1.1);
        ctx.strokeText(line, w / 2, y);
        ctx.fillText(line, w / 2, y);
      });
    }

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL('image/jpeg', 0.92),
          width: canvas.width,
          height: canvas.height,
          size: blob.size
        });
      }, 'image/jpeg', 0.92);
    });
  }

  // Core 9: Background Remover (Color/Luminance segmentation)
  async function removeBackground(imgElement, tolerance = 25, samplePoint = { x: 5, y: 5 }, replaceColor = null) {
    const canvas = document.createElement('canvas');
    const w = imgElement.naturalWidth || imgElement.width;
    const h = imgElement.naturalHeight || imgElement.height;
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(imgElement, 0, 0);

    const imgData = ctx.getImageData(0, 0, w, h);
    const data = imgData.data;

    // Sample background color at samplePoint
    const sampleIdx = (samplePoint.y * w + samplePoint.x) * 4;
    const bgR = data[sampleIdx];
    const bgG = data[sampleIdx + 1];
    const bgB = data[sampleIdx + 2];

    const tolSq = tolerance * tolerance * 3;

    for (let i = 0; i < data.length; i += 4) {
      const r = data[i];
      const g = data[i + 1];
      const b = data[i + 2];

      const distSq = (r - bgR) ** 2 + (g - bgG) ** 2 + (b - bgB) ** 2;

      if (distSq < tolSq) {
        if (replaceColor) {
          // Replace with chosen color
          data[i] = replaceColor.r;
          data[i + 1] = replaceColor.g;
          data[i + 2] = replaceColor.b;
          data[i + 3] = 255;
        } else {
          // Transparent
          data[i + 3] = 0;
        }
      }
    }

    ctx.putImageData(imgData, 0, 0);

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL('image/png'),
          width: w,
          height: h,
          size: blob.size
        });
      }, 'image/png');
    });
  }

  // Core 10: Blur Face / Redact Box
  async function applyRedactions(imgElement, rects = [], mode = 'blur', intensity = 20) {
    const canvas = document.createElement('canvas');
    const w = imgElement.naturalWidth || imgElement.width;
    const h = imgElement.naturalHeight || imgElement.height;
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(imgElement, 0, 0);

    rects.forEach(rect => {
      const rx = Math.max(0, Math.round(rect.x));
      const ry = Math.max(0, Math.round(rect.y));
      const rw = Math.min(w - rx, Math.round(rect.w));
      const rh = Math.min(h - ry, Math.round(rect.h));

      if (rw <= 0 || rh <= 0) return;

      if (mode === 'pixelate') {
        const blockSize = Math.max(4, Math.round(intensity));
        const subCanvas = document.createElement('canvas');
        subCanvas.width = Math.max(1, Math.floor(rw / blockSize));
        subCanvas.height = Math.max(1, Math.floor(rh / blockSize));
        const subCtx = subCanvas.getContext('2d');
        subCtx.imageSmoothingEnabled = false;

        subCtx.drawImage(canvas, rx, ry, rw, rh, 0, 0, subCanvas.width, subCanvas.height);
        ctx.imageSmoothingEnabled = false;
        ctx.drawImage(subCanvas, 0, 0, subCanvas.width, subCanvas.height, rx, ry, rw, rh);
      } else {
        // Gaussian blur
        ctx.save();
        ctx.beginPath();
        ctx.rect(rx, ry, rw, rh);
        ctx.clip();
        ctx.filter = `blur(${intensity}px)`;
        ctx.drawImage(canvas, 0, 0);
        ctx.restore();
      }
    });

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL('image/jpeg', 0.95),
          width: w,
          height: h,
          size: blob.size
        });
      }, 'image/jpeg', 0.95);
    });
  }

  // Core 11: Photo Filter Adjustments
  async function applyPhotoFilters(imgElement, {
    brightness = 100,
    contrast = 100,
    saturation = 100,
    blur = 0,
    grayscale = 0,
    sepia = 0,
    invert = 0,
    hueRotate = 0
  }) {
    const canvas = document.createElement('canvas');
    const w = imgElement.naturalWidth || imgElement.width;
    const h = imgElement.naturalHeight || imgElement.height;
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d');

    const filterStr = `brightness(${brightness}%) contrast(${contrast}%) saturate(${saturation}%) blur(${blur}px) grayscale(${grayscale}%) sepia(${sepia}%) invert(${invert}%) hue-rotate(${hueRotate}deg)`;
    ctx.filter = filterStr;
    ctx.drawImage(imgElement, 0, 0);

    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve({
          blob,
          canvas,
          dataUrl: canvas.toDataURL('image/jpeg', 0.95),
          width: w,
          height: h,
          size: blob.size
        });
      }, 'image/jpeg', 0.95);
    });
  }

  return {
    formatBytes,
    loadImage,
    downloadBlob,
    compressImage,
    resizeImage,
    cropImage,
    convertFormat,
    rotateAndFlip,
    upscaleImage,
    applyWatermark,
    generateMeme,
    removeBackground,
    applyRedactions,
    applyPhotoFilters
  };
})();
