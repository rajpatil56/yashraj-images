/* Non-invasive multilingual UI controller for Yashraj Images.
 * Does NOT alter any PDF or Image processing logic.
 */
(function () {
  function initLangSwitcher() {
    document.querySelectorAll('.yri-lang-switcher').forEach(function (box) {
      var btn = box.querySelector('.yri-lang-btn');
      if (!btn || btn.dataset.yriBound === '1') return;
      btn.dataset.yriBound = '1';
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        var isOpen = box.classList.toggle('open');
        btn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
      });
    });

    document.addEventListener('click', function (e) {
      document.querySelectorAll('.yri-lang-switcher.open').forEach(function (box) {
        if (!box.contains(e.target)) {
          box.classList.remove('open');
          var btn = box.querySelector('.yri-lang-btn');
          if (btn) btn.setAttribute('aria-expanded', 'false');
        }
      });
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        document.querySelectorAll('.yri-lang-switcher.open').forEach(function (box) {
          box.classList.remove('open');
          var btn = box.querySelector('.yri-lang-btn');
          if (btn) btn.setAttribute('aria-expanded', 'false');
        });
      }
    });
  }

  function translateRuntimeText(text, cfg) {
    if (!text || typeof text !== 'string' || !cfg || cfg.lang === 'en') return text;
    var map = cfg.runtime_map || {};
    var trimmed = text.trim();
    if (map[trimmed]) return map[trimmed];
    return text;
  }

  function initRuntimeI18n() {
    var cfgEl = document.getElementById('yri-i18n-cfg');
    if (!cfgEl) return;
    var cfg = null;
    try {
      cfg = JSON.parse(cfgEl.textContent || '{}');
    } catch (_) {
      return;
    }
    if (!cfg || !cfg.lang || cfg.lang === 'en') return;

    // Non-invasive wrap of window.showToast for runtime messages without modifying tool JS
    if (typeof window.showToast === 'function' && !window.showToast.__yriWrapped) {
      var origShowToast = window.showToast;
      var wrapped = function (msg, type) {
        return origShowToast(translateRuntimeText(msg, cfg), type);
      };
      wrapped.__yriWrapped = true;
      window.showToast = wrapped;
    }

    // Observe dynamic status headings if tool scripts update them at runtime
    var ids = ['processingTitle', 'processingSubtitle', 'successMessage'];
    ids.forEach(function (id) {
      var el = document.getElementById(id);
      if (!el) return;
      var obs = new MutationObserver(function () {
        var next = translateRuntimeText(el.textContent, cfg);
        if (next && next !== el.textContent) {
          el.textContent = next;
        }
      });
      obs.observe(el, { childList: true, characterData: true, subtree: true });
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      initLangSwitcher();
      initRuntimeI18n();
    });
  } else {
    initLangSwitcher();
    initRuntimeI18n();
  }
})();
