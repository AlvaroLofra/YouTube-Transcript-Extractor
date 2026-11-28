// Lógica de la página principal (index.html): transcribir, cola, biblioteca y ajustes.
// Va aparte para que index.html no pase del tamaño acordado en D-13/D-14. Usa las utilidades de comun.js.

const FILE_LABELS = {
  con_tiempos:'Con tiempos (.txt)', sin_tiempos:'Sin tiempos (.txt)', md:'Markdown',
  docx:'Word (.docx)', srt:'SRT', vtt:'VTT', json:'Datos JSON', descripcion:'Descripción',
};
const OPTIONS = [
  ['md', 'Markdown (.md)', 'Para tus notas (Obsidian, Notion): índice y enlaces a cada minuto del vídeo.'],
  ['docx', 'Documento Word (.docx)', 'Listo para abrir en Word, LibreOffice o Google Docs, con capítulos navegables.'],
  ['capitulos', 'Un archivo por capítulo', 'Cada capítulo en su propio .txt, en la subcarpeta capitulos.'],
  ['srt', 'Subtítulos SRT', 'Para reproductores y editores de vídeo.'],
  ['vtt', 'Subtítulos VTT', 'Como SRT, en el formato que usan las webs.'],
  ['json', 'Datos JSON', 'Todo en bruto (frases, capítulos, fecha, vistas), para otros programas.'],
  ['descripcion', 'Descripción del vídeo', 'El texto que el autor puso debajo del vídeo.'],
];
const TRANSLATE_TARGETS = [
  ['', 'Sin traducir'], ['es', 'Español (es)'], ['en', 'Inglés (en)'], ['fr', 'Francés (fr)'],
  ['de', 'Alemán (de)'], ['pt', 'Portugués (pt)'], ['it', 'Italiano (it)'],
];
const STEPS = ['Leyendo datos del vídeo', 'Descargando la transcripción', 'Buscando capítulos', 'Guardando archivos'];
const state = {
  id: '', preview: null, dest: 0, defaultPath: '', isCustomDefault: false,
  result: null, cfg: null, batchMode: false, activeJobId: '', activeJobVideoId: '',
  libItems: [], pendingDestRoot: null, pendingResetDest: false, pendingDelete: null,
};
window.transcribing = false;

// Mismas reglas que extractor.extract_video_id: solo enlaces de YouTube, incluye /live/, sin recortar IDs largos.
const YT_HOSTS = ['youtube.com', 'youtu.be', 'youtube-nocookie.com'];
function videoId(text) {
  text = text.trim();
  if (/^[A-Za-z0-9_-]{11}$/.test(text)) return text;
  try {
    const u = new URL(text.includes('://') ? text : 'https://' + text);
    const host = u.hostname.toLowerCase();
    if (!YT_HOSTS.some(d => host === d || host.endsWith('.' + d))) return '';
    const m = host === 'youtu.be'
      ? u.pathname.match(/^\/([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])/)
      : (u.pathname + '?' + u.search.slice(1)).match(/(?:[?&]v=|^\/v\/|^\/embed\/|^\/shorts\/|^\/live\/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])/);
    return m ? m[1] : '';
  } catch { return ''; }
}
const fmtViews = n => n == null ? '' : n >= 1e6 ? (n / 1e6).toLocaleString('es', { maximumFractionDigits:1 }) + ' M'
  : n >= 1e3 ? Math.round(n / 1e3).toLocaleString('es') + ' mil' : n.toLocaleString('es');
const fmtDate = iso => { if (!iso) return ''; const d = new Date(iso + 'T12:00:00');
  return isNaN(d) ? iso : d.toLocaleDateString('es', { day:'numeric', month:'short', year:'numeric' }); };
const fmtDuration = s => { if (!s) return ''; const h = Math.floor(s / 3600), m = Math.round((s % 3600) / 60);
  return h ? `${h} h ${String(m).padStart(2, '0')} min` : `${Math.max(1, m)} min`; };

// ---------------------------------------------------------------- pestañas
function show(tab) {
  $('pane-new').hidden = tab !== 'new'; $('pane-lib').hidden = tab !== 'lib';
  $('tab-new').setAttribute('aria-selected', tab === 'new'); $('tab-lib').setAttribute('aria-selected', tab === 'lib');
  if (tab === 'lib') loadLibrary();
}
$('tab-new').onclick = () => show('new');
$('tab-lib').onclick = () => show('lib');
$('tab-new').parentElement.addEventListener('keydown', e => {
  if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
  const next = $('pane-new').hidden ? 'new' : 'lib';
  show(next); $('tab-' + next).focus(); e.preventDefault();
});

