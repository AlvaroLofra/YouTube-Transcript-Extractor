# Mapa del código

Para saltar directamente al fichero relevante, sin búsquedas globales. Todas las rutas son relativas a `programa/`.

«Indirecto» significa que el test no llama a esas funciones por su nombre: las ejercita a través del flujo completo o de la API de la interfaz.

| Funcionalidad | Fichero y función de entrada | Tests | Notas |
|---|---|---|---|
| Lanzador del usuario final | `../Transcribir video de YouTube.bat` y `Transcriptor.exe` → `lanzador.py`: `main`, `running_port`, `spawn_server` (Python), `run_in_process` (.exe), `ping` | `tests/test_interfaz.py` (`ping` sin proxy, `running_port`, `free_port`, `run_in_process`) | Sin ventana; reutiliza instancia vía `.puerto`; salida en `registro.log` |
| Consola y opciones | `cli.py`: `main`, `build_parser`, `resolve_config`, `interactive_mode` (re-exportados en `extractor.py`) | `tests/test_offline.py` (incluido el lote) | Prioridad: por defecto < `config.json` < consola; `--version` |
| Versión | `version.py`: `__version__`, `APP_NAME` | `tests/test_interfaz.py` (`/api/ping`) | Fuente única: consola, página, `.exe` y etiqueta de publicación |
| Portapapeles (clipboard) | `cli.py`: `get_clipboard_text`; `web/index.html`: botón Pegar | `tests/test_offline.py` | Win32 nativo vía ctypes / Web API |
| Rutas del programa | `extractor.py`: `APP_ROOT` (programa/), `PROJECT_ROOT`, `CONFIG_PATH`, `DEFAULT_OUT_DIR` | `tests/test_offline.py` | En el `.exe`, todo junto al `.exe` |
| Flujo de extracción | `extractor.py`: `process_youtube_video` (parámetro `progress`, pasos en `PROGRESS_STEPS`) | `tests/test_extractor.py`, `tests/test_offline.py` | |
| Vista previa | `extractor.py`: `preview_video`, `original_transcript_info` | `tests/test_offline.py`, `tests/test_interfaz.py` | No descarga el texto ni guarda; sin subtítulos → `transcript.ok = false` |
| Identificar el vídeo | `extractor.py`: `extract_video_id`; `web/index.html`: `videoId` | `tests/test_extractor.py`, `tests/test_offline.py` | Solo dominios de YouTube; mismas reglas en Python y JS |
| Idioma y transcripción | `extractor.py`: `pick_original_transcript`, `fetch_transcript_data`, `_list_transcripts` | `tests/test_extractor.py`, `tests/test_offline.py` | Reintentos en `_with_retries`; mensajes de error en `_list_transcripts` |
| Nombres y guardado | `extractor.py`: `build_names`, `_resolve_folder`, `save_outputs`, `_remove_previous_outputs` | `tests/test_offline.py` (guardado: indirecto) | Un vídeo, una carpeta; repetir sustituye sus archivos |
| Ya transcrito | `extractor.py`: `find_extracted`, `already_extracted` | `tests/test_offline.py`, `tests/test_interfaz.py` | Busca `v=ID` en las cabeceras |
| Página de YouTube | `ytpage.py`: `analyze_watch_page`, `_official_chapters`, `get_video_chapters`, `get_video_metadata` | `tests/test_offline.py`, `tests/test_extractor.py` | Sin excepciones: vacío + `warnings`; una sola lista de capítulos |
| Capítulos de la descripción | `ytpage.py`: `parse_description_chapters` | `tests/test_extractor.py` | Respaldo de los oficiales |
| Proxy | `ytpage.py`: `set_proxy`, `get_proxy`, `open_url` | `tests/test_offline.py` | HTTP/HTTPS y SOCKS (SOCKS4/SOCKS5) vía PySocks |
| Formatos de texto | `formatos.py`: `build_text_versions`, `build_markdown`, `build_chapter_files` | `tests/test_offline.py`, `tests/test_extractor.py` | Sin red ni disco |
| Subtítulos | `formatos.py`: `build_srt`, `build_vtt` | `tests/test_offline.py` | |
| Limpieza y secciones | `formatos.py`: `clean_snippets`, `split_sections`, `reading_sections` | `tests/test_offline.py` (secciones: indirecto) | |
| Servidor local | `interfaz.py`: `Handler`, `main` | `tests/test_interfaz.py` (`main`: probado a mano) | 127.0.0.1, puerto 8765 por defecto; `Host` validado |
| Transcribir con progreso | `interfaz.py`: `start_job`, `job_status`, `result_payload` (`POST /api/extract` → `GET /api/job`) | `tests/test_interfaz.py` | Hilo por trabajo; se descartan a los 10 min |
| Carpetas de destino | `interfaz.py`: `roots`, `root_dir`, `register_root`, `choose_folder_dialog`, `_take_foreground` | `tests/test_interfaz.py` (diálogo simulado) | Selector nativo tkinter; el navegador solo envía índices |
| Protección de rutas y peticiones | `interfaz.py`: `safe_folder`, `safe_file`, `Handler._host_ok`, `Handler._origin_ok` | `tests/test_interfaz.py` (indirecto) | Un cambio aquí lleva test. Amenazas: `documentacion/notas_tecnicas/modelo_amenazas.md` |
| Cierre y autocierre | `interfaz.py`: `Handler._shutdown`, `watchdog`, `touch`; `web/comun.js` (ping cada 30 s) | `tests/test_interfaz.py` | `EXTRACTOR_IDLE_SECONDS` (900 por defecto) |
| Biblioteca y lector | `biblioteca.py`: `library`, `read_doc`, `describe_folder`; `web/index.html`, `web/lector.html` | `tests/test_interfaz.py` (lector: indirecto) | Recorre todas las carpetas de destino |
| Página principal | `web/index.html` (flujo), `web/estilo.css`, `web/comun.js` | `tests/test_interfaz.py` (solo que se sirven) | Probada a mano en el navegador |
| Empaquetado Windows (.exe) | `herramientas/build_exe.py`: `compile_exe`, `package`, `version_file`; `herramientas/compilar_exe.bat` | Prueba de humo en `../.github/workflows/publicar.yml` | `dist/Transcriptor/Transcriptor.exe` (onedir, sin consola) y `.zip` con SHA-256 |
| Icono | `herramientas/crear_icono.py` → `web/icono.ico`, `web/icono.png` | `tests/test_interfaz.py` (`/favicon.ico`) | Diseño propio con Pillow |
| Automatización (CI) | `../.github/workflows/pruebas.yml`, `publicar.yml`, `../.github/dependabot.yml` | — (no comprobado en GitHub todavía) | ruff, tests sin red, pip-audit; publicación al crear `vX.Y.Z` |
| Vídeo falso para tests | `tests/conftest.py` | — | Página, transcripción e idioma sin internet |
