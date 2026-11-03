# Mapa del código

Para saltar directamente al fichero relevante, sin búsquedas globales. «Indirecto» significa que el test no llama a esas funciones por su nombre: las ejercita a través del flujo completo o de la API de la interfaz.

| Funcionalidad | Fichero y función de entrada | Tests | Notas |
|---|---|---|---|
| Consola y opciones | `cli.py`: `main`, `build_parser`, `resolve_config`, `interactive_mode` (re-exportados en `extractor.py`) | `tests/test_offline.py` | Prioridad: por defecto < `config.json` < consola |
| Portapapeles (clipboard) | `cli.py`: `get_clipboard_text`; `web/index.html`: botón pegar | `tests/test_offline.py` | Win32 nativo vía ctypes / Web API |
| Flujo de extracción | `extractor.py`: `process_youtube_video` | `tests/test_extractor.py`, `tests/test_offline.py` | |
| Identificar el vídeo | `extractor.py`: `extract_video_id` | `tests/test_extractor.py` | |
| Idioma y transcripción | `extractor.py`: `pick_original_transcript`, `fetch_transcript_data` | `tests/test_extractor.py`, `tests/test_offline.py` | Reintentos en `_with_retries` |
| Nombres y guardado | `extractor.py`: `build_names`, `_resolve_folder`, `save_outputs` | `tests/test_offline.py` (guardado: indirecto) | Un vídeo, una carpeta |
| Página de YouTube | `ytpage.py`: `analyze_watch_page`, `get_video_chapters`, `get_video_metadata` | `tests/test_offline.py`, `tests/test_extractor.py` | Sin excepciones: vacío + `warnings` |
| Capítulos de la descripción | `ytpage.py`: `parse_description_chapters` | `tests/test_extractor.py` | Respaldo de los oficiales |
| Proxy | `ytpage.py`: `set_proxy`, `get_proxy`, `open_url` | `tests/test_offline.py` | HTTP/HTTPS y SOCKS (SOCKS4/SOCKS5) vía PySocks |
| Formatos de texto | `formatos.py`: `build_text_versions`, `build_markdown`, `build_chapter_files` | `tests/test_offline.py`, `tests/test_extractor.py` | Sin red ni disco |
| Subtítulos | `formatos.py`: `build_srt`, `build_vtt` | `tests/test_offline.py` | |
| Limpieza y secciones | `formatos.py`: `clean_snippets`, `split_sections`, `reading_sections` | `tests/test_offline.py` (secciones: indirecto) | |
| Servidor local | `interfaz.py`: `Handler`, `main` | `tests/test_interfaz.py` (`main`: sin test) | 127.0.0.1, puerto 8765 por defecto |
| Protección de rutas | `interfaz.py`: `safe_folder`, `safe_file` | `tests/test_interfaz.py` (indirecto) | Un cambio aquí lleva test |
| Biblioteca y lector | `interfaz.py`: `library`, `read_doc`; `web/index.html`, `web/lector.html` | `tests/test_interfaz.py` (lector: indirecto) | |
| Empaquetado Windows (.exe) | `build_exe.py`: `build`; `COMPILAR_EXE.bat` | — | PyInstaller: Extractor.exe e Interfaz.exe |
| Vídeo falso para tests | `tests/conftest.py` | — | Página y transcripción sin internet |
