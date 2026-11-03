# Estado actual — Extractor de Transcripciones de YouTube

> Última actualización: 2026-11-03 (sesión de mejoras técnicas y funcionales)
> Repositorio Git local: rama `main`, con commit inicial.

## 1. Dónde estamos

El programa está completo, optimizado y verificado:
- Extracción por consola o web local de un vídeo por uso.
- Doble versión obligatoria con y sin marcas de tiempo, división por capítulos, formatos opcionales (MD, SRT, VTT, JSON, archivos de capítulo, descripción).
- Atajo de portapapeles en consola (`--clipboard`), modo interactivo inteligente y botón «📋 Pegar» en la web local.
- Soporte para proxies HTTP/HTTPS y SOCKS (SOCKS4/SOCKS5) vía `PySocks`.
- Código modularizado: `extractor.py` (< 400 líneas) y `cli.py` (interfaz de comandos).
- Script de empaquetado para Windows en `.exe` (`build_exe.py` y `COMPILAR_EXE.bat`).
- Dependencias fijadas en `requirements.txt` y dependencias de desarrollo separadas en `requirements-dev.txt`.
- Pasan **49 de 49 tests**: 46 sin red (5,25 s) y 3 con YouTube real (12,83 s), en Python 3.14.7.

## 2. Comprobado

- [x] `python -m pytest -q -m "not live"`: 46 pasan, en 5,25 s.
- [x] `python -m pytest -q -m live`: 3 pasan, en 7,58 s (total suite: 49 en 12,83 s).
- [x] Commit inicial en Git local realizado en `main`.
- [x] Detección de portapapeles probada en Windows nativo y en suite automatizada.
- [x] Soporte de proxy SOCKS probado y verificado mediante handler `SocksiPyHandler`.
- [x] Lanzadores `.bat` actualizados con comprobación automática de dependencias.
- [x] Prueba manual con un vídeo de 4 h 02 min y 42 capítulos: todos los formatos, la biblioteca, la búsqueda y el lector.

## 3. Futuras mejoras pendientes (registradas para próximas iteraciones)

| Ítem | Descripción y Estado actual |
|---|---|
| **3.6 Vista previa con selección de capítulos** | Permitir seleccionar en la interfaz qué capítulos concretos se quieren guardar antes de procesar el archivo. Quedó postergada por bajo valor relativo actual, dado que el programa ya genera automáticamente un archivo independiente por cada capítulo en la subcarpeta `capitulos/`. |
| **4.4 Vídeos con restricción de edad** | Limitación externa de la librería `youtube-transcript-api` (el soporte de cookies está roto actualmente aguas arriba). Actualmente el programa muestra un mensaje de error claro explicando la restricción. Si la librería base corrige las cookies o se integra una alternativa sin cookies, podrá retomarse. |
| **Auditoría de Accesibilidad Web** | Medición formal con DevTools/Lighthouse de a11y y contraste en `web/index.html` y `web/lector.html`. |
| **Integración Continua (CI)** | Automatización de tests en GitHub Actions / GitLab CI una vez se configure un repositorio remoto. |

## 4. Problemas conocidos

| Prioridad | Problema | Dónde | Estado |
|---|---|---|---|
| Baja | Accesibilidad y rendimiento de la interfaz no medidos formalmente con auditoría Lighthouse. | `web/` | Pendiente (futura mejora) |
| Baja | Vídeos con restricción de edad requieren inicio de sesión no soportado por YouTube sin API. | Externo / YouTube | Bloqueo externo documentado |

## 5. Siguiente paso

Todas las mejoras de código y funcionalidades priorizadas han sido implementadas y probadas. El siguiente paso cuando se desee publicar será conectar un remoto de Git y configurar CI.

## 6. Bloqueos

Ninguno. `youtube-transcript-api` y la lectura de la página usan partes no documentadas de YouTube, que pueden cambiar sin aviso.
