# Changelog

Todos los cambios relevantes de este proyecto se documentan aquí. Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado [SemVer](https://semver.org/lang/es/).

Las entradas anteriores a la 1.0.0 se reconstruyeron el 2026-11-03 a partir de `documentacion/guias_y_contexto/PLAN_DE_MEJORAS.md`.

## [Sin publicar]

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
