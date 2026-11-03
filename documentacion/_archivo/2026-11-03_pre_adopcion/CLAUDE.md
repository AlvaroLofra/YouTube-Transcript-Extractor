# Guía Maestra de Contexto y Reglas Operativas — Extractor Transcripciones YouTube

> **Instrucción para el Agente de IA (Claude Code / Gemini / Antigravity):**
> Este repositorio contiene una utilidad en Python para extraer transcripciones oficiales de YouTube (un vídeo cada vez) con y sin marcas de tiempo, divididas por capítulos cuando existen. Sigue estas directrices para cualquier modificación o ampliación. Backlog y decisiones: `PLAN_DE_MEJORAS.md`.

---

## 1. Visión General del Proyecto
- **Propósito:** Extracción rápida y estructurada de transcripciones oficiales (manuales o auto-generadas) de YouTube sin API key, en el idioma original del vídeo. Genera siempre `_CON_TIEMPOS.txt` y `_SIN_TIEMPOS.txt` y, opcionalmente, Markdown, SRT, VTT, JSON, un archivo por capítulo y la descripción.
- **Puntos de entrada:** `extractor.py` (CLI) e `interfaz.py` (web local), con lanzadores `INICIAR_EXTRACTOR.bat` e `INICIAR_INTERFAZ.bat`.
- **Decisiones del usuario (no revertir sin preguntar):** sin Whisper/IA de audio; un vídeo por uso (sin listas/canales); sin integración con Claude/MCP; Markdown, limpieza del texto y archivos por capítulo son **opcionales**.

---

## 2. Mapa del Repositorio
```text
Extractor Transcripciones YouTube/
├── extractor.py            <- Pipeline, transcripción (idioma original), nombres/guardado, configuración y CLI
├── ytpage.py               <- Página pública de YouTube: capítulos, metadatos, oEmbed, proxy (sin red = devuelve vacío + avisos)
├── formatos.py             <- Construcción de formatos (txt, md, srt, vtt, capítulos), limpieza, párrafos. Sin red ni disco
├── interfaz.py             <- Servidor web local (http.server stdlib, 127.0.0.1): extraer, biblioteca, lector
├── web/                    <- index.html (transcribir + biblioteca), lector.html (modo lectura), estilo.css
├── INICIAR_INTERFAZ.bat    <- Lanzador de la interfaz (doble clic)
├── INICIAR_EXTRACTOR.bat   <- Lanzador de la consola interactiva
├── config.ejemplo.json     <- Plantilla de config.json (opcional, junto a extractor.py)
├── requirements.txt        <- Dependencias (youtube-transcript-api, pytest)
├── pytest.ini              <- Registra el marcador `live`
├── INSTRUCCIONES.md        <- Guía de uso para el usuario final
├── PLAN_DE_MEJORAS.md      <- Investigación de competencia, backlog y estado de implementación
├── README.md               <- Resumen y comandos
├── CLAUDE.md               <- Este archivo
├── tests/
│   ├── conftest.py         <- Vídeo falso (página + transcripción) para pruebas sin red
│   ├── test_extractor.py   <- Pruebas básicas; las `live` usan YouTube real
│   ├── test_offline.py     <- Página, formatos, nombres, reintentos, config, proxy (sin red)
│   └── test_interfaz.py    <- Servidor real en puerto libre: API, rutas seguras, biblioteca, lector
└── transcripciones/        <- Salida: una carpeta por vídeo
```

---

## 3. Reglas Técnicas Inmutables
1. **Doble Versión Obligatoria:** Toda extracción genera `_CON_TIEMPOS.txt` y `_SIN_TIEMPOS.txt`. Los demás formatos son opcionales.
2. **Cero Dependencia de Claves de API:** Metadatos vía oEmbed público y la página pública del vídeo; transcripciones vía `youtube-transcript-api`.
3. **Compatibilidad con todas las URLs de YouTube:** `/watch?v=`, `youtu.be/`, `/shorts/`, `/embed/` e IDs directos.
4. **Nombres Seguros:** Todo nombre de archivo/carpeta pasa por `sanitize_filename` (y sin punto/espacio final en carpetas). Patrones configurables con `{title} {channel} {date} {id}`.
5. **UTF-8:** Toda lectura/escritura especifica `encoding="utf-8"`.
6. **Capítulos:** Si el vídeo tiene capítulos, todas las versiones se dividen por capítulo (oficiales de `ytInitialData`; si no, marcas de la descripción). La versión con tiempos corta siempre por tiempo exacto; solo la versión de lectura (`reading_sections`) mueve una frase sin cerrar al capítulo siguiente.
7. **`ytpage.py` nunca lanza excepciones** por red o formato: devuelve vacío y `warnings` (sin conexión / YouTube cambió su página). Los avisos llegan al resultado, a la consola y a la interfaz.
8. **Una carpeta por vídeo:** `transcripciones/<patrón de carpeta>/`. Si ya existe con transcripciones de OTRO vídeo, se añade ` (ID)`. Resultado: `result["folder"]` (Path) y `result["files"]` (solo archivos).
9. **Idioma original por defecto:** sin `-l`, `pick_original_transcript` elige el idioma de la pista auto-generada (siempre el hablado), prefiriendo una manual en ese idioma. La interfaz nunca traduce.
10. **Limpieza opcional:** `clean_snippets` solo afecta a los formatos de texto; el JSON conserva el original. Por defecto se mantiene el texto tal cual.
11. **Interfaz solo local y segura:** escucha en 127.0.0.1; los POST exigen `application/json`; `/file` solo sirve `<carpeta de salida>/<carpeta>/<archivo>` (y `capitulos/`), validando con `safe_folder`/`safe_file`; solo se sirven las páginas de `STATIC`. Sin dependencias adicionales.
12. **Configuración:** valores por defecto < `config.json` < opciones de consola. Claves desconocidas = error claro.

---

## 4. Checklist de Verificación Pre-Commit
```bash
python -m pytest -q                 # todo (incluye pruebas con YouTube real)
python -m pytest -q -m "not live"   # solo sin internet (rápido, determinista)
```
Todos los tests deben pasar al 100%. Si un test `live` falla por un cambio de YouTube, actualiza `ytpage.py`. Cualquier cambio en `interfaz.py` (rutas de archivos) debe llevar su prueba en `test_interfaz.py`.
