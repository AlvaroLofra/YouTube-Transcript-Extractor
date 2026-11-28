# Changelog

Todos los cambios relevantes de este proyecto se documentan aquí. Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado [SemVer](https://semver.org/lang/es/).

El proyecto aún no ha publicado ninguna versión numerada. Esta lista se ha reconstruido el 2026-11-03 a partir de `documentacion/guias_y_contexto/PLAN_DE_MEJORAS.md`.

## [Sin publicar]
### Añadido (2026-11-22: interfaz para el usuario final)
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
