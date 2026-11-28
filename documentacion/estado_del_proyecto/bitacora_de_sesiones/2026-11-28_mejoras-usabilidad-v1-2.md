# Bitácora — 2026-11-28: Auditoría y plan completo de mejoras para usuarios finales (Fases 1, 2 y 3)

## Contexto y objetivo
Tras publicar la v1.0.0 en GitHub Releases, el usuario pidió auditar el repositorio completo para detectar errores, optimizaciones y nuevas funcionalidades enfocadas a convertir el proyecto en una aplicación que **cualquier persona pueda usar sin fricción**, aprobar el plan por fases y ejecutarlo dejando documentado **qué se cambió, por qué y cómo quedó**.

## Qué se hizo y por qué

### 1. Correcciones de errores y endurecimiento (Fase 1)
- **Estilos rotos en `programa/web/lector.html`:** se usaban `class="sec"` y `var(--accent)`, que no existían en `estilo.css`, dejando los botones sin diseño y el hover del índice inactivo. Se corrigieron a `.btn` y `--red`, añadiendo `rel="noopener"` a enlaces externos.
- **Protección de rutas largas en Windows (`MAX_PATH` = 260 caracteres):** `guardado._fit_path_lengths` recorta de forma segura la carpeta y el nombre base (conservando `_{id}`) cuando el directorio de destino tiene una ruta larga (p. ej. `OneDrive` o `Descargas`), evitando errores `OSError` al guardar.
- **Enlaces de directos (`/live/<ID>`):** añadidos en `extractor.py` (`_URL_ID_RE`) y `web/index.html` (`videoId`) para que no se rechacen enlaces válidos de directos grabados.
- **Sincronización de estado en `web/index.html`:** se guarda `activeJobVideoId` para que, si un trabajo falla, el botón pase a «Reintentar» (respetando `transcript.ok`), y si el usuario pega otro vídeo mientras termina el anterior, el resultado antiguo no pise la nueva vista previa.
- **Arranque resistente en `lanzador.py`:** se añadió un bloqueo de arranque (mutex con nombre en Windows / `flock` en POSIX) contra instancias duplicadas por doble clic rápido, y un respaldo de directorio de ejecución (`%LOCALAPPDATA%\Transcriptor` o `~/.local/state/transcriptor`) si la carpeta del programa es de solo lectura.
- **Apertura de carpetas multiplataforma:** `destinos.open_in_file_manager` soporta Windows (`os.startfile`), macOS (`open`) y Linux (`xdg-open`).
- **Seguridad defensiva y concurrencia:** `interfaz.py` limita `Content-Length` entre `0` y `64 KB` (`400`/`413`) y protege `EXTRA_ROOTS` con `ROOTS_LOCK`; `ytpage.py` aísla el proxy por contexto (`ContextVar`) mediante `proxy_context`.
- **Unificación de nombre (D-14):** corregidos los restos del nombre antiguo en `Transcribir video de YouTube.bat`, `cli.py`, `consola.bat` y `portapapeles.bat`.

### 2. Optimizaciones de rendimiento y calidad (Fase 1)
- **Caché de vista previa y carga en paralelo (`extractor.py`):** `preview_video` lanza metadatos, página HTML y subtítulos en paralelo con `ThreadPoolExecutor` y cachea metadatos y página en memoria durante 5 minutos. Así, pulsar «Transcribir» tras ver la vista previa **evita descargar dos veces ~1 MB de HTML** y reduce a la mitad el riesgo de bloqueo de IP por YouTube.
- **Párrafos legibles en subtítulos automáticos (`formatos.py`):** `group_paragraphs` pasó de $O(n^2)$ a $O(n)$ con contador incremental y añade cortes suaves (`>= 60` palabras con pausa `> 1,5 s`, o tope de `120` palabras) para evitar muros de texto cuando no hay signos de puntuación.
- **Lectura parcial en disco (`biblioteca.py`, `guardado.py`):** se leen solo los primeros 1200–1500 caracteres al listar carpetas o detectar duplicados en lugar de cargar el archivo entero.
- **Miniatura perezosa en vista previa (`web/index.html`):** usa `thumbnail` (ya devuelto por `/api/preview`) con un botón «▶ Ver vídeo aquí» y solo monta el `<iframe>` si el usuario pulsa reproducir o un capítulo, evitando bloqueos visuales cuando un autor desactiva la inserción externa.

