# Bitácora — 2026-11-28 — Revisión de los cambios de las Fases 1–3 (camino a v1.2.0)

**Agente:** Claude Code · **Petición:** revisar los cambios hechos por otro agente (ver `2026-11-28_mejoras-usabilidad-v1-2.md`) y corregir lo encontrado.

## Revisión
- Seguridad de la interfaz intacta (Host, Origin, `application/json`, tamaño máximo, solo índices de carpeta, `safe_folder`/`safe_file`, borrado con `describe_folder`). La web no usa `innerHTML`.
- `.docx` generado comprobado con caracteres especiales: XML válido.
- Fallos encontrados: la publicación en Releases fallaría y un test `live` no estaba actualizado. Además, varios detalles menores.

## Correcciones
| Problema | Corrección |
|---|---|
| `publicar.yml`: el paso `publicar` no descarga el repositorio, así que `gh release create` no sabe dónde publicar | `GH_REPO: ${{ github.repository }}` |
| `test_live_extraction_smoke` fallaba: la carpeta temporal de pytest es larga y el nuevo recorte `MAX_PATH` acorta el nombre | El test calcula el nombre esperado con `build_names` + `_fit_path_lengths` |
| La caché de vista previa guardaba también una lectura fallida de la página (5 min sin capítulos al transcribir) | Solo se guarda si la página se leyó sin avisos. Test `test_preview_cache_ignores_failed_page_read` |
| Ajustes con la carpeta del programa de solo lectura: se guardaban en la carpeta del usuario pero se seguían leyendo del `config.json` del programa | Una sola ruta para leer y guardar (`extractor.user_config_path`, `fallback_config_path`, `dir_is_writable`). La primera vez parte del `config.json` existente. Test nuevo |
| `save_user_config` escribía antes de validar (el comentario decía lo contrario) | Escribe en `.json.tmp`, valida con `load_config` y solo entonces sustituye. Test nuevo |
| `index.html` tenía 948 líneas (> ~650, D-13/D-14) | Lógica separada: `web/index.js` (605: transcribir, cola, resultado) y `web/paneles.js` (156: biblioteca y Ajustes). `index.html` queda en 193. Rutas añadidas a `STATIC` y a `test_pages_are_served` |
| Enlace de actualización tomado sin validar de la respuesta de GitHub | Solo se acepta si es de las Releases de este repositorio. Si no, se usa el enlace oficial |
| Mutex de arranque en Windows sin `restype`, lo que en 64 bits podía recortar el manejador | `argtypes`/`restype` con `wintypes.HANDLE`. Comentario corregido (el candado dura toda la sesión del `.exe`) |
| `.gitignore` sin los temporales nuevos | `.arranque.lock`, `.write_probe`, `.cfg_probe`, `config.json.tmp` |
| El aviso de actualizaciones conecta con GitHub y viene activado, sin decirlo | Nota de privacidad en `README.md` |

## Verificación
- `python -m ruff check programa`: limpio.
- `python -m pytest programa -q` (incluidos los `live`): **93 passed**.
- Navegador (servidor local en el puerto 8799): carga la página, la Biblioteca, el modal de Ajustes y la vista previa con `?url=`. Sin errores en consola.

## No comprobado
- Abrir un `.docx` real en Word o LibreOffice.
- Compilación y ejecución real de los paquetes de macOS y Linux. `macos-latest` solo genera la versión para Mac con chip Apple, y Gatekeeper puede bloquear el programa al no estar firmado.
- La cola de varios vídeos y la impresión a PDF en el navegador.

## Pendiente de decisión
- Confirmar que D-17 (cola en la web) y D-15 (carpeta fija desde Ajustes), que cambian D-03 y D-11, fueron aprobadas por el usuario.
- Si el aviso de actualizaciones debe venir activado por defecto.
