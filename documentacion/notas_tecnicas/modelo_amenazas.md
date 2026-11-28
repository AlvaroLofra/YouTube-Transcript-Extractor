# Modelo de amenazas (STRIDE) — servidor local

> Revisado: 2026-11-28 (v1.0.0). Alcance: `programa/interfaz.py` y lo que expone al navegador. Plantilla: guía de arquitectura §8.3 de la biblioteca de pautas.

## Qué hay que proteger
- **Los archivos del equipo:** el servidor puede leer y escribir en el disco.
- **El propio programa:** que nadie lo apague, lo use para escribir archivos o abra ventanas sin permiso.
- **No hay cuentas, contraseñas ni datos personales.** El único dato sensible posible es un proxy con usuario y clave en `config.json` (ignorado por Git).

## Flujos de datos
1. **Navegador → servidor (127.0.0.1):** páginas, API JSON y `/file`.
2. **Servidor → YouTube:** oEmbed, página del vídeo y transcripción. Opcionalmente, a través del proxy configurado.
3. **Servidor → disco:** carpetas de destino (la de por defecto y las elegidas con el selector nativo).

## Amenazas y mitigaciones

| STRIDE | Amenaza | Mitigación | Test |
|---|---|---|---|
| **S**uplantación | Una web ajena resuelve su dominio a 127.0.0.1 (DNS rebinding) y usa la API como si fuera la página | Solo se atiende si `Host` es `127.0.0.1:<puerto>` o `localhost:<puerto>` | `test_foreign_host_is_rejected` |
| **S**uplantación | Una web ajena envía un POST a 127.0.0.1 (CSRF) | POST solo con `Content-Type` exacto `application/json` (obliga a preflight CORS) y `Origin` de la propia página si el navegador lo envía | `test_post_requires_json`, `test_post_rejects_disguised_content_type_and_foreign_origin` |
| **T**ampering (manipulación) | Escribir fuera de la carpeta de destino con nombres como `../` | El navegador nunca envía rutas, solo índices. Los nombres pasan por `sanitize_filename`, `safe_folder` y `safe_file`, y se comprueba la carpeta padre | `test_files_are_only_served_from_inside_a_video_folder` |
| **T**ampering | Borrar archivos del usuario al transcribir otra vez | Solo se borran los nombres que genera el programa para ese mismo vídeo (`_remove_previous_outputs`) | `test_retranscribing_replaces_previous_files` |
| **R**epudio | — | No aplica: una sola persona, en su propio equipo | — |
| **I**nformation disclosure (revelación) | Leer archivos del disco mediante `/file` | Solo `<carpeta de destino>/<carpeta>/<archivo>` y `capitulos/`, validado | `test_files_are_only_served_from_inside_a_video_folder`, `test_chosen_folder_is_used_and_served` |
| **I**nformation disclosure | Que otros equipos de la red vean la página | Escucha solo en 127.0.0.1 | Revisión de código |
| **I**nformation disclosure | Inyectar HTML o JS con títulos o subtítulos maliciosos (XSS) | Las páginas solo usan `textContent`, sin `innerHTML`; `/file` sirve `text/plain` | Revisión de código (2026-11-28) |
| **D**enegación de servicio | Una web ajena apaga el programa (`/api/shutdown`) | Igual que CSRF: tipo exacto y `Origin` | `test_post_rejects_disguised_content_type_and_foreign_origin` |
| **D**enegación de servicio | YouTube bloquea la IP | Reintentos con espera, mensaje claro y proxy opcional | `test_retries_network_errors_but_not_definitive_ones` |
| **E**levación de privilegios | Ejecutar programas mediante la API | No hay rutas que ejecuten nada salvo abrir una carpeta validada (`os.startfile` sobre una carpeta) | `test_files_are_only_served_from_inside_a_video_folder` (validación) |

## Riesgos aceptados
- **Cadena de suministro:** `youtube-transcript-api` y la lectura de la página dependen de partes no documentadas de YouTube. Mitigación: versiones fijadas, `pip-audit` en CI y Dependabot.
- **`.exe` sin firma:** quien lo descarga no puede verificar al autor; solo la huella SHA-256 publicada. Se acepta por el coste del certificado (D-12).