### 3. Experiencia «para todo el mundo» (Fase 2)
- **Panel de Ajustes en la web (`POST /api/settings`, D-15):** permite guardar formatos por defecto, limpieza, carpeta fija (siempre elegida con el selector nativo y enviada solo por índice entero, nunca por ruta), proxy opcional (sin exponer credenciales en respuestas GET) y comprobación de actualizaciones en `config.json` con escritura atómica.
- **Biblioteca mejorada (`biblioteca.py`, `destinos.py`, `web/index.html`):**
  - búsqueda sin distinguir tildes (normalización Unicode NFD con mapa de índices para preservar ortografía en fragmentos);
  - filtros por canal e idioma;
  - descarga como adjunto (`/file?...&download=1`) y descarga de toda la carpeta en **ZIP** (`/api/download-zip`);
  - botón **Eliminar** con confirmación (`POST /api/delete`), validando que sea realmente una carpeta del programa y enviando a la Papelera en Windows (`SHFileOperationW`).
- **Modo lectura enriquecido (`biblioteca.py`, `web/lector.html`, `estilo.css`, `comun.js`):**
  - buscador interno sin tildes con navegación `▲`/`▼` y `Enter`;
  - conmutador entre **Lectura** y **Con tiempos clicables** (`timed_sections`);
  - botón **Copiar capítulo** en cada encabezado y acciones «Copiar texto» / «Copiar con tiempos» + conteo de palabras y minutos en el resultado;
  - tema manual **Auto / Claro / Oscuro** compartido mediante `localStorage`;
  - botón **Imprimir / PDF** con estilos `@media print`.
- **Drag & Drop de enlaces, parámetro `?url=` y comprobador discreto de actualizaciones (`GET /api/check-update`)** contra GitHub Releases.

### 4. Alcance ampliado, Word y multiplataforma (Fase 3)
- **Exportación a Word (`.docx`) sin dependencias (`programa/docx_export.py`, D-18):** genera OOXML válido (`zipfile` + XML escapado) con título `Heading 1`, metadatos y capítulos `Heading 2` navegables en Word/LibreOffice/Google Docs, manteniendo cero dependencias nuevas.
- **Selector opcional de idioma y traducción en la web (D-16):** `preview_video` devuelve `tracks` manteniendo intacto `transcript`; por defecto sigue siendo el idioma original, pero el usuario puede elegir otra pista o traducción si lo necesita.
- **Cola rápida de varios enlaces en la web (D-17):** modo conmutable «¿Varios vídeos a la vez?» (hasta 20 URLs) respaldado por `POST /api/extract-batch` y `POST /api/job/cancel` en `trabajos.py`, con salto de ya transcritos, progreso por vídeo, cancelación y reintento de fallidos.
- **Multiplataforma y distribución (D-18):**
  - `programa/herramientas/build_exe.py` y `.github/workflows/publicar.yml` actualizados para compilar y probar Windows (`.zip`), macOS (`.zip`) y Linux (`.tar.gz`);
  - `.github/workflows/pruebas.yml` ampliado a `ubuntu-latest`;
  - marcador de 1 clic (Bookmarklet) desde YouTube en el modal de Ajustes;
  - generador de manifiestos Winget en `programa/herramientas/winget/generar_manifiesto.py`.
- **Modularización conforme a D-13:** extracción de `destinos.py` (306 líneas), `guardado.py` (221 líneas) y `trabajos.py` (216 líneas), manteniendo `extractor.py` (566) e `interfaz.py` (531) por debajo del límite de 650 líneas.

## Decisiones registradas
- **D-15:** Ajustes persistentes y carpeta fija opcional desde selector nativo (actualiza D-11).
- **D-16:** Selector opcional de idioma y traducción en web (actualiza Regla 9).
- **D-17:** Cola rápida de hasta 20 enlaces en web sin canales ni `yt-dlp` (actualiza D-03).
- **D-18:** `.docx` sin dependencias, modularización (D-13) y distribución multiplataforma + Winget.

## Verificación ejecutada
- `python -m ruff check programa`: 0 errores.
- `python -m pytest programa -q -m "not live"`: **87 passed** (17 tests nuevos añadidos).
- `python -m pip_audit -r programa/requirements.txt`: sin vulnerabilidades conocidas.
- Pendiente para el usuario antes de etiquetar nueva versión: prueba visual manual en navegador, apertura de un `.docx` en Word/LibreOffice y ejecución opcional de tests `live` + compilación portable.