// ---------------------------------------------------------------- configuración inicial y actualizaciones
function renderFormatBoxes(container, selected) {
  container.replaceChildren(...OPTIONS.map(([key, name, help]) => {
    const cb = el('input', { type:'checkbox', value:key, checked:selected.includes(key) });
    return el('label', { className:'fmt' }, cb, el('b', { textContent:name }), el('small', { textContent:help }));
  }));
}

async function loadConfig() {
  const cfg = await (await fetch('/api/config')).json();
  if (cfg.error) { $('go-hint').className = 'err'; $('go-hint').textContent = cfg.error; return; }
  state.cfg = cfg;
  renderFormatBoxes($('formats'), cfg.formats);
  $('clean').checked = cfg.clean;
  $('version').textContent = 'Versión ' + cfg.version;
  state.defaultPath = cfg.dest_path;
  state.isCustomDefault = Boolean(cfg.is_custom_default_dest);
  setDest(0, cfg.dest_path);
  const bmUrl = location.origin + '/?url=';
  $('bookmarklet').href = `javascript:void(window.open('${bmUrl}'+encodeURIComponent(location.href),'_blank'))`;
  if (cfg.check_updates) checkUpdates(false);
}

async function checkUpdates(explicit) {
  const slot = $('update-slot');
  if (explicit) slot.textContent = 'Comprobando…';
  try {
    const u = await (await fetch('/api/check-update')).json();
    if (!u.ok) {
      slot.textContent = explicit ? 'No se pudo comprobar (sin conexión).' : '';
      return;
    }
    if (u.has_update) {
      slot.replaceChildren(el('a', {
        className:'update-pill', href:u.url, target:'_blank', rel:'noopener',
        textContent:`Nueva versión v${u.latest} disponible →`,
      }));
    } else if (explicit) {
      slot.textContent = `Estás al día (v${u.current}).`;
    } else {
      slot.textContent = '';
    }
  } catch {
    slot.textContent = explicit ? 'No se pudo comprobar.' : '';
  }
}
$('check-update').onclick = () => checkUpdates(true);

// ---------------------------------------------------------------- carpeta de destino
function setDest(index, path) {
  state.dest = index;
  $('dest-path').textContent = path;
  $('dest-reset').hidden = index === 0;
  $('dest-save').hidden = index === 0;
  existingNote();
}

function existingNote() {
  const ex = state.preview && state.preview.existing, box = $('p-existing-text');
  if (!ex || !box) return;
  box.textContent = ex.root === state.dest
    ? 'Ya transcribiste este vídeo. Si vuelves a transcribirlo, se sustituyen sus archivos en la misma carpeta.'
    : 'Ya transcribiste este vídeo en otra carpeta. Si lo transcribes en la carpeta elegida ahora, tendrás otra copia.';
}

$('dest-change').onclick = async () => {
  const hint = $('dest-hint');
  hint.hidden = false; hint.className = 'hint';
  hint.textContent = 'Elige la carpeta en la ventana que se ha abierto encima del navegador.';
  $('dest-change').disabled = true;
  try {
    const r = await post('/api/choose-folder', { root: state.dest });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error);
    if (d.cancelled) hint.hidden = true; else { setDest(d.dest, d.path); hint.hidden = true; }
  } catch (err) { hint.className = 'hint err'; hint.textContent = err.message || 'No se pudo abrir el selector.'; }
  $('dest-change').disabled = false;
};
$('dest-reset').onclick = () => setDest(0, state.defaultPath);
$('dest-save').onclick = async () => {
  const hint = $('dest-hint');
  try {
    const r = await post('/api/settings', { save_dest_root: state.dest });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error);
    state.defaultPath = d.dest_path;
    state.isCustomDefault = true;
    setDest(0, d.dest_path);
    hint.hidden = false; hint.className = 'hint ok-msg';
    hint.textContent = 'Guardada como carpeta por defecto.';
    setTimeout(() => { hint.hidden = true; }, 2500);
  } catch (err) {
    hint.hidden = false; hint.className = 'hint err'; hint.textContent = err.message;
  }
};

