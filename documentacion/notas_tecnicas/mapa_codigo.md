# Mapa del código

Para saltar directamente al fichero relevante, sin búsquedas globales. Todas las rutas son relativas a `programa/`.

«Indirecto» significa que el test no llama a esas funciones por su nombre: las ejercita a través del flujo completo o de la API de la interfaz.

| Funcionalidad | Fichero y función de entrada | Tests | Notas |
|---|---|---|---|
| Lanzador del usuario final | `../Transcribir video de YouTube.bat` y `Transcriptor.exe` → `lanzador.py`: `main`, `running_port`, `_runtime_dir`, `_acquire_startup_lock`, `spawn_server`, `run_in_process`, `ping` | `tests/test_interfaz.py` (`ping` sin proxy, `running_port`, `free_port`, `run_in_process`, `_runtime_dir`) | Sin ventana; mutex contra doble clic rápido; respaldo si la carpeta es de solo lectura |
| Consola y opciones | `cli.py`: `main`, `build_parser`, `resolve_config`, `interactive_mode` (re-exportados en `extractor.py`) | `tests/test_offline.py` (incluido el lote) | Prioridad: por defecto < `config.json` < consola; `--version` |
| Versión | `version.py`: `__version__`, `APP_NAME` | `tests/test_interfaz.py` (`/api/ping`) | Fuente única: consola, página, `.exe` y etiqueta de publicación |
| Portapapeles (clipboard) | `cli.py`: `get_clipboard_text`; `web/index.js`: botón Pegar | `tests/test_offline.py` | Win32 nativo vía ctypes / Web API; detecta varios enlaces pegados |
| Rutas del programa | `extractor.py`: `APP_ROOT`, `PROJECT_ROOT`, `CONFIG_PATH`, `DEFAULT_OUT_DIR`, `_resolve_config_path` | `tests/test_offline.py` | En el `.exe`, todo junto al `.exe` (o en configuración de usuario si es solo lectura) |
| Flujo de extracción y caché | `extractor.py`: `process_youtube_video`, `preview_video`, `clear_preview_cache`, `original_transcript_info`, `list_transcript_tracks` | `tests/test_extractor.py`, `tests/test_offline.py`, `tests/test_interfaz.py` | Vista previa en paralelo + caché en memoria (5 min) que evita doble descarga |
| Identificar el vídeo | `extractor.py`: `extract_video_id`; `web/index.js`: `videoId` | `tests/test_extractor.py`, `tests/test_offline.py` | Solo dominios de YouTube; admite `/watch`, `youtu.be`, `/shorts/`, `/embed/`, `/live/` e ID |
| Idioma y transcripción | `extractor.py`: `pick_original_transcript`, `fetch_transcript_data`, `_list_transcripts` | `tests/test_extractor.py`, `tests/test_offline.py` | Original por defecto; selector opcional en web y `-l`/`-t` en consola |
| Nombres, `MAX_PATH` y guardado | `guardado.py`: `build_names`, `_fit_path_lengths`, `_resolve_folder`, `save_outputs`, `_remove_previous_outputs`, `find_extracted`, `already_extracted` (re-exportados en `extractor.py`) | `tests/test_offline.py` | Extraído según D-13; lectura parcial de cabeceras y protección Windows 260 chars |
| Página de YouTube y proxy | `ytpage.py`: `analyze_watch_page`, `_official_chapters`, `get_video_chapters`, `get_video_metadata`, `set_proxy`, `get_proxy`, `proxy_context`, `open_url` | `tests/test_offline.py`, `tests/test_extractor.py` | Sin excepciones: vacío + `warnings`; proxy aislado por hilo (`ContextVar`) + HTTP/SOCKS |
| Capítulos de la descripción | `ytpage.py`: `parse_description_chapters` | `tests/test_extractor.py` | Respaldo de los oficiales |
| Formatos de texto y subtítulos | `formatos.py`: `build_text_versions`, `build_markdown`, `build_chapter_files`, `build_srt`, `build_vtt`, `clean_snippets`, `group_paragraphs`, `split_sections`, `reading_sections` | `tests/test_offline.py`, `tests/test_extractor.py` | Sin red ni disco; `group_paragraphs` $O(n)$ con cortes suaves sin puntuación |
| Exportación Word (`.docx`) | `docx_export.py`: `build_docx` | `tests/test_offline.py`, `tests/test_interfaz.py` | OOXML estándar sin dependencias externas; `Heading 1/2` navegables y XML escapado |
| Servidor local y rutas HTTP | `interfaz.py`: `Handler`, `main`, `watchdog`, `touch` | `tests/test_interfaz.py` | 127.0.0.1; valida `Host`, `Origin`, `application/json` y `Content-Length <= 64 KB` |
| Trabajos y cola asíncrona | `trabajos.py`: `start_job`, `start_batch_job`, `cancel_job`, `job_status`, `result_payload`, `preview_payload` | `tests/test_interfaz.py` | Extraído según D-13; vídeo individual y cola de hasta 20 vídeos cancelable |
| Destinos, ajustes, papelera y ZIP | `destinos.py`: `safe_folder_in`, `safe_file_in`, `choose_folder_dialog`, `open_in_file_manager`, `delete_video_folder`, `zip_video_folder`, `save_user_config`, `check_latest_release` | `tests/test_interfaz.py` | Extraído según D-13; apertura multiplataforma; papelera en Windows; actualización GitHub |
| Biblioteca y lector | `biblioteca.py`: `library`, `read_doc`, `describe_folder`, `fold_text`; `web/paneles.js` (biblioteca y Ajustes), `web/lector.html` | `tests/test_offline.py`, `tests/test_interfaz.py` | Lectura parcial de cabeceras; búsqueda sin tildes; `timed_sections` con tiempos clicables |
| Interfaz web | `web/index.html` (estructura) + `web/index.js` (transcribir, cola, resultado) + `web/paneles.js` (biblioteca y Ajustes), `web/lector.html`, `web/estilo.css`, `web/comun.js` | `tests/test_interfaz.py` | Miniatura perezosa, drag & drop, `?url=`, tema manual, Ajustes, filtros, buscador interno, `@media print` |
| Empaquetado multiplataforma | `herramientas/build_exe.py`: `compile_exe`, `package`, `version_file`; `herramientas/winget/generar_manifiesto.py` | `tests/test_offline.py` (Winget) + prueba de humo en `publicar.yml` | Windows `.zip`, macOS `.zip`, Linux `.tar.gz` con `.sha256` + manifiestos Winget |
| Icono | `herramientas/crear_icono.py` → `web/icono.ico`, `web/icono.png` | `tests/test_interfaz.py` (`/favicon.ico`) | Diseño propio con Pillow |
| Automatización (CI) | `../.github/workflows/pruebas.yml`, `publicar.yml`, `../.github/dependabot.yml` | GitHub Actions | `pruebas.yml` en Windows + Linux; `publicar.yml` en Windows + macOS + Linux |
| Vídeo falso para tests | `tests/conftest.py` | — | Página, transcripción e idioma sin internet; limpia caché entre tests |
