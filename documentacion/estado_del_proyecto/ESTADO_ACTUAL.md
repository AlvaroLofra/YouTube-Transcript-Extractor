# Estado actual — Extractor de Transcripciones de YouTube

> Última actualización: 2026-11-03 (por Claude Code)
> Repositorio Git local creado el 2026-11-03: rama `main`, sin commits ni remoto.

## 1. Dónde estamos

El programa está completo para el alcance decidido: un vídeo por uso, por consola o desde la web local. Pasan 45 de 45 tests: 42 sin red y 3 con YouTube real (ejecutados el 2026-11-03 en una copia temporal, con Python 3.14.7).

## 2. Comprobado

- [x] `python -m pytest -q -m "not live"`: 42 pasan, en 5,27 s.
- [x] `python -m pytest -q -m live`: 3 pasan, en 26,49 s.
- [x] Prueba manual con un vídeo de 4 h 02 min y 42 capítulos: todos los formatos, la biblioteca, la búsqueda y el lector. Procede de `PLAN_DE_MEJORAS.md` §0; no se repitió en la adopción.

## 3. Pendiente (por valor, sin compromiso)

Procede de `PLAN_DE_MEJORAS.md` §0:
- [ ] 3.6 Vista previa con selección de capítulos.
- [ ] 4.4 Vídeos con restricción de edad: sin solución conocida sin iniciar sesión.
- [ ] 5.1 Empaquetar en `.exe`.
- [ ] 5.3 Atajo para transcribir lo que hay en el portapapeles.
- [ ] Proxy SOCKS.

## 4. Problemas conocidos (sin corregir: la adopción no tocó el código)

| Prioridad | Problema | Dónde |
|---|---|---|
| Media | Dependencias con versión mínima, no fijada; `pytest` se instala también para quien solo usa el programa. | `requirements.txt` |
| Media | Sin CI ni commit inicial: la verificación depende de ejecutarla a mano y aún no hay punto de restauración. | Proyecto |
| Baja | Supera las ~400 líneas de la guía sin un motivo anotado (540 líneas). Dividirlo no es urgente. | `extractor.py` |
| Baja | `INICIAR_EXTRACTOR.bat` no instala las dependencias si faltan, a diferencia de `INICIAR_INTERFAZ.bat`. | `INICIAR_EXTRACTOR.bat` |
| Baja | Accesibilidad y rendimiento de la interfaz no medidos. | `web/` |

## 5. Siguiente paso

Ninguna tarea en curso. Si se retoma, hacer primero el commit inicial y fijar las dependencias.

## 6. Bloqueos

Ninguno. `youtube-transcript-api` y la lectura de la página usan partes no documentadas de YouTube, que pueden cambiar sin aviso.