// ---------------------------------------------------------------- modo cola (varios vídeos) vs uno
function setBatchMode(on) {
  state.batchMode = on;
  $('f').hidden = on;
  $('batch-box').hidden = !on;
  $('toggle-batch').textContent = on ? 'Volver a un solo vídeo' : '¿Varios vídeos a la vez?';
  $('url-label').textContent = on ? 'Pega varios enlaces (uno por línea)' : 'Pega el enlace del vídeo';
  $('preview').hidden = on || !state.id;
  $('result').hidden = true;
  $('bg-done').hidden = true;
  $('options').hidden = !on && !state.id;
  $('batch-list').hidden = !on;
  $('steps').hidden = on;
  $('retry-batch').hidden = true;
  $('cancel-batch').hidden = true;
  if (on) {
    $('batch-urls').focus();
    updateBatchGo();
  } else {
    if (state.preview) fillPreview(state.preview);
    else setGo(false, '', 'Transcribir');
  }
}
$('toggle-batch').onclick = () => setBatchMode(!state.batchMode);

function parseBatchUrls() {
  return $('batch-urls').value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
}

function updateBatchGo() {
  if (!state.batchMode) return;
  const lines = parseBatchUrls();
  const invalid = lines.filter(l => !videoId(l));
  if (!lines.length) { setGo(false, 'Pega al menos un enlace de YouTube.', 'Transcribir cola'); return; }
  if (lines.length > 20) { setGo(false, 'Máximo 20 enlaces por cola.', 'Transcribir cola'); return; }
  if (invalid.length) {
    setGo(false, `Hay ${invalid.length} línea(s) que no parecen un enlace de YouTube.`, 'Transcribir cola');
    return;
  }
  setGo(true, `${lines.length} ${lines.length === 1 ? 'vídeo listo' : 'vídeos listos'}.`, `Transcribir ${lines.length} vídeos`);
}
$('batch-urls').addEventListener('input', updateBatchGo);

// ---------------------------------------------------------------- drag & drop + portapapeles + enlace
let dragDepth = 0;
document.addEventListener('dragenter', e => { dragDepth++; document.body.classList.add('drag-over'); e.preventDefault(); });
document.addEventListener('dragover', e => { e.preventDefault(); });
document.addEventListener('dragleave', () => { if (--dragDepth <= 0) { dragDepth = 0; document.body.classList.remove('drag-over'); } });
document.addEventListener('drop', e => {
  dragDepth = 0; document.body.classList.remove('drag-over'); e.preventDefault();
  const text = (e.dataTransfer.getData('text/uri-list') || e.dataTransfer.getData('text/plain') || '').trim();
  if (!text) return;
  show('new');
  if (state.batchMode) {
    $('batch-urls').value = ($('batch-urls').value.trim() ? $('batch-urls').value.trim() + '\n' : '') + text;
    updateBatchGo();
  } else {
    $('url').value = text.split(/\r?\n/)[0].trim();
    readLink(true);
  }
});

let typing;
$('url').addEventListener('input', () => { clearTimeout(typing); typing = setTimeout(() => readLink(false), 400); });
$('f').addEventListener('submit', e => { e.preventDefault(); readLink(true); });
$('paste').onclick = async () => {
  try {
    const text = await navigator.clipboard.readText();
    if (text) {
      const lines = text.trim().split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      if (lines.length > 1 && lines.every(l => videoId(l))) {
        setBatchMode(true);
        $('batch-urls').value = lines.join('\n');
        updateBatchGo();
      } else {
        $('url').value = text.trim();
        readLink(true);
      }
    }
  } catch {
    hintUrl('El navegador no deja leer el portapapeles. Pega con Ctrl+V.', true);
  }
  $('url').focus();
};

function hintUrl(text, isError) {
  $('url-hint').textContent = text;
  $('url-hint').className = isError ? 'hint err' : 'hint';
}

function readLink(explicit) {
  const text = $('url').value.trim();
  const id = videoId(text);
  if (!id) {
    if (text && (explicit || text.length > 12)) hintUrl('Esto no parece un enlace de YouTube. Copia la dirección completa del vídeo.', true);
    else hintUrl('Vale cualquier enlace de YouTube: normal, youtu.be, Shorts, directos (/live/) o el ID de 11 caracteres.');
    return;
  }
  hintUrl('');
  if (id === state.id && !explicit) return;
  loadPreview(id);
}

