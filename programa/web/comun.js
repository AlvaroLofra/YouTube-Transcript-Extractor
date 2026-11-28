// Utilidades compartidas por index.html y lector.html.
// Mantiene vivo el programa mientras haya una página abierta (/api/ping cada 30 s),
// gestiona el tema visual (auto / claro / oscuro) y avisa si el programa se ha cerrado.

const $ = id => document.getElementById(id);

function el(tag, props, ...kids) {
  const e = document.createElement(tag);
  Object.assign(e, props || {});
  e.append(...kids.filter(k => k !== null && k !== undefined && k !== false));
  return e;
}

const post = (url, data) => fetch(url, {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data || {}),
});

const fileUrl = (root, folder, name, sub, download) => '/file?' + new URLSearchParams(
  Object.assign({ root: String(root || 0), folder, name }, sub ? { sub } : {}, download ? { download: '1' } : {}));

const zipUrl = (root, folder) => '/api/download-zip?' + new URLSearchParams({ root: String(root || 0), folder });

function foldText(text) {
  return String(text || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
}

async function copyWithFeedback(btn, textOrFn, defaultLabel) {
  const orig = defaultLabel || btn.textContent;
  try {
    const txt = typeof textOrFn === 'function' ? await textOrFn() : textOrFn;
    await navigator.clipboard.writeText(txt);
    btn.textContent = '¡Copiado!';
  } catch {
    btn.textContent = 'No se pudo copiar';
  }
  setTimeout(() => { btn.textContent = orig; }, 1800);
}

// ---------------------------------------------------------------- tema claro / oscuro / automático
const THEMES = ['auto', 'light', 'dark'];
const THEME_LABELS = { auto: 'Tema: Auto', light: 'Tema: Claro', dark: 'Tema: Oscuro' };

function applyTheme(mode) {
  const valid = THEMES.includes(mode) ? mode : 'auto';
  if (valid === 'auto') delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = valid;
  try { localStorage.setItem('transcriptor-theme', valid); } catch {}
  document.querySelectorAll('[data-theme-toggle]').forEach(btn => {
    btn.textContent = THEME_LABELS[valid];
    btn.setAttribute('aria-label', 'Cambiar tema visual (' + THEME_LABELS[valid] + ')');
  });
}

(function initTheme() {
  let saved = 'auto';
  try { saved = localStorage.getItem('transcriptor-theme') || 'auto'; } catch {}
  applyTheme(saved);
  document.addEventListener('click', e => {
    if (!e.target.closest('[data-theme-toggle]')) return;
    let cur = 'auto';
    try { cur = localStorage.getItem('transcriptor-theme') || 'auto'; } catch {}
    const next = THEMES[(THEMES.indexOf(cur) + 1) % THEMES.length];
    applyTheme(next);
  });
})();

// ---------------------------------------------------------------- latido y cierre
function showClosed(message) {
  let box = $('closed-banner');
  if (!box) {
    box = el('div', { id: 'closed-banner', className: 'closed', role: 'status' });
    document.body.append(box);
  }
  box.textContent = message || 'El programa está cerrado. Para seguir, vuelve a abrirlo.';
}

(function heartbeat() {
  let fails = 0;
  async function beat() {
    try {
      const r = await fetch('/api/ping', { cache: 'no-store' });
      if (!r.ok) throw new Error();
      fails = 0;
      const box = $('closed-banner');
      if (box) box.remove();
    } catch {
      if (++fails >= 2) showClosed();
    }
  }
  setInterval(beat, 30000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) beat(); });
})();

async function quitProgram() {
  if (window.transcribing && !confirm('Hay una transcripción en marcha. ¿Cerrar el programa de todas formas?')) return;
  try { await post('/api/shutdown'); } catch { /* ya estaba cerrado */ }
  showClosed('Programa cerrado. Ya puedes cerrar esta pestaña. Para volver a usarlo, ábrelo otra vez.');
  document.querySelectorAll('button, input, select, textarea').forEach(e => { e.disabled = true; });
}
document.addEventListener('click', e => { if (e.target.closest('[data-quit]')) quitProgram(); });
