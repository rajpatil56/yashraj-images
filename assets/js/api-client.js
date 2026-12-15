/**
 * Yashraj Images & PDF API Client - FastAPI Integration
 * Centralized API routing, async job orchestration, and upload validation.
 */

var ApiClient = window.ApiClient = (() => {
  // Single centralized backend API base URL (Instabox Docker backend via Cloudflare HTTPS tunnel)
  const DEFAULT_API_BASE_URL = 'https://behind-gone-classification-whilst.trycloudflare.com';
  const MAX_UPLOAD_BYTES = 100 * 1024 * 1024; // 100 MB (matches Nginx & FastAPI limits)
  const LARGE_ASYNC_THRESHOLD_BYTES = 10 * 1024 * 1024; // 10 MB -> use Celery async jobs
  const HEALTH_CACHE_TTL_MS = 30000;

  // Heavy PDF/document endpoints dispatched through /api/jobs/create + polling
  const ASYNC_JOB_TASKS = new Set([
    'ocr', 'ocr-pdf',
    'pdf-to-word', 'word-to-pdf',
    'pdf-to-powerpoint', 'powerpoint-to-pdf',
    'pdf-to-excel', 'excel-to-pdf',
    'pdf-to-pdfa', 'convert-pdf-to-pdfa',
    'html-to-pdf',
    'repair', 'repair-pdf'
  ]);

  let serverAvailable = null;
  let lastHealthCheckAt = 0;

  function getApiBase() {
    if (typeof window !== 'undefined' && window.API_BASE_URL) {
      return String(window.API_BASE_URL).trim().replace(/\/+$/, '');
    }
    if (typeof document !== 'undefined') {
      const meta = document.querySelector('meta[name="yashraj-api-base"]');
      if (meta && meta.content && meta.content.trim()) {
        return meta.content.trim().replace(/\/+$/, '');
      }
    }
    if (typeof window !== 'undefined' && window.location && window.location.protocol.startsWith('http')) {
      const host = (window.location.hostname || '').toLowerCase();
      const port = window.location.port || '';
      if ((host === 'localhost' || host === '127.0.0.1') && (port === '8000' || port === '80' || port === '')) {
        return '';
      }
    }
    return DEFAULT_API_BASE_URL;
  }

  function buildUrl(path) {
    if (typeof path === 'string' && (path.startsWith('http://') || path.startsWith('https://'))) {
      return path;
    }
    const base = getApiBase();
    const cleanPath = String(path || '').startsWith('/') ? String(path) : '/' + String(path || '');
    return `${base}${cleanPath}`;
  }

  function getFormDataUploadBytes(formData) {
    if (!(formData instanceof FormData)) return 0;
    const seen = new Set();
    let total = 0;
    for (const [, value] of formData.entries()) {
      if (value instanceof Blob) {
        const key = `${value.name || 'blob'}:${value.size}:${value.type || ''}`;
        if (!seen.has(key)) {
          seen.add(key);
          total += value.size || 0;
        }
      }
    }
    return total;
  }

  function validateUploadSize(formData) {
    if (!(formData instanceof FormData)) return 0;
    let total = 0;
    const seen = new Set();
    for (const [, value] of formData.entries()) {
      if (value instanceof Blob) {
        if (value.size > MAX_UPLOAD_BYTES) {
          throw new Error(`File "${value.name || 'upload'}" exceeds the 100 MB upload limit.`);
        }
        const key = `${value.name || 'blob'}:${value.size}:${value.type || ''}`;
        if (!seen.has(key)) {
          seen.add(key);
          total += value.size || 0;
        }
      }
    }
    if (total > MAX_UPLOAD_BYTES) {
      throw new Error('Total upload size exceeds the 100 MB backend limit.');
    }
    return total;
  }

  function closeProcessingModalWithError(message) {
    if (typeof document !== 'undefined') {
      const pModal = document.getElementById('processingModal');
      if (pModal && pModal.classList.contains('active')) {
        pModal.classList.remove('active');
      }
    }
    if (typeof showToast === 'function' && message) {
      showToast(message, 'error');
    }
  }

  function updateProgressUI(pct) {
    if (typeof document === 'undefined' || typeof pct !== 'number') return;
    const pBar = document.getElementById('processingProgressFill') || document.getElementById('procBar');
    if (pBar) pBar.style.width = `${pct}%`;
    const pPct = document.getElementById('procPct');
    if (pPct) pPct.textContent = `${Math.round(pct)}%`;
  }

  async function apiFetch(endpoint, options = {}) {
    if (options && options.body instanceof FormData) {
      validateUploadSize(options.body);
    }
    const targetUrl = buildUrl(endpoint);
    return await fetch(targetUrl, options);
  }

  async function checkServer() {
    const now = Date.now();
    if (serverAvailable === true && (now - lastHealthCheckAt) < HEALTH_CACHE_TTL_MS) {
      return true;
    }
    try {
      const ctrl = new AbortController();
      const tid = setTimeout(() => ctrl.abort(), 15000);
      const res = await fetch(buildUrl('/api/health'), { method: 'GET', signal: ctrl.signal });
      clearTimeout(tid);
      if (res.ok) {
        serverAvailable = true;
        lastHealthCheckAt = Date.now();
        return true;
      }
    } catch (e) {
      if (typeof window !== 'undefined' && window.location && window.location.protocol === 'http:') {
        try {
          const ctrl = new AbortController();
          const tid = setTimeout(() => ctrl.abort(), 3000);
          const res = await fetch('http://127.0.0.1:8000/api/health', { method: 'GET', signal: ctrl.signal });
          clearTimeout(tid);
          if (res.ok) {
            window.API_BASE_URL = 'http://127.0.0.1:8000';
            serverAvailable = true;
            lastHealthCheckAt = Date.now();
            return true;
          }
        } catch (_) {}
      }
    }
    serverAvailable = false;
    lastHealthCheckAt = Date.now();
    closeProcessingModalWithError('Processing server is unavailable. Please ensure the backend service is running.');
    return false;
  }

  function autoCollectDomParams(formData) {
    // Collect Compression Options
    const activeTab = document.querySelector('.option-tab.active');
    if (activeTab && activeTab.getAttribute('data-lvl') && !formData.has('level')) {
      formData.append('level', activeTab.getAttribute('data-lvl'));
    }
    const compressSlider = document.getElementById('compressSlider');
    if (compressSlider && !formData.has('target_percent')) {
      formData.append('target_percent', compressSlider.value);
    }

    // Collect Passwords
    const protectPass = document.getElementById('protectPass');
    if (protectPass && protectPass.value && !formData.has('password') && !formData.has('user_password')) {
      formData.append('password', protectPass.value.trim());
    }
    const unlockPass = document.getElementById('unlockPass');
    if (unlockPass && unlockPass.value && !formData.has('password')) {
      formData.append('password', unlockPass.value.trim());
    }

    // Collect Split Ranges & Modes
    const splitRanges = document.getElementById('splitRanges') || document.getElementById('rangesInput');
    if (splitRanges && splitRanges.value && !formData.has('ranges')) {
      formData.append('ranges', splitRanges.value.trim());
    }
    const fixedRange = document.getElementById('fixedRange') || document.getElementById('fixedInterval');
    if (fixedRange && fixedRange.value && !formData.has('fixed_range')) {
      formData.append('fixed_range', fixedRange.value.trim());
    }
    const splitModeRadio = document.querySelector('input[name="split_mode"]:checked');
    if (splitModeRadio && !formData.has('split_mode')) {
      formData.append('split_mode', splitModeRadio.value);
    }

    // Collect Split Ranges
    const splitFrom = document.getElementById('splitRangeFrom') || document.getElementById('splitFrom');
    if (splitFrom && splitFrom.value && !formData.has('from_page')) {
      formData.append('from_page', splitFrom.value.trim());
    }
    const splitTo = document.getElementById('splitRangeTo') || document.getElementById('splitTo');
    if (splitTo && splitTo.value && !formData.has('to_page')) {
      formData.append('to_page', splitTo.value.trim());
    }

    // Collect DPI and Conversions
    const dpiInput = document.getElementById('dpiSelect') || document.getElementById('dpiInput') || document.getElementById('dpi');
    if (dpiInput && dpiInput.value && !formData.has('dpi')) {
      formData.append('dpi', dpiInput.value);
    }
    const ocrLang = document.getElementById('ocrLang') || document.getElementById('ocrLanguage');
    if (ocrLang && ocrLang.value && !formData.has('lang')) {
      formData.append('lang', ocrLang.value);
    }

    // Collect Watermark
    const wmText = document.getElementById('watermarkTextInput') || document.getElementById('wmText');
    if (wmText && wmText.value && !formData.has('text')) {
      formData.append('text', wmText.value.trim());
    }
    const wmOpacity = document.getElementById('watermarkOpacity') || document.getElementById('wmOpacity');
    if (wmOpacity && wmOpacity.value && !formData.has('opacity')) {
      formData.append('opacity', wmOpacity.value.trim());
    }
    const wmRotation = document.getElementById('watermarkRotation') || document.getElementById('wmRotation');
    if (wmRotation && wmRotation.value && !formData.has('rotation')) {
      formData.append('rotation', wmRotation.value.trim());
    }

    // Collect Signer
    const signerName = document.getElementById('signerName') || document.getElementById('signName');
    if (signerName && signerName.value && !formData.has('signer_name')) {
      formData.append('signer_name', signerName.value.trim());
    }

    // Collect Redact
    const redactText = document.getElementById('redactText') || document.getElementById('redactInput');
    if (redactText && redactText.value && !formData.has('target_text')) {
      formData.append('target_text', redactText.value.trim());
    }

    // Collect Page Numbers
    const pagePos = document.getElementById('pageNumberPos') || document.getElementById('pagePos');
    if (pagePos && pagePos.value && !formData.has('position')) {
      formData.append('position', pagePos.value);
    }

    // Collect Crop
    const cropLeft = document.getElementById('cropLeft');
    if (cropLeft && cropLeft.value && !formData.has('left')) {
      formData.append('left', cropLeft.value);
    }
    const cropTop = document.getElementById('cropTop');
    if (cropTop && cropTop.value && !formData.has('top')) {
      formData.append('top', cropTop.value);
    }
    const cropRight = document.getElementById('cropRight');
    if (cropRight && cropRight.value && !formData.has('right')) {
      formData.append('right', cropRight.value);
    }
    const cropBottom = document.getElementById('cropBottom');
    if (cropBottom && cropBottom.value && !formData.has('bottom')) {
      formData.append('bottom', cropBottom.value);
    }

    // Collect HTML / URL
    const htmlCode = document.getElementById('htmlCode');
    if (htmlCode && htmlCode.value && !formData.has('html')) {
      formData.append('html', htmlCode.value);
    }
    const urlInput = document.getElementById('urlInput');
    if (urlInput && urlInput.value && !formData.has('url')) {
      formData.append('url', urlInput.value.trim());
    }

    // If multiple PDF files were uploaded in window.loadedPdfFiles or similar
    if (window.loadedPdfFiles && Array.isArray(window.loadedPdfFiles) && window.loadedPdfFiles.length > 1) {
      if (!formData.has('files')) {
        window.loadedPdfFiles.forEach((fileObj, idx) => {
          formData.append('files', fileObj.blob || fileObj, fileObj.name || `file_${idx + 1}.pdf`);
        });
      }
    }
  }

  function extractPdfTaskType(endpoint) {
    const clean = String(endpoint || '').split('?')[0].replace(/\/+$/, '');
    const match = clean.match(/^\/api\/pdf\/([a-zA-Z0-9_-]+)$/);
    if (!match) return null;
    return match[1].toLowerCase().replace(/_/g, '-');
  }

  function buildJobFormData(taskType, sourceFormData) {
    const jobFd = new FormData();
    jobFd.append('task_type', taskType);

    const seenFiles = new Set();
    if (sourceFormData instanceof FormData) {
      for (const [key, value] of sourceFormData.entries()) {
        if (value instanceof Blob) {
          const dedupeKey = `${value.name || 'blob'}:${value.size}:${value.type || ''}`;
          if (!seenFiles.has(dedupeKey)) {
            seenFiles.add(dedupeKey);
            jobFd.append('files', value, value.name || 'upload.pdf');
          }
        } else if (key !== 'task_type') {
          jobFd.append(key, value);
        }
      }
    }
    return jobFd;
  }

  async function pollJob(jobId, onProgress) {
    const maxAttempts = 300; // Up to 5 minutes (matches Celery task_time_limit=300s)
    for (let attempt = 0; attempt < maxAttempts; attempt++) {
      await new Promise(r => setTimeout(r, attempt < 20 ? 500 : 1000));
      const res = await fetch(buildUrl(`/api/jobs/${jobId}/status`));
      if (!res.ok) continue;
      const data = await res.json();

      if (typeof onProgress === 'function' && typeof data.progress === 'number') {
        onProgress(data.progress);
      }

      if (data.status === 'completed') {
        const dlRes = await fetch(buildUrl(`/api/jobs/${jobId}/download`));
        if (!dlRes.ok) throw new Error('Failed to retrieve completed job artifact.');
        const blob = await dlRes.blob();
        const meta = data.meta || {};
        return {
          blob,
          filename: data.output_filename || 'processed_document.pdf',
          originalSize: meta.originalSize || 0,
          compressedSize: meta.compressedSize || blob.size,
          savingsPct: meta.savingsPct || 0,
          savedBytes: meta.savedBytes !== undefined ? meta.savedBytes : Math.max(0, (meta.originalSize || 0) - blob.size),
          alreadyOptimized: !!meta.alreadyOptimized,
          message: meta.message || ''
        };
      } else if (data.status === 'failed') {
        throw new Error(data.error || 'Server-side task processing failed.');
      }
    }
    throw new Error('Task processing timed out. Please retry.');
  }

  async function callApi(endpoint, formData) {
    const isOnline = await checkServer();
    if (!isOnline) {
      const msg = `Yashraj Backend API is not reachable at ${getApiBase() || window.location.origin}. Please try again shortly.`;
      closeProcessingModalWithError(msg);
      throw new Error(msg);
    }

    if (formData instanceof FormData) {
      autoCollectDomParams(formData);
    }

    try {
      const totalBytes = validateUploadSize(formData);
      const pdfTaskType = extractPdfTaskType(endpoint);
      const shouldUseAsyncJob = !!(
        pdfTaskType &&
        (
          (ASYNC_JOB_TASKS.has(pdfTaskType) && (pdfTaskType !== 'html-to-pdf' || totalBytes > 0)) ||
          (totalBytes >= LARGE_ASYNC_THRESHOLD_BYTES &&
            pdfTaskType !== 'compare' &&
            pdfTaskType !== 'compare-pdf' &&
            pdfTaskType !== 'scan' &&
            pdfTaskType !== 'scan-pdf')
        )
      );

      const targetUrl = shouldUseAsyncJob ? buildUrl('/api/jobs/create') : buildUrl(endpoint);
      const requestBody = shouldUseAsyncJob ? buildJobFormData(pdfTaskType, formData) : formData;

      const res = await fetch(targetUrl, {
        method: 'POST',
        body: requestBody
      });

      if (!res.ok) {
        let errorMsg = `Server error (HTTP ${res.status})`;
        try {
          const errData = await res.json();
          errorMsg = errData.message || errData.detail || errorMsg;
        } catch (_) {}

        closeProcessingModalWithError(errorMsg);
        throw new Error(errorMsg);
      }

      const contentType = res.headers.get('content-type') || '';

      // Handle Background Job JSON (both async job creation & server-queued tasks)
      if (contentType.includes('application/json')) {
        const json = await res.json();
        if (json.job_id) {
          return await pollJob(json.job_id, updateProgressUI);
        }
      }

      // Direct Binary Response
      const blob = await res.blob();
      const disposition = res.headers.get('content-disposition') || '';
      let filename = 'processed_document.pdf';
      const match = disposition.match(/filename="?([^"]+)"?/);
      if (match && match[1]) {
        filename = match[1];
      }

      const origSz = parseInt(res.headers.get('x-original-size')) || 0;
      const compSz = parseInt(res.headers.get('x-compressed-size')) || blob.size;
      const savedBytesHeader = res.headers.get('x-saved-bytes');
      const savedBytes = savedBytesHeader !== null ? parseInt(savedBytesHeader) : Math.max(0, origSz - compSz);
      return {
        blob,
        filename,
        headers: res.headers,
        matchPercentage: res.headers.get('x-match-percentage') !== null ? parseFloat(res.headers.get('x-match-percentage')) : null,
        differencesCount: res.headers.get('x-differences-count') !== null ? parseInt(res.headers.get('x-differences-count')) : 0,
        originalSize: origSz,
        compressedSize: compSz,
        savingsPct: parseFloat(res.headers.get('x-savings-percent')) || 0,
        savedBytes: savedBytes,
        alreadyOptimized: res.headers.get('x-already-optimized') === 'true',
        message: res.headers.get('x-compress-message') || ''
      };
    } catch (err) {
      closeProcessingModalWithError(err.message);
      throw err;
    }
  }

  return {
    DEFAULT_API_BASE_URL,
    MAX_UPLOAD_BYTES,
    getApiBase,
    buildUrl,
    apiFetch,
    validateUploadSize,
    checkServer,
    callApi,
    pollJob
  };
})();