function renderThumbPlayer(id, thumbUrl) {
  const box = $('player-box');
  const img = el('img', { className:'thumb', src:thumbUrl || `https://i.ytimg.com/vi/${id}/hqdefault.jpg`, alt:'Miniatura del vídeo' });
  const btn = el('button', { type:'button', className:'play-overlay', ariaLabel:'Cargar reproductor del vídeo' },
    el('span', { className:'play-pill', textContent:'▶ Ver vídeo aquí' }),
    el('span', { className:'play-sub', textContent:'Solo para comprobar el vídeo (si no reproduce, puedes transcribirlo igual)' }));
  btn.onclick = () => mountIframe(id, 0, true);
  box.replaceChildren(img, btn);
}

function mountIframe(id, startSec, autoplay) {
  const q = new URLSearchParams();
  if (startSec) q.set('start', String(startSec));
  if (autoplay) q.set('autoplay', '1');
  const src = `https://www.youtube-nocookie.com/embed/${id}` + (q.toString() ? '?' + q : '');
  $('player-box').replaceChildren(el('iframe', {
    title:'Vista previa del vídeo', src,
    allow:'autoplay; encrypted-media; picture-in-picture; fullscreen',
    referrerPolicy:'strict-origin-when-cross-origin',
  }));
}

async function loadPreview(id) {
  state.id = id; state.preview = null;
  $('preview').hidden = false; $('options').hidden = false;
  if (!window.transcribing) { $('result').hidden = true; $('progress').hidden = true; }
  $('bg-done').hidden = true;
  renderThumbPlayer(id);
  $('p-title').textContent = 'Buscando el vídeo…'; $('p-title').removeAttribute('href');
  $('p-facts').replaceChildren(); $('p-subs').textContent = ''; $('p-subs').className = 'subs';
  $('lang-row').hidden = true;
  $('p-warn').replaceChildren(); $('p-existing').hidden = true; $('p-chapters').hidden = true; $('chapmap').hidden = true;
  setGo(false, 'Esperando los datos del vídeo…', 'Transcribir');
  try {
    const r = await fetch('/api/preview?url=' + encodeURIComponent(id));
    const p = await r.json();
    if (id !== state.id) return;
    if (!r.ok) throw new Error(p.error);
    state.preview = p;
    fillPreview(p);
  } catch (err) {
    if (id !== state.id) return;
    $('p-title').textContent = 'No se pudieron leer los datos del vídeo';
    $('p-subs').className = 'subs no'; $('p-subs').textContent = err.message || 'Error de conexión.';
    setGo(true, 'Puedes intentar transcribirlo igualmente.', 'Transcribir');
  }
}

function fillLanguages(p) {
  const row = $('lang-row'), sel = $('sel-lang'), trWrap = $('tr-wrap'), selTr = $('sel-translate');
  if (!p.transcript.ok) { row.hidden = true; return; }
  const origLabel = 'Original — ' + p.transcript.lang_desc
    .replace(/\s*\(auto-generated\)/i, '')
    .replace('[Auto-generada]', '(automáticos)').replace('[Manual]', '(del autor)');
  const opts = [el('option', { value:'', textContent:origLabel })];
  const tracks = p.tracks || [];
  tracks.forEach(t => {
    const label = t.label.replace(/\s*\(auto-generated\)/i, '')
      .replace('[Auto-generada]', '(automáticos)').replace('[Manual]', '(del autor)');
    if (t.code && t.code !== p.transcript.lang_code) opts.push(el('option', { value:t.code, textContent:label }));
  });
  sel.replaceChildren(...opts);
  sel.value = '';
  const anyTranslatable = tracks.some(t => t.is_translatable);
  selTr.replaceChildren(...TRANSLATE_TARGETS.map(([code, name]) => el('option', { value:code, textContent:name })));
  selTr.value = '';
  trWrap.hidden = !anyTranslatable;
  row.hidden = opts.length <= 1 && !anyTranslatable;
}

