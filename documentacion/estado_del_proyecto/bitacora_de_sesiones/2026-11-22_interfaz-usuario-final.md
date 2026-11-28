# Bitácora de sesión: 2026-11-22 — Interfaz para el usuario final y raíz limpia

- **Agente:** Claude Code (Claude Opus 5.5)
- **Rama:** `main` (sin commit: pendiente de que el usuario lo pida)

## 1. Objetivo
Petición del usuario: reorientar el proyecto al usuario final, es decir, a sí mismo.
- Dejar en la raíz solo lo básico, con un único ejecutable bien nombrado y `AGENTS.md` como entrada.
- Que el ejecutable reciba un vídeo, lo previsualice y dé las opciones de transcripción.
- Barra de progreso.
- Elegir dónde guardar, con `transcripciones/` por defecto.
- Actualizar rutas y documentación.

Decisiones del usuario en el plan:
- Ventana de Python **oculta**, con autocierre.
- **Borrar** los restos generados, incluido el `.exe` antiguo.

## 2. Punto de partida
- La raíz tenía 25 elementos: 3 lanzadores, código, tests, compilación y `build/`/`dist/`.
- La interfaz hacía la transcripción en una sola petición, sin progreso ni vista previa, y siempre en `transcripciones/`.
- Pasaban 49 tests.
- Había cambios sin commit en `cli.py`/`extractor.py` (UTF-8 en consola e importaciones diferidas). Se conservaron.

## 3. Trabajo realizado
- **Reorganización (D-09, sustituye a D-07):**
  - Con `git mv`, el código, `web/`, `tests/`, `pytest.ini`, los requisitos y la plantilla de configuración pasan a `programa/`.
  - Los `.bat` secundarios y `build_exe.py` pasan a `programa/herramientas/`, y `CHANGELOG.md` a `documentacion/`.
  - Se borraron `INICIAR_INTERFAZ.bat`, `build/`, `dist/` y las cachés.
  - `extractor.PROJECT_ROOT` mantiene `transcripciones/` en la raíz.
- **Lanzador (D-10):**
  - El `.bat` de la raíz comprueba Python y las dependencias y llama a `programa/lanzador.py`.
  - El lanzador reutiliza la instancia viva (`.puerto` + `/api/ping`) o arranca `interfaz.py --auto-close` desacoplado y sin ventana, con la salida en `registro.log`. Después espera y abre el navegador.
  - El vigilante del servidor apaga el programa tras 15 min sin peticiones si no hay trabajos, y existe `POST /api/shutdown`.
- **Núcleo (`extractor.py`):**
  - Funciones nuevas: `preview_video`, `original_transcript_info` (sobre `_list_transcripts`, que reúne los mensajes de error), `find_extracted` y `describe_transcript`.
  - `process_youtube_video(progress=...)` con `PROGRESS_STEPS`.
- **Servidor (`interfaz.py`):**
  - Validación de `Host`.
  - Transcripción como trabajo en segundo plano (`/api/extract` → `/api/job`) y `/api/preview`.
  - Carpetas de destino por índice, con selector nativo tkinter puesto delante con `AttachThreadInput` (D-11).
  - La biblioteca y el lector pasan a `biblioteca.py`.
- **Página:**
  - `index.html` rehecho con el flujo enlace → vista previa → opciones → progreso → resultado.
  - `comun.js` nuevo, con ping, aviso de cerrado y «Cerrar programa».
  - `estilo.css` rehecho:
    - Bahnschrift y Segoe UI, ambas del sistema y sin descargas.
    - Pieza distintiva: la barra de tiempo segmentada, que hace de mapa de capítulos y de barra de progreso.
  - `lector.html` adaptado a `root`.
- **Tests:** de 49 a 62.
  - Vista previa, progreso, destino elegido, diálogo cancelado u ocupado, `Host` ajeno, cierre, vigilante, lanzador, `find_extracted`, rutas y `original_transcript_info`.
  - El test del destino no validado se reforzó tras ver que una mutación no lo detectaba.

## 4. Ficheros afectados
- **Nuevos:**
  - `Transcribir video de YouTube.bat`
  - `programa/lanzador.py`, `programa/biblioteca.py`, `programa/web/comun.js`
  - esta bitácora
- **Movidos:** todo el código y los tests a `programa/`, las herramientas a `programa/herramientas/` y `CHANGELOG.md` a `documentacion/`.
- **Reescritos o modificados:**
  - `programa/extractor.py`, `programa/interfaz.py`, `programa/web/*`
  - `programa/tests/*`, `programa/herramientas/*`
  - `README.md`, `AGENTS.md`, `.gitignore`, `programa/config.ejemplo.json`
  - `INSTRUCCIONES.md`, `mapa_codigo.md`, `DECISIONES.md`, `ESTADO_ACTUAL.md`, `00_INDICE.md`, `CHANGELOG.md` y `PLAN_DE_MEJORAS.md` §0
- **Borrados:** `INICIAR_INTERFAZ.bat`, `build/`, `dist/` y cachés.

## 5. Verificación
```text
python -m pytest programa -q                     # 62 passed in 16.89s
```
- **Lanzador:**
  - El `.bat` devuelve 0 y el servidor queda oculto.
  - La segunda ejecución reutiliza la instancia, y un `.puerto` de un proceso muerto no le confunde.
  - Autocierre con `EXTRACTOR_IDLE_SECONDS=4`.
  - «Cerrar programa» mata el proceso y borra `.puerto`.
- **Navegador, con Bro Code:**
  - Vista previa (vídeo incrustado, 42 capítulos, «English (en) (subtítulos automáticos)», aviso «ya transcrito»).
  - Progreso: 4 pasos en 3,6 s.
  - Resultado, biblioteca («flexbox»: 2 vídeos) y lector (42 secciones, 3 marcas).
- **Selector nativo:**
  - La primera versión salía sin foco y en la esquina. Se corrigió y ahora sale centrado, delante y con foco.
  - «Cancelar» funciona.
  - No se pudo elegir una carpeta con la herramienta de escritorio, que no deja escribir en el campo «Folder»: queda para probar a mano.
- **`.exe`:**
  - `build_exe.py` compila los dos.
  - `Interfaz.exe` sirve la página, guarda junto al `.exe` y se cierra con el botón.
  - Lo compilado se borró.
