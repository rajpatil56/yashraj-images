/**
 * Yashraj Images - Core UI Interaction and Navigation Script
 * Pure Vanilla JavaScript ES6+
 */

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.option-tabs').forEach((group) => {
    group.querySelectorAll('.option-tab').forEach((tab) => {
      tab.setAttribute('type', 'button');
      tab.setAttribute('aria-pressed', tab.classList.contains('active') ? 'true' : 'false');

      tab.addEventListener('click', () => {
        group.querySelectorAll('.option-tab').forEach((option) => {
          const isActive = option === tab;
          option.classList.toggle('active', isActive);
          option.setAttribute('aria-pressed', String(isActive));
        });
      });
    });
  });

  // Mobile Hamburger Toggle
  const hamburgerBtn = document.querySelector('.menu--sm');
  const menuMain = document.querySelector('.menu__main');

  if (hamburgerBtn && menuMain) {
    hamburgerBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      menuMain.classList.toggle('mobile-open');
    });
  }

  // Dropdown toggle on click for mobile/touch
  const dropdownTriggers = document.querySelectorAll('.nav-has-dropdown > span');
  dropdownTriggers.forEach(trigger => {
    trigger.addEventListener('click', (e) => {
      e.stopPropagation();
      const parent = trigger.closest('.nav-has-dropdown');
      parent.classList.toggle('active');
    });
  });

  // Close dropdowns when clicking outside
  document.addEventListener('click', () => {
    document.querySelectorAll('.nav-has-dropdown.active').forEach(el => el.classList.remove('active'));
    if (menuMain) menuMain.classList.remove('mobile-open');
  });

  // Simulated Google Drive / Dropbox integration
  const gdriveBtn = document.getElementById('gdrive_file_selector');
  const dropboxBtn = document.getElementById('dropbox_file_selector');

  function openCloudModal(serviceName) {
    const modal = document.createElement('div');
    modal.className = 'processing-modal active';
    modal.innerHTML = `
      <div class="processing-card" style="text-align: left; max-width: 480px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 20px;">
          <h3 style="margin:0; font-size: 20px; font-weight:700;">Connect to ${serviceName}</h3>
          <button id="closeCloudModal" style="background:none; border:none; font-size:20px; cursor:pointer;">&times;</button>
        </div>
        <p style="font-size:14px; color:#666; margin-bottom:20px;">Select a simulated image from your ${serviceName} storage to edit immediately:</p>
        <div style="display:flex; flex-direction:column; gap:10px; margin-bottom:24px;">
          <div class="cloud-file-item" data-url="assets/img/sample/landscape.svg" style="padding:12px; border:1px solid #e1e4e8; border-radius:8px; cursor:pointer; display:flex; align-items:center; gap:12px; transition:all 0.15s;">
            <span style="font-size:24px;">🖼️</span>
            <div>
              <div style="font-weight:600; font-size:14px;">Demo_Sunset_Landscape.svg</div>
              <div style="font-size:12px; color:#888;">800 &times; 600 &bull; Cloud Photo</div>
            </div>
          </div>
          <div class="cloud-file-item" data-url="assets/img/sample/portrait.svg" style="padding:12px; border:1px solid #e1e4e8; border-radius:8px; cursor:pointer; display:flex; align-items:center; gap:12px; transition:all 0.15s;">
            <span style="font-size:24px;">👤</span>
            <div>
              <div style="font-weight:600; font-size:14px;">Demo_Portrait_ID.svg</div>
              <div style="font-size:12px; color:#888;">600 &times; 800 &bull; Portrait with ID</div>
            </div>
          </div>
        </div>
        <div style="text-align:right;">
          <button id="cancelCloudModal" class="btn-tool-action">Cancel</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);

    modal.querySelector('#closeCloudModal').onclick = () => document.body.removeChild(modal);
    modal.querySelector('#cancelCloudModal').onclick = () => document.body.removeChild(modal);

    modal.querySelectorAll('.cloud-file-item').forEach(item => {
      item.onclick = async () => {
        const url = item.dataset.url;
        document.body.removeChild(modal);
        if (window.onImageSelected) {
          try {
            const res = await fetch(url);
            const blob = await res.blob();
            const file = new File([blob], url.split('/').pop(), { type: blob.type || 'image/svg+xml' });
            window.onImageSelected(file);
          } catch (e) {
            window.onImageSelected(url);
          }
        }
      };
    });
  }

  if (gdriveBtn) gdriveBtn.addEventListener('click', (e) => { e.preventDefault(); openCloudModal('Google Drive'); });
  if (dropboxBtn) dropboxBtn.addEventListener('click', (e) => { e.preventDefault(); openCloudModal('Dropbox'); });
});

// Toast notification helper
function showToast(message, type = 'info') {
  let container = document.querySelector('.toast-container');
  if (!container) {
    container = document.createElement('div');
    container.className = 'toast-container';
    document.body.appendChild(container);
  }

  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `
    <span>${type === 'success' ? '✓' : type === 'error' ? '✕' : 'ℹ'}</span>
    <div>${message}</div>
  `;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(10px)';
    toast.style.transition = 'all 0.2s';
    setTimeout(() => {
      if (toast.parentNode) toast.parentNode.removeChild(toast);
    }, 200);
  }, 3500);
}