function fillPreview(p) {
  renderThumbPlayer(p.video_id, p.thumbnail);
  $('p-title').textContent = p.title; $('p-title').href = p.video_url;
  const facts = [['Canal', p.author], ['Duración', fmtDuration(p.duration_seconds)], ['Subido', fmtDate(p.upload_date)],
                 ['Vistas', fmtViews(p.views)], ['Capítulos', p.chapters.length || 'no tiene']];
  $('p-facts').replaceChildren(...facts.filter(([, v]) => v !== '' && v != null)
    .map(([k, v]) => el('div', null, el('dt', { textContent:k }), el('dd', { textContent:String(v) }))));
  $('p-warn').replaceChildren(...p.warnings.map(w => el('div', { className:'warn', textContent:w })));

  if (p.transcript.ok) {
    $('p-subs').className = 'subs';
    $('p-subs').textContent = 'Se transcribirá en su idioma original: ' + p.transcript.lang_desc
      .replace(/\s*\(auto-generated\)/i, '')
      .replace('[Auto-generada]', '(subtítulos automáticos)').replace('[Manual]', '(subtítulos del autor)');
  } else {
    $('p-subs').className = 'subs no';
    $('p-subs').textContent = 'No se puede transcribir: ' + p.transcript.error;
  }
  fillLanguages(p);
  drawChapters(p);

  if (p.existing) {
    const read = el('a', { className:'btn', textContent:'Leer',
      href:'/lector?' + new URLSearchParams({ folder:p.existing.folder, root:p.existing.root }) });
    const open = el('button', { className:'btn', type:'button', textContent:'Abrir carpeta',
      onclick:() => post('/api/open-folder', { folder:p.existing.folder, root:p.existing.root }) });
    $('p-existing').replaceChildren(
      el('div', { id:'p-existing-text' }),
      el('div', { className:'row', style:'margin-top:8px' }, read, open));
    existingNote();
    $('p-existing').hidden = false;
  }
  setGo(p.transcript.ok, p.transcript.ok ? '' : 'Este vídeo no tiene subtítulos que se puedan descargar.',
        p.existing ? 'Transcribir otra vez' : 'Transcribir');
}

function drawChapters(p) {
  const total = p.duration_seconds, chs = p.chapters;
  if (!chs.length) return;
  if (total) {
    $('chapmap').replaceChildren(...chs.map((c, i) => {
      const end = i + 1 < chs.length ? chs[i + 1].start : total;
      const seg = el('button', { type:'button', className:'seg', title:`${c.time}  ${c.title}`,
        ariaLabel:`Ver el capítulo ${c.title}, en ${c.time}` });
      seg.style.flexGrow = Math.max(end - c.start, 1);
      seg.onclick = () => mountIframe(p.video_id, c.start, true);
      return seg;
    }));
    $('chapmap').hidden = false;
  }
  const box = $('p-chapters');
  box.querySelector('summary').textContent = `Ver los ${chs.length} capítulos`;
  box.querySelector('ol').replaceChildren(...chs.map(c => el('li', null,
    el('a', { href:c.url, target:'_blank', rel:'noopener', textContent:c.time, title:'Abrir el vídeo en este punto' }),
    el('span', { textContent:c.title }))));
  box.hidden = false;
}

function setGo(enabled, hint, label) {
  $('go').disabled = !enabled || window.transcribing;
  if (label) $('go').textContent = label;
  $('go-hint').className = 'hint'; $('go-hint').textContent = hint || '';
}

// ---------------------------------------------------------------- transcribir (individual y cola)
$('steps').replaceChildren(...STEPS.map(s => el('li', { textContent:s })));

function drawProgress(step, total, label, mode) {
  const segs = $('bar').querySelectorAll('.seg'), items = $('steps').children;
  if (!state.batchMode) {
    segs.forEach((s, i) => {
      s.className = 'seg' + (mode === 'done' || i < step - 1 ? ' done' : i === step - 1 ? (mode === 'error' ? ' fail' : ' now') : '');
    });
    [...items].forEach((li, i) => { li.className = mode === 'done' || i < step - 1 ? 'done' : i === step - 1 ? 'now' : ''; });
    const filled = mode === 'done' ? total : Math.max(step - 1, 0);
    $('knob').style.left = (filled / total * 100) + '%';
    $('bar').setAttribute('aria-valuemax', total);
    $('bar').setAttribute('aria-valuenow', filled);
  } else {
    const ratio = total ? Math.min(1, step / total) : 0;
    segs.forEach((s, i) => {
      const threshold = (i + 1) / segs.length;
      s.className = 'seg' + (mode === 'done' || ratio >= threshold ? ' done' : ratio > i / segs.length ? ' now' : '');
    });
    $('knob').style.left = (ratio * 100) + '%';
    $('bar').setAttribute('aria-valuemax', total);
    $('bar').setAttribute('aria-valuenow', step);
  }
  $('progress').classList.toggle('finished', mode === 'done');
  $('progress').classList.toggle('failed', mode === 'error');
  $('plabel').className = 'plabel' + (mode === 'error' ? ' err' : '');
  $('plabel').textContent = label;
}

