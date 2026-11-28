# Estado actual — Transcriptor de vídeos (para YouTube)

> Última actualización: 2026-11-28 (sesión «mejoras de usabilidad, robustez, Word y multiplataforma tras v1.0.0»)
> Repositorio público: https://github.com/AlvaroLofra/YouTube-Transcript-Extractor (rama `main`). **v1.0.0 publicada en Releases; cambios siguientes pendientes de etiquetar en `## [Sin publicar]`.**

## 1. Dónde estamos

Se han implementado en código, pruebas y documentación las **tres fases completas del plan de mejoras** diseñadas para convertir la v1.0.0 en una aplicación cómoda y resistente para cualquier usuario no técnico:
- **Correcciones y optimizaciones (Fase 1):** arreglados estilos rotos en `lector.html`, enlaces `/live/`, protección de rutas largas `MAX_PATH` en Windows, sincronización de UI al fallar/cambiar vídeo, doble clic rápido y carpetas de solo lectura en `lanzador.py`, apertura de carpetas en macOS/Linux, límite `Content-Length` (64 KB), proxy aislado por hilo, caché de vista previa en paralelo (mitad de peticiones a YouTube), lectura parcial de cabeceras en disco, miniatura perezosa y párrafos legibles en subtítulos automáticos sin puntuación.
- **Experiencia sin fricción (Fase 2):** panel de **Ajustes** persistentes en la web (`config.json`, con carpeta fija mediante selector nativo — D-15), Biblioteca con búsqueda sin tildes, filtros por canal/idioma, descarga ZIP y eliminación segura (Papelera en Windows), modo lectura con buscador interno, vista continua/con tiempos clicables, copia por capítulo, tema manual e imprimir a PDF, Drag & Drop, `?url=` y comprobador discreto de actualizaciones.
- **Alcance ampliado y multiplataforma (Fase 3):** exportación a **Word (`.docx`)** sin dependencias externas (`docx_export.py`), selector opcional de idioma/traducción en la web (D-16), cola rápida cancelable de hasta 20 vídeos en la web (D-17), bookmarklet de 1 clic, empaquetado y CI multiplataforma (Windows, macOS y Linux) y generador de manifiestos Winget (D-18).
- **Arquitectura sana (D-13):** extracción de `destinos.py`, `guardado.py` y `trabajos.py`; la lógica de la página principal va en `web/index.js` y `web/paneles.js`. Todos los ficheros por debajo de 650 líneas (`extractor.py` 593, `interfaz.py` 534, `web/index.js` 605, `web/index.html` 193).
- **Revisión posterior (misma fecha, ver `2026-11-28_revision-cambios-v1-2.md`):** corregida la publicación en Releases (`GH_REPO`), el test `live` del recorte de rutas, la caché de páginas fallidas, la ruta única de lectura/escritura de Ajustes, la validación antes de guardar `config.json` y el enlace de actualización.

## 2. Comprobado

- [x] `python -m ruff check programa`: limpio.
- [x] `python -m pytest programa -q` **incluidos los `live`**: 93 tests pasan.
- [x] `python -m pip_audit -r programa/requirements.txt`: sin vulnerabilidades conocidas (sin dependencias nuevas). Ejecutado por el agente anterior, no repetido en la revisión.
- [x] En el navegador: carga la página, la Biblioteca, el modal de Ajustes y la vista previa con `?url=`, sin errores en consola.

## 3. No comprobado

- Abrir un `.docx` generado en Microsoft Word o LibreOffice.
- La cola de varios vídeos, el lector con tiempos y la impresión a PDF en el navegador.
- Compilación real del `.exe` y de los paquetes de macOS/Linux (se validará con la etiqueta). `macos-latest` solo genera la versión para Mac con chip Apple; Gatekeeper puede bloquearla al no estar firmada.
- Pendiente de confirmar por el usuario: que D-15/D-17 (que cambian D-03 y D-11) estaban aprobadas y si el aviso de actualizaciones debe venir activado por defecto.

## 4. Siguiente paso

1. Revisar manualmente la nueva interfaz abriendo `Transcribir video de YouTube.bat` (o `python programa/interfaz.py`) y probar un vídeo real + un `.docx`.
2. Cuando quieras publicar estos cambios: subir `programa/version.py` (p. ej. a `1.2.0`), mover `## [Sin publicar]` en `CHANGELOG.md` a `## [1.2.0]`, hacer commit, push y crear la etiqueta `v1.2.0` para que GitHub Actions publique los paquetes de Windows, macOS y Linux.
3. Opcional: fusionar las PR pendientes de Dependabot tras comprobar `pytest` (incluidos `live`) y, una vez publicada la Release, generar los manifiestos Winget con `programa/herramientas/winget/generar_manifiesto.py`.

## 5. Futuras mejoras pendientes

| Ítem | Descripción y estado actual |
|---|---|
| **3.6 Selección de capítulos** | Elegir qué capítulos guardar antes de procesar. Valor bajo: ya existe un archivo por capítulo y botón de copiar por capítulo. |
| **4.4 Vídeos con restricción de edad** | Bloqueo externo de `youtube-transcript-api`; la vista previa ya avisa antes de transcribir. |
| **Firma digital del `.exe`** | Quitaría el aviso de SmartScreen. Descartado por coste (D-12); mitigado con `.sha256` y plantilla Winget. |

## 6. Problemas conocidos

| Prioridad | Problema | Dónde | Estado |
|---|---|---|---|
| Baja | Si el navegador descarta la pestaña más de 15 min, el programa se cierra. La página lo avisa y basta con volver a abrirlo. | `interfaz.py` (vigilante) | Aceptado (D-10) |
| Baja | Al transcribir otra vez, la carpeta conserva su nombre antiguo aunque el vídeo haya cambiado de título. | `guardado.save_outputs` | A propósito: así no se duplica |
| Baja | Vídeos con restricción de edad. | Externo | Bloqueo externo documentado |

## 7. Bloqueos

Ninguno. `youtube-transcript-api` y la lectura de la página dependen de partes no documentadas de YouTube.

## 8. Eliminado a propósito (no recrear)

- `INICIAR_INTERFAZ.bat`, `INICIAR_EXTRACTOR.bat`, `INICIAR_DESDE_PORTAPAPELES.bat` y `COMPILAR_EXE.bat` en la raíz.
- `Extractor.exe` e `Interfaz.exe` (sustituidos por un único `Transcriptor`).
- Reescribir en Rust (descartado en D-12).
