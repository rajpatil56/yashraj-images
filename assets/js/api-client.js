/**
 * Yashraj Images & PDF API Client - FastAPI Integration
 * Handles genuine server-side PDF processing and background job orchestration.
 */

var ApiClient = window.ApiClient = (() => {
  let serverAvailable = null;

  function getApiBase() {
    if (typeof window !== 'undefined' && window.API_BASE_URL) {
      return window.API_BASE_URL.replace(/\/+$/, '');
    }
    if (typeof window !== 'undefined' && window.location && window.location.protocol.startsWith('http')) {
      if (window.location.port === '8000') {
        return '';
      }
      const host = window.location.hostname || '127.0.0.1';
      return `${window.location.protocol}//${host}:8000`;
    }
    return 'http://127.0.0.1:8000';
  }

  function buildUrl(path) {
    if (path.startsWith('http://') || path.startsWith('https://')) {
      return path;
    }
    const base = getApiBase();
    const cleanPath = path.startsWith('/') ? path : '/' + path;
    return `${base}${cleanPath}`;
  }

  async function checkServer() {
    if (serverAvailable === true) return true;
    try {
      const ctrl = new AbortController();
      const tid = setTimeout(() => ctrl.abort(), 3000);
      const res = await fetch(buildUrl('/api/health'), { method: 'GET', signal: ctrl.signal });
      clearTimeout(tid);
      if (res.ok) {
        serverAvailable = true;
        return true;
      }
    } catch (e) {
      // Try fallback direct localhost:8000
      try {
        const ctrl = new AbortController();
        const tid = setTimeout(() => ctrl.abort(), 3000);
        const res = await fetch('http://127.0.0.1:8000/api/health', { method: 'GET', signal: ctrl.signal });
        clearTimeout(tid);
        if (res.ok) {
          window.API_BASE_URL = 'http://127.0.0.1:8000';
          serverAvailable = true;
          return true;
        }
      } catch (_) {}
    }
    serverAvailable = false;
    if (typeof document !== 'undefined') {
      const pModal = document.getElementById('processingModal');
      if (pModal && pModal.classList.contains('active')) {
        pModal.classList.remove('active');
        if (typeof showToast === 'function') {
          showToast('Processing server is unavailable. Please ensure the backend service is running.', 'error');
        }
      }
    }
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

  async function pollJob(jobId, onProgress) {
    const maxAttempts = 120; // 60 seconds
    for (let attempt = 0; attempt < maxAttempts; attempt++) {
      await new Promise(r => setTimeout(r, 500));
      const res = await fetch(buildUrl(`/api/jobs/${jobId}/status`));
      if (!res.ok) continue;
      const data = await res.json();
      
      if (typeof onProgress === 'function' && typeof data.progress === 'number') {
        onProgress(data.progress);
      }

      if (data.status === 'completed') {
        // Download result
        const dlRes = await fetch(buildUrl(`/api/jobs/${jobId}/download`));
        if (!dlRes.ok) throw new Error('Failed to retrieve completed job artifact.');
        const blob = await dlRes.blob();
        return {
          blob,
          filename: data.output_filename || 'processed_document.pdf',
          originalSize: data.meta ? data.meta.originalSize : 0,
          compressedSize: data.meta ? data.meta.compressedSize : blob.size,
          savingsPct: data.meta ? data.meta.savingsPct : 0,
          savedBytes: data.meta ? data.meta.savedBytes : Math.max(0, (data.meta ? data.meta.originalSize : 0) - blob.size),
          alreadyOptimized: data.meta ? !!data.meta.alreadyOptimized : false,
          message: data.meta ? (data.meta.message || '') : ''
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
      const msg = 'Yashraj PDF Cloud Backend is not reachable at http://127.0.0.1:8000. Please ensure the backend server is running.';
      if (typeof showToast === 'function') showToast(msg, 'error');
      const pModal = document.getElementById('processingModal');
      if (pModal) pModal.classList.remove('active');
      throw new Error(msg);
    }

    // Auto-inject missing parameters from DOM
    if (formData instanceof FormData) {
      autoCollectDomParams(formData);
    }

    try {
      const targetUrl = buildUrl(endpoint);
      const res = await fetch(targetUrl, {
        method: 'POST',
        body: formData
      });

      // Handle Error Responses cleanly
      if (!res.ok) {
        let errorMsg = `Server error (HTTP ${res.status})`;
        try {
          const errData = await res.json();
          errorMsg = errData.message || errData.detail || errorMsg;
        } catch (_) {}

        const pModal = document.getElementById('processingModal');
        if (pModal) pModal.classList.remove('active');
        if (typeof showToast === 'function') {
          showToast(errorMsg, 'error');
        }
        throw new Error(errorMsg);
      }

      const contentType = res.headers.get('content-type') || '';

      // Check if response is a Background Job JSON
      if (contentType.includes('application/json')) {
        const json = await res.json();
        if (json.job_id) {
          const pBar = document.getElementById('processingProgressFill') || document.getElementById('procBar');
          return await pollJob(json.job_id, (pct) => {
            if (pBar) pBar.style.width = `${pct}%`;
          });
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
      const pModal = document.getElementById('processingModal');
      if (pModal) pModal.classList.remove('active');
      if (typeof showToast === 'function') {
        showToast(err.message, 'error');
      }
      throw err;
    }
  }

  return {
    checkServer,
    callApi,
    pollJob
  };
})();
