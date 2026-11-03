# Extractor de Transcripciones de YouTube (Nativo)

Extrae la transcripción oficial de un vídeo de YouTube **sin API key**, en su **idioma original**, y la guarda en una carpeta con el título del vídeo. Si el vídeo tiene **capítulos**, el texto se divide por capítulos.

> 📖 **Guía paso a paso: [`INSTRUCCIONES.md`](INSTRUCCIONES.md)** · 🗺️ **Ideas y estado: [`PLAN_DE_MEJORAS.md`](PLAN_DE_MEJORAS.md)**
>
> Forma más sencilla: doble clic en **`INICIAR_INTERFAZ.bat`**, pegar el enlace y pulsar *Transcribir*.

## Qué genera

Siempre, en `transcripciones/<título del vídeo>/`:
- `..._CON_TIEMPOS.txt` — `[00:00] Texto...` línea a línea, como el panel de YouTube.
- `..._SIN_TIEMPOS.txt` — texto continuo en párrafos, ideal para leer o pasar a una IA.

Opcionales: **Markdown** (con índice y enlaces de tiempo), **SRT**, **VTT**, **JSON**, **un archivo por capítulo**, **descripción**. Además se puede **limpiar** `[Music]`, ♪ y `>>` del texto.

## Interfaz

`INICIAR_INTERFAZ.bat` abre una página local con: transcribir, **biblioteca** con buscador (también dentro del texto), **modo lectura** (índice de capítulos, tiempo de lectura, tamaño de letra) y botón de copiar.

## Consola

```bash
python extractor.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
python extractor.py "<URL>" -f md srt capitulos --clean
python extractor.py --batch lista.txt --delay 3
```

Opciones completas (formatos, patrones de nombre, reintentos, proxy, `config.json`) en [`INSTRUCCIONES.md`](INSTRUCCIONES.md).

## Estructura del código

| Archivo | Función |
| :--- | :--- |
| `extractor.py` | Pipeline, elección del idioma original, guardado, configuración y consola |
| `ytpage.py` | Página pública de YouTube: capítulos, fecha, duración, descripción, proxy |
| `formatos.py` | Construcción de TXT, Markdown, SRT, VTT y archivos por capítulo; limpieza |
| `interfaz.py` + `web/` | Servidor local y páginas (transcribir, biblioteca, lector) |

## Pruebas

```bash
python -m pytest -q                  # todo, incluye pruebas con YouTube real
python -m pytest -q -m "not live"    # solo sin internet
```
