# Cómo usar el Transcriptor de vídeos (para YouTube)

## Dos formas de abrirlo

- **Sin Python (recomendado para la mayoría):** descarga el paquete portable de tu sistema desde [Releases](https://github.com/AlvaroLofra/YouTube-Transcript-Extractor/releases/latest) (`Transcriptor-windows.zip`, `Transcriptor-macos.zip` o `Transcriptor-linux.tar.gz`), descomprímelo y abre `Transcriptor/Transcriptor.exe` (o `Transcriptor` en macOS/Linux). Las transcripciones se guardan en `transcripciones/`, junto al programa. En Windows, la primera vez puede salir «Windows protegió su PC»: pulsa «Más información → Ejecutar de todas formas».
- **Con Python:** doble clic en `Transcribir video de YouTube.bat` (Windows) o ejecuta `python programa/lanzador.py` (macOS/Linux).

Todas las opciones abren la misma página en el navegador.

## Paso a paso

1. **Abre el programa:** `Transcriptor.exe` o `Transcribir video de YouTube.bat`.
   - Con el `.bat`, una ventana negra aparece un par de segundos y se cierra sola.
   - Se abre tu navegador con la página del programa. La primera vez instala solo lo que falte.
2. **Pega o arrastra el enlace del vídeo:** con Ctrl+V, arrastrando desde YouTube o con el botón **Pegar** (si pegas varios enlaces a la vez, cambia solo al modo cola). Admite enlaces normales, `youtu.be`, Shorts, `/embed/`, **directos (`/live/`)** y el ID de 11 caracteres. La vista previa muestra:
   - la miniatura del vídeo con botón **▶ Ver vídeo aquí** (solo carga el reproductor si quieres reproducirlo);
   - una barra con sus capítulos: cada tramo salta al vídeo en ese punto;
   - título, canal, duración, fecha, vistas y número de capítulos;
   - **el idioma original detectado** y, si el vídeo tiene más pistas o traducción, un selector discreto opcional;
   - si **ya lo habías transcrito**, un aviso con «Leer» y «Abrir carpeta». Transcribirlo otra vez en la misma carpeta **sustituye** sus archivos anteriores (los archivos tuyos en esa carpeta no se tocan); en otra carpeta, crea una copia.
3. **Varios vídeos a la vez (opcional):** pulsa **¿Varios vídeos a la vez?** para pegar hasta 20 enlaces (uno por línea), saltar los ya transcritos, seguir el progreso vídeo a vídeo, cancelar la cola o reintentar solo los que fallaron.
4. **Elige qué guardar.**
   - Los dos textos básicos se guardan siempre.
   - Marca los extras que quieras (incluido **Word `.docx`**) y si limpiar el texto.
   - En **«Se creará una carpeta… dentro de»**, pulsa **Cambiar…** para elegir otra carpeta, **Usar siempre esta** para recordarla como predeterminada, o **Usar la de siempre** para volver a la configurada.
5. **Pulsa Transcribir.** La barra de progreso avanza por los pasos reales. Al haber cargado la vista previa antes, la descarga aprovecha los datos ya leídos y hace menos peticiones a YouTube.
6. **Recoge el resultado.** Desde aquí puedes:
   - ver el número de palabras y minutos de lectura;
   - **Leer** en modo lectura;
   - **Copiar texto** (sin tiempos) o **Copiar con tiempos**;
   - copiar capítulos sueltos uno a uno;
   - **Descargar ZIP** con toda la carpeta o **Abrir carpeta**.

**Para terminar**, pulsa **Cerrar programa** arriba a la derecha. Si solo cierras la pestaña, el programa se apaga solo a los 15 minutos. Si vuelves a abrirlo mientras sigue encendido, reutiliza la instancia abierta.

> Con el `.bat`, el único requisito es tener Python 3.11 o posterior (https://www.python.org/, marcando «Add Python to PATH»). El portable no necesita nada.

## Qué ofrece la página

| Zona | Para qué sirve |
| :--- | :--- |
| **Transcribir** | Pegar o arrastrar uno o varios enlaces (hasta 20), vista previa rápida, selector opcional de idioma, formatos, carpeta y progreso real. |
| **Leer** | Modo lectura: índice de capítulos, buscador interno sin tildes con saltos `▲`/`▼`, alternar entre **Lectura** y **Con tiempos clicables**, copiar capítulo o todo, tamaño de letra e **Imprimir / PDF**. |
| **Biblioteca** | Todo lo transcrito, el más reciente primero. Buscador **sin importar tildes** (título, canal y texto), filtros por canal e idioma, descarga **ZIP**, abrir carpeta y **Eliminar** (envía a la Papelera en Windows). |
| **Ajustes** | Guardar sin editar JSON tus formatos favoritos, limpieza, carpeta fija (mediante selector nativo), proxy opcional, aviso de actualizaciones y el **marcador de 1 clic desde YouTube**. |
| **Tema** | Alternar manualmente entre automático (del sistema), claro y oscuro. |
| **Cerrar programa** | Apaga el programa limpiamente. |

### Atajo en 1 clic desde YouTube (Bookmarklet)
En **Ajustes**, arrastra el botón **«Transcribir vídeo»** a la barra de marcadores de tu navegador. Cuando estés viendo un vídeo en YouTube con el programa abierto, pulsa ese marcador para abrirlo directamente en la vista previa (`http://127.0.0.1:8765/?url=...`).

## Qué archivos genera

Cada vídeo tiene su **propia carpeta con el título del vídeo** (con recorte automático si la ruta en Windows es muy larga para evitar el límite de 260 caracteres).

**Siempre** (obligatorios):

| Archivo | Contenido |
| :--- | :--- |
| `..._CON_TIEMPOS.txt` | Una línea por fragmento con su marca `[MM:SS]` (o `[HH:MM:SS]` si dura más de 1 h). |
| `..._SIN_TIEMPOS.txt` | Texto continuo en párrafos legibles (incluso en subtítulos automáticos sin puntuación). Ideal para leer o pasar a una IA. |

**Opcionales** (casillas de la página, o `-f` por consola):

| Opción | Archivo | Para qué |
| :--- | :--- | :--- |
| `json` | `..._DATOS.json` | Datos brutos: segmentos, capítulos, fecha, duración, vistas. **Marcado por defecto.** |
| `docx` | `....docx` | **Documento Word** con metadatos y encabezados de capítulo navegables (Word, LibreOffice, Google Docs). |
| `md` | `....md` | Markdown con cabecera, índice de capítulos y **enlaces de tiempo clicables**. Útil para Obsidian o Notion. |
| `srt` / `vtt` | `....srt` / `....vtt` | Subtítulos estándar, para reproductores o editores de vídeo. |
| `capitulos` | `capitulos/01 - Título.txt`… | Un archivo de texto por capítulo. |
| `descripcion` | `..._DESCRIPCION.txt` | La descripción del vídeo. |

### Capítulos y limpieza
- Se usan los capítulos oficiales de YouTube y, si no hay, las marcas de tiempo de la descripción (mínimo 3 empezando en 0:00).
- La versión con tiempos corta por segundo exacto; la versión de lectura mueve una frase sin cerrar al capítulo siguiente (solo con subtítulos con puntuación).
- La casilla **Quitar `[Music]`, ♪ y `>>`** es opcional (desactivada por defecto); el JSON conserva siempre el original.

## Idioma

Por defecto se extrae **siempre el idioma original hablado** del vídeo (prefiriendo pista manual sobre automática en ese idioma). En la vista previa de la web puedes elegir opcionalmente otra pista disponible o una traducción de YouTube; en consola usa `-l` y `-t`.

## Uso por consola (alternativa)

Desde la carpeta principal del proyecto:

```bash
python programa/extractor.py "https://www.youtube.com/watch?v=HGTJBPNC-Gw"
python programa/extractor.py "<URL>" -f md docx srt capitulos --clean
python programa/extractor.py "<URL>" --folder-pattern "{date} - {title}" --filename-pattern "{id}"
python programa/extractor.py --batch lista.txt --delay 3      # un enlace por línea; salta los ya extraídos
python programa/extractor.py                                  # modo interactivo
```

Atajos de doble clic en `programa/herramientas/`: `consola.bat` y `portapapeles.bat`.

| Opción | Qué hace |
| :--- | :--- |
| `-f md docx srt vtt json capitulos descripcion` | Formatos extra además de los dos `.txt`. |
| `--clean` / `--keep` | Limpiar o mantener el texto. |
| `-l es en` / `-t es` | Forzar idioma / traducir (por defecto, el original). |
| `--folder-pattern`, `--filename-pattern` | Nombre de carpeta y archivo con `{title}` `{channel}` `{date}` `{id}`. |
| `--retry 3`, `--delay 3` | Reintentos ante fallos de red; segundos de espera entre vídeos del lote. |
| `--proxy http://host:puerto` | Salir por un proxy HTTP/HTTPS o SOCKS (`socks5://…`). |
| `-c`, `--clipboard` | Usar el enlace copiado en el portapapeles. |
| `-b lista.txt`, `--overwrite` | Lote desde un archivo; con `--overwrite` rehace los ya extraídos. |
| `-o carpeta`, `--config archivo.json` | Carpeta de salida; archivo de configuración. |

## Configuración fija (opcional)

Puedes guardar tus preferencias directamente desde el botón **Ajustes** de la página web. Si prefieres editarlo a mano, copia `programa/config.ejemplo.json` como **`programa/config.json`**. Lo que escribas en consola manda sobre el archivo.

## Compilar el paquete portable tú mismo (opcional)

`python programa/herramientas/build_exe.py` (o `programa/herramientas/compilar_exe.bat` en Windows) genera en `programa/dist/` el paquete del sistema actual (`Transcriptor-windows.zip`, `Transcriptor-macos.zip` o `Transcriptor-linux.tar.gz`) junto con su `.sha256`. Al subir una etiqueta `vX.Y.Z` a GitHub, `.github/workflows/publicar.yml` compila y publica los tres sistemas automáticamente.

Para generar manifiestos de Winget (Windows) a partir de una Release publicada:
```bash
python programa/herramientas/winget/generar_manifiesto.py <SHA256_DEL_ZIP_WINDOWS>
```

## Si algo falla

| Mensaje / síntoma | Causa y solución |
| :--- | :--- |
| Al abrir el `.bat` o `.exe` falla el arranque | Consulta el final de `registro.log` (junto al programa o en `%LOCALAPPDATA%\Transcriptor` si la carpeta es de solo lectura). |
| «Windows protegió su PC» al abrir `Transcriptor.exe` | El programa no lleva firma digital de pago. Pulsa «Más información → Ejecutar de todas formas» y verifica su `.sha256` si lo deseas. |
| `No se ha encontrado Python` | Instálalo desde python.org marcando «Add Python to PATH» (o usa la versión portable sin Python). |
| Aviso «El programa está cerrado» en la página | Se cerró por el botón o tras 15 min sin pestañas abiertas. Vuelve a abrir el programa. |
| «Esto no parece un enlace de YouTube» | Comprueba que es un enlace completo de YouTube (`watch`, `youtu.be`, `shorts`, `embed` o `live`). |
| El reproductor dice que no se puede ver aquí | El autor desactivó la reproducción externa. Puedes transcribirlo igual; la miniatura ya te avisa de ello. |
| `YouTube está bloqueando las peticiones` | YouTube limita tu IP temporalmente. Espera un rato, cambia de red o configura un proxy en **Ajustes**. |
| El navegador no se abre solo | Abre a mano `http://127.0.0.1:8765/`. |

La página solo es accesible desde tu equipo (`127.0.0.1`) y protege frente a otras webs (`Host`, `Origin`, `application/json`, límite de cuerpo y validación estricta de rutas).

## Qué NO hace (a propósito)

- No transcribe el audio con IA (Whisper): si un vídeo no tiene subtítulos, no hay resultado.
- No descarga canales completos ni usa `yt-dlp`.
- No usa claves de API de Google/YouTube ni envía telemetría.