let currentStep = 0;
let lastBatchItems = [];

$('go').onclick = async () => {
  const formats = [...$('formats').querySelectorAll('input:checked')].map(c => c.value);
  if (state.batchMode) {
    await runBatch(parseBatchUrls(), formats);
    return;
  }
  const jobVideoId = state.id;
  state.activeJobVideoId = jobVideoId;
  window.transcribing = true; $('go').disabled = true; currentStep = 0;
  $('result').hidden = true; $('progress').hidden = false; $('batch-list').hidden = true; $('steps').hidden = false;
  $('bg-done').hidden = true;
  drawProgress(1, 4, 'Empezando…');
  let succeeded = false;
  try {
    const payload = {
      url: jobVideoId, formats, clean: $('clean').checked, dest: state.dest,
      lang: $('sel-lang').value || null, translate: $('sel-translate').value || null,
    };
    const r = await post('/api/extract', payload);
    const d = await r.json();
    if (!r.ok) throw new Error(d.error);
    state.activeJobId = d.job;
    await followSingle(d.job, jobVideoId);
    succeeded = true;
  } catch (err) {
    drawProgress(currentStep || 1, 4, err.message || 'Error desconocido', 'error');
  }
  window.transcribing = false;
  state.activeJobId = '';
  if (state.id === jobVideoId) {
    const canGo = !state.preview || state.preview.transcript.ok;
    setGo(canGo, canGo ? '' : 'Este vídeo no tiene subtítulos que se puedan descargar.',
          succeeded ? 'Transcribir otra vez' : 'Reintentar');
  } else if (state.preview) {
    fillPreview(state.preview);
  }
};

async function followSingle(job, jobVideoId) {
  for (;;) {
    const r = await fetch('/api/job?id=' + job);
    const s = await r.json();
    if (!r.ok) throw new Error(s.error);
    currentStep = s.step;
    if (s.state === 'error') throw new Error(s.error);
    if (s.state === 'done') {
      drawProgress(4, 4, '¡Listo!', 'done');
      if (state.id === jobVideoId) {
        showResult(s.result);
      } else {
        const read = el('a', { className:'btn sm strong', textContent:'Leer resultado',
          href:'/lector?' + new URLSearchParams({ folder:s.result.folder, root:s.result.root }) });
        $('bg-done').replaceChildren(
          el('span', { textContent:`La transcripción anterior («${s.result.title}») ha terminado. ` }), read);
        $('bg-done').hidden = false;
      }
      return;
    }
    drawProgress(Math.max(s.step, 1), s.total, s.label + '…');
    await new Promise(ok => setTimeout(ok, 300));
  }
}

async function runBatch(urls, formats) {
  window.transcribing = true; $('go').disabled = true;
  $('result').hidden = true; $('progress').hidden = false; $('steps').hidden = true; $('batch-list').hidden = false;
  $('cancel-batch').hidden = false; $('cancel-batch').disabled = false; $('retry-batch').hidden = true;
  drawProgress(0, urls.length, 'Iniciando cola…');
  try {
    const r = await post('/api/extract-batch', {
      urls, formats, clean: $('clean').checked, dest: state.dest, skip_existing: $('batch-skip').checked,
    });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error);
    state.activeJobId = d.job;
    await followBatch(d.job);
  } catch (err) {
    drawProgress(0, urls.length, err.message || 'Error en la cola', 'error');
  }
  window.transcribing = false;
  state.activeJobId = '';
  $('cancel-batch').hidden = true;
  const failed = lastBatchItems.filter(i => i.state === 'error');
  $('retry-batch').hidden = !failed.length;
  updateBatchGo();
}

const STATE_TEXT = { pending:'En espera', running:'Transcribiendo…', done:'Listo', skipped:'Ya guardado', error:'Error', cancelled:'Cancelado' };

