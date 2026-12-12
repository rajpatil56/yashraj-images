/**
 * Yashraj Images & PDF Suite - Pure Client-Side Local PDF Engine
 * Genuine local file manipulation using PDFLib, PDF.js, and JSZip.
 * Independent of FastAPI and Stirling-PDF.
 */

var PDFCore = window.PDFCore = (() => {
  // Utility: format bytes
  function formatBytes(bytes, decimals = 1) {
    if (!bytes || bytes === 0) return '0 B';
    const k = 1024;
    const dm = decimals < 0 ? 0 : decimals;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
  }

  // Utility: download a Blob
  function downloadBlob(blob, filename = 'document.pdf') {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => {
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }, 200);
  }

  // Safe helper to extract ArrayBuffer from Blob/File/Uint8Array
  async function toArrayBuffer(input) {
    if (!input) throw new Error('No PDF data provided');
    if (input instanceof ArrayBuffer) return input;
    if (input instanceof Uint8Array) return input.buffer;
    if (input instanceof Blob) return await input.arrayBuffer();
    if (typeof input === 'string') {
      const resp = await fetch(input);
      return await resp.arrayBuffer();
    }
    throw new Error('Unsupported PDF input type');
  }

  // Helper to convert any image Blob (webp/gif/svg/etc.) to JPEG data URL
  async function imageBlobToJpegArrayBuffer(imageBlob) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      const url = URL.createObjectURL(imageBlob);
      img.onload = () => {
        URL.revokeObjectURL(url);
        const canvas = document.createElement('canvas');
        canvas.width = img.naturalWidth || img.width || 800;
        canvas.height = img.naturalHeight || img.height || 600;
        const ctx = canvas.getContext('2d');
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0);
        canvas.toBlob(async (blob) => {
          if (!blob) {
            reject(new Error('Canvas image conversion failed'));
            return;
          }
          resolve(await blob.arrayBuffer());
        }, 'image/jpeg', 0.92);
      };
      img.onerror = (err) => {
        URL.revokeObjectURL(url);
        reject(err);
      };
      img.src = url;
    });
  }

  // 1. LOCAL MERGE PDF (No FastAPI, No Stirling-PDF)
  // Fix multiple PDF selection, two selected PDFs = exactly one merged PDF, preserves order
  async function mergePDFs(filesList) {
    if (!window.PDFLib) {
      throw new Error('PDFLib engine is not loaded');
    }
    const list = Array.isArray(filesList) ? filesList : [filesList];
    if (list.length === 0) {
      throw new Error('No PDF files provided for merging');
    }

    const mergedDoc = await window.PDFLib.PDFDocument.create();

    for (let i = 0; i < list.length; i++) {
      const item = list[i];
      const blob = (item instanceof Blob) ? item : (item && item.file ? item.file : null);
      if (!blob) continue;

      const ab = await toArrayBuffer(blob);
      const doc = await window.PDFLib.PDFDocument.load(ab, { ignoreEncryption: true });
      const pageIndices = doc.getPageIndices();
      const pages = await mergedDoc.copyPages(doc, pageIndices);
      pages.forEach(p => mergedDoc.addPage(p));
    }

    if (mergedDoc.getPageCount() === 0) {
      throw new Error('Failed to merge pages from selected documents');
    }

    const mergedBytes = await mergedDoc.save();
    const resultBlob = new Blob([mergedBytes], { type: 'application/pdf' });
    return {
      blob: resultBlob,
      pageCount: mergedDoc.getPageCount(),
      size: resultBlob.size,
      filename: 'merged_document.pdf'
    };
  }

  // 2. LOCAL SPLIT PDF (No FastAPI, No Stirling-PDF)
  // Selecting pages 1-2 produces exactly two pages, exactly one document, correct numbering
  async function splitPDF(pdfBlob, mode = 'range', fromPage = 1, toPage = 2) {
    if (!window.PDFLib) {
      throw new Error('PDFLib engine is not loaded');
    }
    const ab = await toArrayBuffer(pdfBlob);
    const srcDoc = await window.PDFLib.PDFDocument.load(ab, { ignoreEncryption: true });
    const totalPages = srcDoc.getPageCount();

    if (totalPages === 0) {
      throw new Error('PDF document contains no pages');
    }

    if (mode === 'extract_all') {
      // Extract each page as an independent PDF packaged in a ZIP archive
      if (typeof JSZip === 'undefined') {
        throw new Error('JSZip engine not loaded for multi-page extraction');
      }
      const zip = new JSZip();
      for (let i = 0; i < totalPages; i++) {
        const singleDoc = await window.PDFLib.PDFDocument.create();
        const [copied] = await singleDoc.copyPages(srcDoc, [i]);
        singleDoc.addPage(copied);
        const singleBytes = await singleDoc.save();
        zip.file(`page_${i + 1}.pdf`, singleBytes);
      }
      const zipBlob = await zip.generateAsync({ type: 'blob' });
      return {
        blob: zipBlob,
        pageCount: totalPages,
        size: zipBlob.size,
        filename: 'split_pages.zip',
        isZip: true
      };
    }

    // Custom range mode (e.g. pages 1-2 -> exactly 2 pages in 1 PDF)
    const start = Math.max(1, Math.min(totalPages, parseInt(fromPage) || 1));
    const end = Math.max(start, Math.min(totalPages, parseInt(toPage) || start));

    const splitDoc = await window.PDFLib.PDFDocument.create();
    const indicesToCopy = [];
    for (let p = start - 1; p <= end - 1; p++) {
      indicesToCopy.push(p);
    }

    const copiedPages = await splitDoc.copyPages(srcDoc, indicesToCopy);
    copiedPages.forEach(p => splitDoc.addPage(p));

    const splitBytes = await splitDoc.save();
    const resultBlob = new Blob([splitBytes], { type: 'application/pdf' });

    return {
      blob: resultBlob,
      pageCount: splitDoc.getPageCount(),
      size: resultBlob.size,
      filename: `split_pages_${start}_to_${end}.pdf`,
      isZip: false
    };
  }

  // 3. LOCAL JPG TO PDF (No FastAPI, No Stirling-PDF)
  // Selecting two images = exactly two pages. Selecting three images = exactly three pages.
  async function imagesToPDF(imageItems) {
    if (!window.PDFLib) {
      throw new Error('PDFLib engine is not loaded');
    }
    const list = Array.isArray(imageItems) ? imageItems : [imageItems];
    if (list.length === 0) {
      throw new Error('No images provided for PDF conversion');
    }

    const doc = await window.PDFLib.PDFDocument.create();

    for (let i = 0; i < list.length; i++) {
      const item = list[i];
      const blob = (item instanceof Blob) ? item : (item && item.file ? item.file : null);
      if (!blob) continue;

      let ab = await blob.arrayBuffer();
      const isPng = blob.type === 'image/png' || (item.name && item.name.toLowerCase().endsWith('.png'));

      let embeddedImg;
      if (isPng) {
        try {
          embeddedImg = await doc.embedPng(ab);
        } catch (e) {
          const jpgAb = await imageBlobToJpegArrayBuffer(blob);
          embeddedImg = await doc.embedJpg(jpgAb);
        }
      } else {
        try {
          embeddedImg = await doc.embedJpg(ab);
        } catch (e) {
          const jpgAb = await imageBlobToJpegArrayBuffer(blob);
          embeddedImg = await doc.embedJpg(jpgAb);
        }
      }

      // Add exactly one page for this image, strictly preserving selection sequence
      const page = doc.addPage([embeddedImg.width, embeddedImg.height]);
      page.drawImage(embeddedImg, {
        x: 0,
        y: 0,
        width: embeddedImg.width,
        height: embeddedImg.height
      });
      const rot = (item && item.rotation) ? (item.rotation % 360) : 0;
      if (rot !== 0 && window.PDFLib && window.PDFLib.degrees) {
        page.setRotation(window.PDFLib.degrees(rot));
      }
    }

    if (doc.getPageCount() === 0) {
      throw new Error('Could not embed any images into PDF');
    }

    const pdfBytes = await doc.save();
    const resultBlob = new Blob([pdfBytes], { type: 'application/pdf' });

    return {
      blob: resultBlob,
      pageCount: doc.getPageCount(),
      size: resultBlob.size,
      filename: 'converted_images.pdf'
    };
  }

  // 4. LOCAL EDIT PDF (No FastAPI, No Stirling-PDF)
  // Applies real user additions (Text, Images, Shapes, Drawings) to the actual PDF
  async function editPDF(pdfBlob, elements = []) {
    if (!window.PDFLib) {
      throw new Error('PDFLib engine is not loaded');
    }
    const ab = await toArrayBuffer(pdfBlob);
    const doc = await window.PDFLib.PDFDocument.load(ab, { ignoreEncryption: true });
    const pages = doc.getPages();
    if (pages.length === 0) {
      throw new Error('PDF has no pages to edit');
    }

    const helvBold = await doc.embedFont(window.PDFLib.StandardFonts.HelveticaBold);
    const helvReg = await doc.embedFont(window.PDFLib.StandardFonts.Helvetica);

    // Apply each user element to target page
    for (const elem of elements) {
      const pageIdx = Math.max(0, Math.min(pages.length - 1, (elem.pageIndex || 0)));
      const page = pages[pageIdx];
      const { width, height } = page.getSize();

      if (elem.type === 'text') {
        const textStr = elem.text || 'Edited Text';
        const fontSize = elem.fontSize || 20;
        const font = elem.bold ? helvBold : helvReg;
        
        // Parse hex color (e.g. #e5322d)
        let r = 0.9, g = 0.2, b = 0.2;
        if (elem.color && elem.color.startsWith('#') && elem.color.length === 7) {
          r = parseInt(elem.color.slice(1, 3), 16) / 255;
          g = parseInt(elem.color.slice(3, 5), 16) / 255;
          b = parseInt(elem.color.slice(5, 7), 16) / 255;
        }

        const posX = elem.x !== undefined ? elem.x : width * 0.15;
        const posY = elem.y !== undefined ? elem.y : height * 0.75;

        page.drawText(textStr, {
          x: posX,
          y: posY,
          size: fontSize,
          font: font,
          color: window.PDFLib.rgb(r, g, b),
          opacity: elem.opacity !== undefined ? elem.opacity : 1.0
        });
      } else if (elem.type === 'image' && elem.imageBlob) {
        const imgAb = await toArrayBuffer(elem.imageBlob);
        const isPng = elem.imageBlob.type === 'image/png';
        let img;
        try {
          img = isPng ? await doc.embedPng(imgAb) : await doc.embedJpg(imgAb);
        } catch (e) {
          const jpgAb = await imageBlobToJpegArrayBuffer(elem.imageBlob);
          img = await doc.embedJpg(jpgAb);
        }
        const imgW = elem.width || 150;
        const imgH = elem.height || (imgW * (img.height / img.width));
        const posX = elem.x !== undefined ? elem.x : (width - imgW) / 2;
        const posY = elem.y !== undefined ? elem.y : (height - imgH) / 2;

        page.drawImage(img, {
          x: posX,
          y: posY,
          width: imgW,
          height: imgH
        });
      } else if (elem.type === 'shape') {
        const shapeType = elem.shape || 'rectangle';
        let r = 0.9, g = 0.2, b = 0.2;
        if (elem.color && elem.color.startsWith('#') && elem.color.length === 7) {
          r = parseInt(elem.color.slice(1, 3), 16) / 255;
          g = parseInt(elem.color.slice(3, 5), 16) / 255;
          b = parseInt(elem.color.slice(5, 7), 16) / 255;
        }

        const posX = elem.x !== undefined ? elem.x : width * 0.1;
        const posY = elem.y !== undefined ? elem.y : height * 0.5;
        const w = elem.width || 180;
        const h = elem.height || 80;

        if (shapeType === 'circle' || shapeType === 'ellipse') {
          page.drawEllipse({
            x: posX + w / 2,
            y: posY + h / 2,
            xScale: w / 2,
            yScale: h / 2,
            color: elem.fill ? window.PDFLib.rgb(r, g, b) : undefined,
            borderColor: window.PDFLib.rgb(r, g, b),
            borderWidth: elem.borderWidth || 3,
            opacity: elem.opacity || 0.85
          });
        } else if (shapeType === 'line') {
          page.drawLine({
            start: { x: posX, y: posY },
            end: { x: posX + w, y: posY + h },
            thickness: elem.borderWidth || 3,
            color: window.PDFLib.rgb(r, g, b),
            opacity: elem.opacity || 0.9
          });
        } else {
          // Default rectangle
          page.drawRectangle({
            x: posX,
            y: posY,
            width: w,
            height: h,
            color: elem.fill ? window.PDFLib.rgb(r, g, b) : undefined,
            borderColor: window.PDFLib.rgb(r, g, b),
            borderWidth: elem.borderWidth || 3,
            opacity: elem.opacity || 0.85
          });
        }
      } else if (elem.type === 'freehand' && elem.points && elem.points.length > 1) {
        let r = 0.9, g = 0.2, b = 0.2;
        if (elem.color && elem.color.startsWith('#') && elem.color.length === 7) {
          r = parseInt(elem.color.slice(1, 3), 16) / 255;
          g = parseInt(elem.color.slice(3, 5), 16) / 255;
          b = parseInt(elem.color.slice(5, 7), 16) / 255;
        }
        for (let pt = 0; pt < elem.points.length - 1; pt++) {
          const p1 = elem.points[pt];
          const p2 = elem.points[pt + 1];
          page.drawLine({
            start: { x: p1.x, y: p1.y },
            end: { x: p2.x, y: p2.y },
            thickness: elem.thickness || 3,
            color: window.PDFLib.rgb(r, g, b),
            opacity: 0.95
          });
        }
      }
    }

    const modifiedBytes = await doc.save();
    const resultBlob = new Blob([modifiedBytes], { type: 'application/pdf' });

    return {
      blob: resultBlob,
      size: resultBlob.size,
      filename: 'edited_document.pdf'
    };
  }

  // 5. LOCAL PDF TO IMAGES (No FastAPI, No Stirling-PDF)
  // Two-page PDF = 2 images in zip. Five-page PDF = 5 images in zip.
  async function pdfToImages(pdfBlob, dpiScale = 2.0, onProgress = null) {
    const ab = await toArrayBuffer(pdfBlob);
    let pdfDoc = null;

    if (window.pdfjsLib) {
      const loadingTask = window.pdfjsLib.getDocument({ data: ab });
      pdfDoc = await loadingTask.promise;
    } else {
      throw new Error('PDF.js rendering engine is not loaded');
    }

    const numPages = pdfDoc.numPages;
    if (numPages === 0) {
      throw new Error('No pages found in PDF document');
    }

    const pageImages = [];

    for (let i = 1; i <= numPages; i++) {
      if (onProgress) {
        onProgress(Math.round(((i - 1) / numPages) * 100), `Rendering page ${i} of ${numPages}`);
      }

      const page = await pdfDoc.getPage(i);
      const viewport = page.getViewport({ scale: dpiScale });
      const canvas = document.createElement('canvas');
      canvas.width = viewport.width;
      canvas.height = viewport.height;
      const ctx = canvas.getContext('2d');
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      await page.render({ canvasContext: ctx, viewport: viewport }).promise;

      const imgBlob = await new Promise(res => canvas.toBlob(res, 'image/jpeg', 0.92));
      pageImages.push({
        index: i,
        blob: imgBlob,
        filename: `page_${i}.jpg`
      });
    }

    if (numPages === 1) {
      // Single page document: return JPG directly
      return {
        blob: pageImages[0].blob,
        filename: 'page_1.jpg',
        isZip: false,
        imageCount: 1
      };
    }

    // Multi-page document: create clean ZIP with exactly 1 image per page
    if (typeof JSZip === 'undefined') {
      throw new Error('JSZip engine not loaded for ZIP packaging');
    }

    const zip = new JSZip();
    pageImages.forEach(img => {
      zip.file(img.filename, img.blob);
    });

    const zipBlob = await zip.generateAsync({ type: 'blob' });
    return {
      blob: zipBlob,
      filename: `pdf_pages_images.zip`,
      isZip: true,
      imageCount: numPages
    };
  }

  return {
    formatBytes,
    downloadBlob,
    toArrayBuffer,
    mergePDFs,
    splitPDF,
    imagesToPDF,
    editPDF,
    pdfToImages
  };
})();
