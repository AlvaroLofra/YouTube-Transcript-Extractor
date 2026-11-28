// Biblioteca (búsqueda, filtros, eliminar) y modal de Ajustes de la página principal.
// Se carga después de index.js y usa su estado (`state`) y las utilidades de comun.js.

// ---------------------------------------------------------------- biblioteca con filtros y eliminación
let searching;
$('q').addEventListener('input', () => { clearTimeout(searching); searching = setTimeout(loadLibrary, 250); });
$('lib-channel').onchange = () => renderLibrary();
$('lib-lang').onchange = () => renderLibrary();

async function loadLibrary() {
  const q = $('q').value.trim();
  const d = await (await fetch('/api/library?q=' + encodeURIComponent(q))).json();
  state.libItems = d.items || [];
  updateLibFilters(state.libItems);
  renderLibrary();
}

function updateLibFilters(items) {
  const chSel = $('lib-channel'), lgSel = $('lib-lang');
  const prevCh = chSel.value, prevLg = lgSel.value;
  const channels = [...new Set(items.map(i => i.channel).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'es'));
  const langs = [...new Set(items.map(i => i.lang).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'es'));
  chSel.hidden = channels.length <= 1;
  lgSel.hidden = langs.length <= 1;
  chSel.replaceChildren(el('option', { value:'', textContent:'Todos los canales' }),
    ...channels.map(c => el('option', { value:c, textContent:c })));
  lgSel.replaceChildren(el('option', { value:'', textContent:'Todos los idiomas' }),
    ...langs.map(l => el('option', { value:l, textContent:l })));
  if (channels.includes(prevCh)) chSel.value = prevCh;
  if (langs.includes(prevLg)) lgSel.value = prevLg;
}

function renderLibrary() {
  const q = $('q').value.trim();
  const ch = $('lib-channel').value, lg = $('lib-lang').value;
  const filtered = state.libItems.filter(it => (!ch || it.channel === ch) && (!lg || it.lang === lg));
  const box = $('lib');
  if (!filtered.length) {
    box.replaceChildren(el('p', { className:'hint', textContent: (q || ch || lg) ? 'Nada coincide con ese filtro.'
      : 'Todavía no has transcrito ningún vídeo. Pega un enlace en «Transcribir» para empezar.' }));
    return;
  }
  box.replaceChildren(...filtered.map(it => {
    const meta = [it.channel, it.date, it.duration, it.chapters ? it.chapters + ' capítulos' : '', it.lang]
      .filter(Boolean).map(t => el('span', { textContent:t }));
    const read = el('a', { className:'btn strong', textContent:'Leer',
      href:'/lector?' + new URLSearchParams(Object.assign({ folder:it.folder, root:it.root }, q ? { q } : {})) });
    const links = Object.entries(it.files).map(([k, n]) =>
      el('a', { className:'btn', href:fileUrl(it.root, it.folder, n), target:'_blank', textContent:FILE_LABELS[k] || k }));
    const zip = el('a', { className:'btn', href:zipUrl(it.root, it.folder), textContent:'ZIP', title:'Descargar toda la carpeta en ZIP' });
    const open = el('button', { className:'btn', type:'button', textContent:'Abrir carpeta',
      onclick:() => post('/api/open-folder', { folder:it.folder, root:it.root }) });
    const del = el('button', { className:'btn danger', type:'button', textContent:'Eliminar',
      onclick:() => askDelete(it) });
    return el('article', { className:'item' },
      el('h3', { textContent:it.title }), el('div', { className:'meta' }, ...meta),
      it.root ? el('div', { className:'where', textContent:'Guardado en otra carpeta elegida hoy' }) : null,
      ...(it.hits || []).map(h => el('div', { className:'hit', textContent:h })),
      el('div', { className:'row' }, read, ...links, zip, open, del));
  }));
}

function askDelete(it) {
  state.pendingDelete = it;
  $('dlg-del-text').textContent = `¿Eliminar «${it.title}» y sus archivos guardados? En Windows se enviará a la Papelera.`;
  $('dlg-delete').showModal();
}
$('del-cancel').onclick = () => { state.pendingDelete = null; $('dlg-delete').close(); };
$('del-confirm').onclick = async () => {
  const it = state.pendingDelete;
  if (!it) return;
  $('del-confirm').disabled = true;
  try {
    const r = await post('/api/delete', { folder: it.folder, root: it.root });
    if (r.ok) {
      $('dlg-delete').close();
      state.pendingDelete = null;
      await loadLibrary();
    }
  } finally {
    $('del-confirm').disabled = false;
  }
};

// ---------------------------------------------------------------- modal de Ajustes
$('open-settings').onclick = () => {
  if (!state.cfg) return;
  renderFormatBoxes($('set-formats'), state.cfg.formats);
  $('set-clean').checked = state.cfg.clean;
  $('set-dest-path').textContent = state.defaultPath;
  $('set-updates').checked = state.cfg.check_updates;
  $('set-proxy').value = '';
  $('set-proxy').placeholder = state.cfg.proxy_configured
    ? '(Proxy configurado — escribe uno nuevo para cambiarlo)'
    : 'http://usuario:clave@host:puerto o socks5://…';
  $('set-msg').hidden = true;
  state.pendingDestRoot = null;
  state.pendingResetDest = false;
  $('dlg-settings').showModal();
};
$('close-settings').onclick = () => $('dlg-settings').close();
$('cancel-settings').onclick = () => $('dlg-settings').close();

$('set-dest-pick').onclick = async () => {
  $('set-dest-pick').disabled = true;
  try {
    const r = await post('/api/choose-folder', { root: 0 });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error);
    if (!d.cancelled) {
      state.pendingDestRoot = d.dest;
      state.pendingResetDest = false;
      $('set-dest-path').textContent = d.path + ' (pendiente de guardar)';
    }
  } catch (err) {
    $('set-msg').hidden = false; $('set-msg').className = 'hint err'; $('set-msg').textContent = err.message;
  }
  $('set-dest-pick').disabled = false;
};

$('set-dest-reset').onclick = () => {
  state.pendingDestRoot = null;
  state.pendingResetDest = true;
  $('set-dest-path').textContent = state.cfg.default_dest_path + ' (se restaurará al guardar)';
};

$('set-proxy-clear').onclick = () => {
  $('set-proxy').value = '';
  $('set-proxy').dataset.cleared = '1';
  $('set-proxy').placeholder = 'Proxy quitado (pulsa Guardar ajustes)';
};

$('save-settings').onclick = async () => {
  const payload = {
    formats: [...$('set-formats').querySelectorAll('input:checked')].map(c => c.value),
    clean: $('set-clean').checked,
    check_updates: $('set-updates').checked,
  };
  if ($('set-proxy').value.trim()) payload.proxy = $('set-proxy').value.trim();
  else if ($('set-proxy').dataset.cleared === '1') payload.proxy = '';
  if (state.pendingResetDest) payload.reset_dest = true;
  else if (state.pendingDestRoot !== null) payload.save_dest_root = state.pendingDestRoot;

  $('save-settings').disabled = true;
  try {
    const r = await post('/api/settings', payload);
    const d = await r.json();
    if (!r.ok) throw new Error(d.error);
    delete $('set-proxy').dataset.cleared;
    await loadConfig();
    $('dlg-settings').close();
  } catch (err) {
    $('set-msg').hidden = false; $('set-msg').className = 'hint err'; $('set-msg').textContent = err.message;
  }
  $('save-settings').disabled = false;
};
