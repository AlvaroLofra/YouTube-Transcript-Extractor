# Changelog

Todos los cambios relevantes de este proyecto se documentan aquí. Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado [SemVer](https://semver.org/lang/es/).

El proyecto aún no ha publicado ninguna versión numerada. Esta lista se ha reconstruido el 2026-11-03 a partir de `documentacion/guias_y_contexto/PLAN_DE_MEJORAS.md`.

## [Sin publicar]
### Añadido
- Salidas opcionales: Markdown con enlaces de tiempo, SRT, VTT, un archivo por capítulo y descripción.
- Fecha, duración y vistas del vídeo en los resultados.
- Limpieza opcional de `[Music]`, ♪ y `>>`.
- Interfaz con casillas de formato, botón de copiar, biblioteca con buscador y modo lectura.
- Reintentos, espera entre vídeos y salto de los ya extraídos en el modo lote.
- Proxy HTTP/HTTPS, `config.json` y patrones de nombre de carpeta y archivo.
- Avisos cuando YouTube no responde o cambia su página.

### Cambiado
- Una frase sin cerrar pasa al capítulo siguiente en la versión de lectura, solo con subtítulos con puntuación.
- Si dos vídeos tienen el mismo título, cada uno usa su propia carpeta.
