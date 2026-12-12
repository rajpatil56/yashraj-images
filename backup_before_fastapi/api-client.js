/**
 * Yashraj Images & PDF API Client
 * Seamlessly routes processing to the local Node.js Sharp / PDF-Lib backend
 * with automatic fallback to client-side Web Workers & Canvas.
 */

const ApiClient = (() => {
  let serverAvailable = null;

  async function checkServer() {
    if (serverAvailable !== null) return serverAvailable;
    if (window.location.protocol === 'file:') {
      serverAvailable = false;
      return false;
    }
    try {
      const ctrl = new AbortController();
      const tid = setTimeout(() => ctrl.abort(), 1200);
      const res = await fetch('/api/health', { method: 'GET', signal: ctrl.signal });
      clearTimeout(tid);
      serverAvailable = res.ok;
    } catch (e) {
      serverAvailable = false;
    }
    return serverAvailable;
  }

  async function callApi(endpoint, formData) {
    const isOnline = await checkServer();
    if (!isOnline) return null;

    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        body: formData
      });

      if (!res.ok) {
        throw new Error(`API returned HTTP ${res.status}`);
      }

      const blob = await res.blob();
      const disposition = res.headers.get('content-disposition') || '';
      let filename = 'downloaded_file';
      const match = disposition.match(/filename="?([^"]+)"?/);
      if (match && match[1]) {
        filename = match[1];
      }

      return {
        blob,
        filename,
        originalSize: parseInt(res.headers.get('x-original-size')) || 0,
        compressedSize: parseInt(res.headers.get('x-compressed-size')) || blob.size,
        savingsPct: parseInt(res.headers.get('x-savings-percent')) || 0
      };
    } catch (err) {
      console.warn('Backend call failed, using client fallback:', err);
      return null;
    }
  }

  return {
    checkServer,
    callApi
  };
})();
