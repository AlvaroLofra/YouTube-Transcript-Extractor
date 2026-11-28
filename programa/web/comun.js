// Utilidades compartidas por index.html y lector.html.
// Mantiene vivo el programa mientras haya una página abierta (/api/ping cada 30 s)
// y avisa si se ha cerrado (botón «Cerrar programa» o autocierre).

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

const fileUrl = (root, folder, name, sub) => '/file?' + new URLSearchParams(
  Object.assign({ root: String(root || 0), folder, name }, sub ? { sub } : {}));

function showClosed(message) {
  let box = $('closed-banner');
  if (!box) {
    box = el('div', { id: 'closed-banner', className: 'closed', role: 'status' });
    document.body.append(box);
  }
  box.textContent = message || 'El programa está cerrado. Para seguir, vuelve a abrir «Transcribir video de YouTube».';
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
  showClosed('Programa cerrado. Ya puedes cerrar esta pestaña. Para volver a usarlo, abre «Transcribir video de YouTube».');
  document.querySelectorAll('button, input').forEach(e => { e.disabled = true; });
}
document.addEventListener('click', e => { if (e.target.closest('[data-quit]')) quitProgram(); });
