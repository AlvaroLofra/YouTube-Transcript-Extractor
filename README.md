<img src="programa/web/icono.png" alt="" width="72" align="right">

# Transcriptor de vídeos (para YouTube)

Convierte un vídeo de YouTube en texto: la transcripción oficial, en el **idioma original** del vídeo, **dividida por capítulos** si los tiene. Sin claves de API, sin cuentas y todo en tu equipo.

### [⬇ Descargar para Windows (portable, sin instalar)](https://github.com/AlvaroLofra/YouTube-Transcript-Extractor/releases/latest/download/Transcriptor-windows.zip)

Última versión y notas de cada versión: [Releases](https://github.com/AlvaroLofra/YouTube-Transcript-Extractor/releases/latest).

## Descargar y usar (Windows, sin instalar nada)

1. Descarga [`Transcriptor-windows.zip`](https://github.com/AlvaroLofra/YouTube-Transcript-Extractor/releases/latest/download/Transcriptor-windows.zip) (siempre la última versión).
2. Descomprímelo donde quieras (también en un USB) y abre `Transcriptor/Transcriptor.exe`.
3. En el navegador:
   - pega el enlace del vídeo;
   - comprueba en la vista previa que es el que quieres;
   - elige qué guardar y dónde;
   - pulsa **Transcribir**.

Cuando termines, pulsa **Cerrar programa** o cierra la pestaña: se apaga solo al rato.

> **Aviso de Windows.** La primera vez puede salir «Windows protegió su PC», porque el programa no lleva una firma digital de pago. Pulsa **Más información → Ejecutar de todas formas**. Si quieres comprobar que el archivo no se ha alterado, compara su huella con el archivo `.sha256` publicado en [Releases](https://github.com/AlvaroLofra/YouTube-Transcript-Extractor/releases/latest):
> ```powershell
> Get-FileHash .\Transcriptor-windows.zip -Algorithm SHA256
> ```

## Usarlo con Python (desde el código)

1. Ten [Python](https://www.python.org/) 3.11 o posterior (marca «Add Python to PATH» al instalarlo).
2. Descarga el código y haz doble clic en **`Transcribir video de YouTube.bat`**. La primera vez instala solo lo que falte.

También tiene modo consola (`python programa/extractor.py "<enlace>"`), con lotes y más opciones.

## Qué obtienes

Una carpeta con el título del vídeo (por defecto dentro de `transcripciones/`) con:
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

## Aviso legal

- Este proyecto **no está afiliado a YouTube ni a Google**, ni cuenta con su respaldo. YouTube es una marca de Google LLC.
- Solo lee los subtítulos que YouTube ya muestra públicamente en cada vídeo. No descarga audio ni vídeo y no salta ninguna protección.
- Las transcripciones son obra de los autores de cada vídeo. Úsalas para fines personales (estudio, notas, accesibilidad) y respeta sus derechos de autor.
- Cada persona es responsable de cómo lo usa y de cumplir las condiciones de servicio de YouTube.
- Se ofrece **tal cual, sin garantía** (ver licencia). Puede dejar de funcionar si YouTube cambia su web; en ese caso, busca una versión nueva.

## Licencia

[MIT](LICENSE). Librerías de terceros y sus licencias: [`documentacion/CREDITOS.md`](documentacion/CREDITOS.md).

## Qué hay en esta carpeta

| | |
|---|---|
| `Transcribir video de YouTube.bat` | El programa con Python: doble clic aquí |
| `transcripciones/` | Tus transcripciones (se crea al usarlo) |
| `documentacion/` | Guía de uso y documentación técnica |
| `programa/` | El código (no hace falta tocarlo) |
| `AGENTS.md` | Instrucciones para asistentes de IA que trabajen en el proyecto |
