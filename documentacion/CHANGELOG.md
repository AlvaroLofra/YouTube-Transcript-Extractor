# Changelog

Todos los cambios relevantes de este proyecto se documentan aquí. Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado [SemVer](https://semver.org/lang/es/).

Las entradas anteriores a la 1.0.0 se reconstruyeron el 2026-11-03 a partir de `documentacion/guias_y_contexto/PLAN_DE_MEJORAS.md`.

## [Sin publicar]

### Añadido
- **Exportación a Word (`.docx`)** sin dependencias externas (`programa/docx_export.py`): documento OOXML con metadatos, encabezados de capítulo navegables (`Heading 2`) y texto limpio, disponible en la web, consola (`-f docx`) y Biblioteca.
- **Panel de Ajustes en la interfaz web:** permite guardar formatos por defecto, limpieza, carpeta fija (elegida con el selector nativo), proxy opcional y comprobación de actualizaciones en `config.json` sin editar archivos a mano (D-15).
- **Atajo en 1 clic desde YouTube (Bookmarklet)** y soporte de `?url=` al abrir la página principal, además de **arrastrar y soltar enlaces (Drag & Drop)** directamente sobre la web.
- **Biblioteca enriquecida:** búsqueda **sin importar tildes**, filtros por canal e idioma, descarga de la carpeta completa en **ZIP** (`/api/download-zip`), descarga como adjunto (`?download=1`) y botón **Eliminar** con confirmación (envía a la Papelera en Windows).
- **Modo lectura mejorado:** buscador interno sin tildes con navegación `▲`/`▼` y `Enter`, alternancia entre vista **Lectura** y **Con tiempos clicables**, botón **Copiar capítulo** en cada sección, tema visual manual (**Auto / Claro / Oscuro**) e **Imprimir / Guardar como PDF** (`@media print`).
- **Acciones rápidas para IA en el resultado:** conteo de palabras y tiempo de lectura, «Copiar con tiempos», «Copiar texto», «Descargar ZIP» y botón «Copiar» por cada capítulo.
- **Selector opcional de idioma y traducción en la vista previa web** (manteniendo el idioma original como valor por defecto; D-16).
- **Cola rápida de varios enlaces en la web** (hasta 20 vídeos pegados, con salto de ya transcritos, progreso por vídeo, cancelación y reintento de fallidos; D-17).
- **Comprobación discreta de actualizaciones** contra GitHub Releases (`/api/check-update`), con botón manual y opción en Ajustes.
- **Soporte para enlaces de directos (`/live/<ID>`)** tanto en Python como en la interfaz web.
- **Empaquetado y CI multiplataforma:** `build_exe.py` y `publicar.yml` ahora generan paquetes portables para Windows (`.zip`), macOS (`.zip`) y Linux (`.tar.gz`); `pruebas.yml` corre también en Linux (`ubuntu-latest`); plantilla generadora de manifiestos **Winget** (`programa/herramientas/winget/generar_manifiesto.py`).

### Cambiado
- **Vista previa más rápida y con menos peticiones a YouTube:** metadatos, página HTML y subtítulos se cargan en paralelo y se cachean en memoria 5 minutos para reutilizarse al pulsar «Transcribir» (evitando descargar dos veces el HTML de YouTube y reduciendo el riesgo de bloqueos de IP).
- **Reproductor perezoso con miniatura:** la vista previa muestra la miniatura del vídeo y solo carga el `<iframe>` de YouTube si el usuario pulsa reproducir o un capítulo (evitando confusión cuando el autor desactiva la inserción externa).
- **Párrafos más legibles en subtítulos automáticos sin puntuación:** `group_paragraphs` pasa a complejidad $O(n)$ e introduce cortes suaves cuando no hay signos de puntuación.
- **Lectura más rápida del disco:** la Biblioteca y la detección de duplicados leen solo los primeros 1,2–1,5 KB de cada archivo en lugar de cargarlo entero en RAM.
- **Modularización (D-13):** extracción de `programa/destinos.py`, `programa/guardado.py` y `programa/trabajos.py` para mantener todos los módulos por debajo de 650 líneas.
- **Títulos unificados:** actualizados los restos del nombre antiguo en `Transcribir video de YouTube.bat`, `cli.py`, `consola.bat` y `portapapeles.bat` según D-14.

### Corregido
- **Estilos rotos en el modo lectura (`lector.html`):** corregidas las clases inexistentes `.sec` → `.btn`, la variable `var(--accent)` → `var(--red)` y añadido `rel="noopener"` en enlaces externos.
- **Rutas largas en Windows (`MAX_PATH` = 260 caracteres):** recorte automático y seguro de carpeta y nombre base cuando la carpeta de destino tiene una ruta larga (p. ej. `OneDrive` o `Descargas`), conservando siempre el ID del vídeo.
- **Desincronización de la interfaz al fallar o cambiar de vídeo durante una transcripción:** tras un error el botón muestra «Reintentar» (y respeta si el vídeo actual no tiene subtítulos); si se pega otro vídeo mientras termina el anterior, el resultado viejo ya no pisa la vista previa nueva.
- **Doble clic rápido y carpetas de solo lectura en `lanzador.py`:** mutex/lock de arranque contra instancias duplicadas y respaldo automático de `.puerto`, `registro.log` y `config.json` en la carpeta de usuario si el directorio del programa no admite escritura.
- **«Abrir carpeta» fuera de Windows:** soporte real con `open` en macOS y `xdg-open` en Linux.
- **Seguridad y concurrencia del servidor local:** límite estricto de `Content-Length` (0 a 64 KB, devolviendo `400`/`413`), bloqueo en `EXTRA_ROOTS` (`ROOTS_LOCK`) y proxy aislado por contexto (`ContextVar`) entre hilos.

## [1.0.0] - 2026-11-28
Primera versión publicable.

### Añadido
- **`Transcriptor.exe` portable** para Windows, sin necesidad de Python: sin ventana de consola, con icono propio y versión en Propiedades. Se publica como `.zip` con su huella SHA-256, con un enlace fijo de descarga a la última versión en el README.
- Número de versión visible: pie de la página, `--version` en la consola y `/api/ping`.
- Licencia MIT, aviso legal (no afiliado a YouTube ni a Google) y créditos de terceros (`documentacion/CREDITOS.md`).
- Pruebas automáticas en GitHub (ruff, tests y pip-audit), publicación automática del `.exe` al crear una versión, y Dependabot.
- En la página principal, las flechas del teclado cambian entre «Transcribir» y «Biblioteca».
- Avisos cuando el idioma pedido con `-l` no existe o la traducción no es posible.

### Cambiado
- Nombre visible: **Transcriptor de vídeos (para YouTube)**.
- Transcribir otra vez un vídeo reutiliza su carpeta, aunque haya cambiado el título, y **sustituye** los archivos anteriores (también `capitulos/`). Los demás archivos de la carpeta no se tocan.
- El aviso «ya transcrito» explica si se sustituirá o si se creará otra copia en la carpeta elegida.
- Solo se aceptan enlaces de dominios de YouTube, y un ID con caracteres de más se rechaza en vez de recortarse.
- El modo lote acepta listas guardadas con el Bloc de notas (BOM) y comentarios con sangría, y termina con código 1 si falla algún vídeo.
- Versión mínima de Python: 3.11.

### Corregido
- **Seguridad:** otra web abierta en el navegador podía enviar órdenes al programa (apagarlo, transcribir o abrir carpetas) disfrazando el tipo de contenido. Ahora se exige el tipo exacto y se comprueba el origen.
- El lanzador fallaba en redes con proxy del sistema (empresa o universidad): decía que el programa no arrancaba.
- Capítulos repetidos si la página traía varias listas.
- En el lector, dos capítulos con el mismo título enlazaban al mismo minuto.
- Vídeos con títulos que Windows reserva (`CON`, `AUX`…) o con caracteres de control no se podían guardar.

### Ya incluido antes de la 1.0.0 (2026-11-22)
- Lanzador único `Transcribir video de YouTube.bat`. Abre el programa sin ventana negra y, si ya está abierto, lo reutiliza.
- Botón «Cerrar programa» y cierre automático 15 min después de cerrar la página.
- Vista previa antes de transcribir:
  - vídeo incrustado y mapa de capítulos clicable;
  - título, canal, duración, fecha y vistas;
  - idioma que se usará;
  - aviso si el vídeo no tiene subtítulos o si ya lo habías transcrito.
- Barra de progreso con los pasos reales de la transcripción.
- Elegir la carpeta de destino con el selector de Windows («Cambiar…»), con `transcripciones/` como la de siempre.
- Protección de la página local frente a otras webs (cabecera `Host`).

### Cambiado (2026-11-22)
- La carpeta principal solo contiene el lanzador, `README.md`, `AGENTS.md`, `transcripciones/`, `documentacion/` y `programa/` (todo el código, los tests y las herramientas).
- `config.json` va en `programa/`, y este registro de cambios en `documentacion/`.
- Los lanzadores de consola, portapapeles y compilación pasan a `programa/herramientas/`, y el `.exe` se genera en `programa/dist/`.
- La biblioteca y el lector se separan en `programa/biblioteca.py`.

### Eliminado (2026-11-22)
- `INICIAR_INTERFAZ.bat` (sustituido por el lanzador único) y los restos generados de la raíz (`build/`, `dist/` con el `.exe` antiguo y cachés).

### Añadido (hasta 2026-11-07)
- Detección y atajo de portapapeles: flag `--clipboard` (`-c`) en CLI, sugerencia automática en modo interactivo y botón «📋 Pegar» en la web local.
- Lanzador Windows `INICIAR_DESDE_PORTAPAPELES.bat`.
- Soporte para proxies SOCKS4 y SOCKS5 vía `PySocks` en `ytpage.py` y `extractor.py`.
- Script y lanzador de compilación para Windows en ejecutables independientes `.exe` (`build_exe.py` y `COMPILAR_EXE.bat`).
- Archivo de dependencias de desarrollo `requirements-dev.txt`.
- Salidas opcionales: Markdown con enlaces de tiempo, SRT, VTT, un archivo por capítulo y descripción.
- Fecha, duración y vistas del vídeo en los resultados.
- Limpieza opcional de `[Music]`, ♪ y `>>`.
- Interfaz con casillas de formato, botón de copiar, biblioteca con buscador y modo lectura.
- Reintentos, espera entre vídeos y salto de los ya extraídos en el modo lote.
- Proxy HTTP/HTTPS, `config.json` y patrones de nombre de carpeta y archivo.
- Avisos cuando YouTube no responde o cambia su página.

### Cambiado
- Modularización de `extractor.py` (< 400 líneas): lógica de consola e interactiva separada en `cli.py` manteniendo re-exportación total para compatibilidad.
- Versiones de dependencias fijadas estrictamente en `requirements.txt`.
- `INICIAR_EXTRACTOR.bat` ahora comprueba e instala dependencias automáticamente si faltan.
- Una frase sin cerrar pasa al capítulo siguiente en la versión de lectura, solo con subtítulos con puntuación.
- Si dos vídeos tienen el mismo título, cada uno usa su propia carpeta.
