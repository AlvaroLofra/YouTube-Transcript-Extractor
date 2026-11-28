# Modelo de amenazas (STRIDE) — servidor local

> Revisado: 2026-11-28 (evolución post-v1.0.0: ajustes, borrado seguro, descarga ZIP, cola y endurecimiento). Alcance: `programa/interfaz.py`, `programa/destinos.py`, `programa/trabajos.py` y lo que se expone al navegador. Plantilla: guía de arquitectura §8.3 de la biblioteca de pautas.

## Qué hay que proteger
- **Los archivos del equipo:** el servidor puede leer, escribir y eliminar carpetas de transcripción dentro de las carpetas de destino autorizadas.
- **La configuración local (`config.json`):** puede contener un proxy con credenciales (ignorado por Git).
- **El propio programa:** que nadie lo apague, modifique ajustes, borre carpetas o lance colas sin permiso.
- **No hay cuentas, contraseñas de usuario ni telemetría.**

## Flujos de datos
1. **Navegador → servidor (127.0.0.1):** páginas, API JSON, `/file` y `/api/download-zip`.
2. **Servidor → YouTube:** oEmbed, página del vídeo y transcripción (con caché en memoria de vista previa de 5 min y proxy aislado por contexto).
3. **Servidor → GitHub (opcional):** petición GET de solo lectura a la API de Releases para `/api/check-update` (timeout 5 s, desactivable en Ajustes).
4. **Servidor → disco:** carpetas de destino (la de por defecto y las elegidas con el selector nativo) y escritura atómica de `config.json`.

## Amenazas y mitigaciones

| STRIDE | Amenaza | Mitigación | Test |
|---|---|---|---|
| **S**uplantación | Una web ajena resuelve su dominio a 127.0.0.1 (DNS rebinding) y usa la API como si fuera la página | Solo se atiende si `Host` es `127.0.0.1:<puerto>` o `localhost:<puerto>` | `test_foreign_host_is_rejected` |
| **S**uplantación | Una web ajena envía un POST a 127.0.0.1 (CSRF) para transcribir, cambiar ajustes, borrar o apagar | Todos los POST exigen `Content-Type` exacto `application/json` (preflight CORS) y `Origin` de la propia página si el navegador lo envía | `test_post_requires_json`, `test_post_rejects_disguised_content_type_and_foreign_origin` |
| **T**ampering (manipulación) | Escribir o guardar ajustes apuntando a cualquier ruta del disco (`../` o `output_dir` arbitrario) | El navegador **nunca envía rutas**, solo índices de `roots()`. `/api/settings` rechaza explícitamente `output_dir` en texto (400) y solo acepta `save_dest_root` (índice elegido antes en el selector nativo). Los nombres pasan por `sanitize_filename`, `safe_folder`, `safe_file` y recorte `MAX_PATH` | `test_files_are_only_served_from_inside_a_video_folder`, `test_settings_endpoint_persists_and_blocks_raw_paths`, `test_long_windows_output_dir_trims_names_safely` |
| **T**ampering | Borrar carpetas ajenas mediante `/api/delete` | Valida con `safe_folder` (dentro de una raíz autorizada) **y** comprueba `biblioteca.describe_folder(folder) is not None` (debe contener `*_CON_TIEMPOS.txt`). En Windows envía a la Papelera (`SHFileOperationW`) | `test_delete_endpoint_removes_only_valid_transcription_folders` |
| **T**ampering | Borrar archivos del usuario al transcribir otra vez | Solo se borran los nombres que genera el programa para ese mismo vídeo (`_remove_previous_outputs`) | `test_retranscribing_replaces_previous_files` |
| **R**epudio | — | No aplica: una sola persona, en su propio equipo | — |
| **I**nformation disclosure (revelación) | Leer archivos del disco mediante `/file` o `/api/download-zip` | Solo `<carpeta de destino>/<carpeta>/<archivo>` (y `capitulos/`), validado con `safe_file`/`safe_folder` y comprobando `target.parent == base`. `/api/download-zip` empaqueta únicamente los archivos listados por `describe_folder` | `test_files_are_only_served_from_inside_a_video_folder`, `test_download_zip_and_docx_serving` |
| **I**nformation disclosure | Exponer credenciales del proxy guardado a través de `/api/config` | `/api/config` y `/api/settings` solo devuelven el booleano `proxy_configured`, nunca la URL ni la contraseña del proxy | `test_settings_endpoint_persists_and_blocks_raw_paths` |
| **I**nformation disclosure | Que otros equipos de la red vean la página | Escucha solo en `127.0.0.1` | Revisión de código |
| **I**nformation disclosure | Inyectar HTML o JS con títulos o subtítulos maliciosos (XSS) o XML malformado en `.docx` | Las páginas solo usan `textContent` / construcción DOM sin `innerHTML`; `/file` sirve texto plano o adjuntos; `docx_export.py` escapa XML y elimina caracteres de control ilegales | `test_docx_export_builds_valid_ooxml_with_escaped_xml` + revisión de código |
| **D**enegación de servicio | Peticiones POST gigantes o `Content-Length` negativo que bloqueen o agoten memoria | Límite estricto `0 <= Content-Length <= 64 KB` (`400`/`413`); cola web limitada a 20 vídeos | `test_content_length_limits_are_enforced`, `test_batch_extract_queue_skips_existing_handles_errors_and_cancels` |
| **D**enegación de servicio | Una web ajena apaga el programa (`/api/shutdown`) | Igual que CSRF: tipo exacto y `Origin` | `test_post_rejects_disguised_content_type_and_foreign_origin` |
| **D**enegación de servicio | YouTube bloquea la IP | Caché de vista previa (evita doble descarga), reintentos con espera, pausa configurable en cola y proxy opcional por contexto | `test_preview_cache_avoids_duplicate_watch_page_fetch`, `test_retries_network_errors_but_not_definitive_ones` |
| **E**levación de privilegios | Ejecutar programas mediante la API | No hay rutas que ejecuten nada salvo abrir una carpeta validada en el explorador del SO (`os.startfile` / `open` / `xdg-open`) | `test_files_are_only_served_from_inside_a_video_folder` |

## Riesgos aceptados
- **Cadena de suministro:** `youtube-transcript-api` y la lectura de la página dependen de partes no documentadas de YouTube. Mitigación: versiones fijadas, `pip-audit` en CI y Dependabot.
- **Ejecutable sin firma:** quien lo descarga no puede verificar al autor con certificado comercial; solo mediante la huella SHA-256 publicada. Se acepta por el coste del certificado (D-12).