function renderBatchList(items) {
  lastBatchItems = items;
  $('batch-list').replaceChildren(...items.map(it => {
    const title = it.title || it.url;
    const right = [el('span', { className:'badge ' + it.state, textContent:STATE_TEXT[it.state] || it.state })];
    if (it.state === 'done' && it.result) {
      right.unshift(el('a', { className:'btn sm', textContent:'Leer',
        href:'/lector?' + new URLSearchParams({ folder:it.result.folder, root:it.result.root }) }));
    }
    const main = el('div', { className:'batch-title' },
      el('div', { textContent:title }),
      it.error ? el('div', { className:'hint err', style:'margin:2px 0 0', textContent:it.error }) : null);
    return el('li', { className:'batch-row' }, main, el('div', { className:'row' }, ...right));
  }));
}

async function followBatch(job) {
  for (;;) {
    const r = await fetch('/api/job?id=' + job);
    const s = await r.json();
    if (!r.ok) throw new Error(s.error);
    renderBatchList(s.items || []);
    const finished = (s.items || []).filter(i => ['done', 'skipped', 'error', 'cancelled'].includes(i.state)).length;
    if (s.state === 'done' || s.state === 'cancelled') {
      drawProgress(finished, s.total, s.label, s.state === 'cancelled' ? 'error' : 'done');
      return;
    }
    drawProgress(finished, s.total, s.label);
    await new Promise(ok => setTimeout(ok, 400));
  }
}

$('cancel-batch').onclick = async () => {
  if (!state.activeJobId) return;
  $('cancel-batch').disabled = true;
  try { await post('/api/job/cancel', { job: state.activeJobId }); } catch {}
};

$('retry-batch').onclick = () => {
  const failed = lastBatchItems.filter(i => i.state === 'error').map(i => i.url);
  if (!failed.length) return;
  const formats = [...$('formats').querySelectorAll('input:checked')].map(c => c.value);
  runBatch(failed, formats);
};

// ---------------------------------------------------------------- resultado individual
function showResult(d) {
  state.result = d;
  $('r-stats').textContent = d.words ? `${d.words.toLocaleString('es')} palabras · ~${d.minutes} min de lectura` : '';
  $('r-saved').textContent = 'En ' + d.path;
  $('r-read').href = '/lector?' + new URLSearchParams({ folder:d.folder, root:d.root });
  $('r-zip').href = zipUrl(d.root, d.folder);
  $('r-warn').replaceChildren(...d.warnings.map(w => el('div', { className:'warn', textContent:w })));
  $('r-files').replaceChildren(...Object.entries(d.files).map(([k, name]) =>
    el('a', { className:'btn', href:fileUrl(d.root, d.folder, name), target:'_blank', textContent:FILE_LABELS[k] || k })));
  $('r-chfiles-box').hidden = !d.chapter_files.length;
  $('r-chfiles-sum').textContent = `Un archivo por capítulo (${d.chapter_files.length})`;
  $('r-chfiles').replaceChildren(...d.chapter_files.map(n => {
    const label = n.replace(/\.txt$/, '');
    const cpBtn = el('button', { className:'btn sm', type:'button', textContent:'Copiar' });
    cpBtn.onclick = () => copyWithFeedback(cpBtn, async () =>
      (await fetch(fileUrl(d.root, d.folder, n, 'capitulos'))).text(), 'Copiar');
    return el('li', null,
      el('a', { href:fileUrl(d.root, d.folder, n, 'capitulos'), target:'_blank', textContent:label }),
      cpBtn);
  }));
  $('r-preview').textContent = d.preview;
  $('result').hidden = false;
  $('result').scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block:'start' });
}

$('r-folder').onclick = () => state.result && post('/api/open-folder', { folder:state.result.folder, root:state.result.root });
$('r-copy').onclick = () => state.result && copyWithFeedback($('r-copy'), async () =>
  (await fetch(fileUrl(state.result.root, state.result.folder, state.result.files.sin_tiempos))).text(), 'Copiar texto');
$('r-copy-timed').onclick = () => state.result && copyWithFeedback($('r-copy-timed'), async () =>
  (await fetch(fileUrl(state.result.root, state.result.folder, state.result.files.con_tiempos))).text(), 'Copiar con tiempos');

// ---------------------------------------------------------------- arranque y parámetro ?url=
(async () => {
  await loadConfig();
  const initialUrl = new URLSearchParams(location.search).get('url');
  if (initialUrl) {
    $('url').value = initialUrl.trim();
    readLink(true);
  }
})();
