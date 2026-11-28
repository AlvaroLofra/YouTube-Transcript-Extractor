# Extractor de Transcripciones de YouTube

Convierte un vídeo de YouTube en texto: la transcripción oficial, en el **idioma original** del vídeo, **dividida por capítulos** si los tiene. Sin claves de API, todo en tu equipo.

## Cómo usarlo

1. Ten [Python](https://www.python.org/) instalado (marca «Add Python to PATH» al instalarlo).
2. Haz doble clic en **`Transcribir video de YouTube.bat`**.
3. En el navegador:
   - pega el enlace del vídeo;
   - comprueba en la vista previa que es el que quieres;
   - elige qué guardar y dónde;
   - pulsa **Transcribir**.

La primera vez instala solo lo que falte. Cuando termines, pulsa **Cerrar programa** o cierra la pestaña: se apaga solo al rato.

## Qué obtienes

Una carpeta con el título del vídeo, por defecto dentro de `transcripciones/`, con:
- **Siempre**, dos textos:
  - uno con el minuto de cada frase, como el panel de YouTube;
  - otro seguido, en párrafos, para leer o pasar a una IA.
- **Si quieres**, más formatos y una limpieza del texto:
  - Markdown con enlaces a cada minuto;
  - subtítulos SRT y VTT;
  - datos JSON;
  - un archivo por capítulo;
  - la descripción del vídeo;
  - quitar `[Music]`, ♪ y `>>` del texto.

En la propia página tienes también una **Biblioteca** con buscador (también dentro del texto) y un **modo lectura**.

📖 Guía completa, consola y solución de problemas: [`documentacion/guias_y_contexto/INSTRUCCIONES.md`](documentacion/guias_y_contexto/INSTRUCCIONES.md).

## Qué hay en esta carpeta

| | |
|---|---|
| `Transcribir video de YouTube.bat` | El programa: doble clic aquí |
| `transcripciones/` | Tus transcripciones |
| `documentacion/` | Guía de uso y documentación técnica |
| `programa/` | El código (no hace falta tocarlo) |
| `AGENTS.md` | Instrucciones para asistentes de IA que trabajen en el proyecto |
