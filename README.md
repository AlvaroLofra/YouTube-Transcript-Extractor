# Extractor de Transcripciones de YouTube

Extrae la transcripción oficial de un vídeo de YouTube, **sin API key** y en su **idioma original**, y la guarda en una carpeta con el título del vídeo. Si el vídeo tiene **capítulos**, el texto se divide por capítulos.

## Cómo usarlo

1. Instala [Python](https://www.python.org/) y marca «Add Python to PATH».
2. Haz doble clic en **`INICIAR_INTERFAZ.bat`**.
3. Pega el enlace del vídeo y pulsa **Transcribir**.

📖 Guía completa, uso por consola y solución de problemas: [`INSTRUCCIONES.md`](documentacion/guias_y_contexto/INSTRUCCIONES.md).

## Qué obtienes

Siempre, en `transcripciones/<título del vídeo>/`:
- **`..._CON_TIEMPOS.txt`:** `[00:00] Texto...` línea a línea, como el panel de YouTube.
- **`..._SIN_TIEMPOS.txt`:** texto continuo en párrafos, ideal para leer o pasar a una IA.

Opcionales: **Markdown** con índice y enlaces de tiempo, **SRT**, **VTT**, **JSON**, **un archivo por capítulo** y **descripción**. También puedes **limpiar** `[Music]`, ♪ y `>>` del texto.

## La interfaz

- **Transcribir** un vídeo pegando su enlace.
- **Biblioteca** con buscador, que también mira dentro del texto.
- **Modo lectura** con índice de capítulos, tiempo de lectura y tamaño de letra.
- **Copiar** el texto con un botón.

Funciona solo en tu equipo: no se publica en la red.
