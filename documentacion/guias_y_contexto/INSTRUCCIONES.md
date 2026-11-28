# Cómo usar el Transcriptor de vídeos (para YouTube)

## Dos formas de abrirlo

- **Sin Python (recomendado para la mayoría):** descarga [`Transcriptor-windows.zip`](https://github.com/AlvaroLofra/YouTube-Transcript-Extractor/releases/latest/download/Transcriptor-windows.zip) (enlace fijo a la última versión; todas las versiones están en [Releases](https://github.com/AlvaroLofra/YouTube-Transcript-Extractor/releases/latest)), descomprímelo y abre `Transcriptor/Transcriptor.exe`. Las transcripciones se guardan en `transcripciones/`, junto al `.exe`. La primera vez Windows puede avisar «Windows protegió su PC»: pulsa «Más información → Ejecutar de todas formas».
- **Con Python:** doble clic en `Transcribir video de YouTube.bat`, en la carpeta principal del proyecto.

Las dos abren la misma página en el navegador.

## Paso a paso

1. **Abre el programa:** `Transcriptor.exe`, o doble clic en `Transcribir video de YouTube.bat`.
   - Con el `.bat`, una ventana negra aparece un par de segundos y se cierra sola.
   - Se abre tu navegador con la página del extractor.
   - La primera vez instala solo lo que falte.
2. **Pega el enlace del vídeo**: con Ctrl+V o con el botón **Pegar**. La vista previa se carga sola y muestra:
   - el vídeo incrustado (puedes darle al play);
   - una barra con sus capítulos: cada tramo lleva el vídeo a ese capítulo;
   - título, canal, duración, fecha, vistas y número de capítulos;
   - **en qué idioma se va a transcribir** (siempre el original);
   - si **ya lo habías transcrito**, un aviso con «Leer» y «Abrir carpeta». Transcribirlo otra vez en la misma carpeta de destino **sustituye** sus archivos anteriores (los que tú hayas añadido a esa carpeta no se tocan); en otra carpeta, crea una copia.

   Si el vídeo no tiene subtítulos, lo dice y no deja transcribir.
3. **Elige qué guardar.**
   - Los dos textos básicos se guardan siempre.
   - Marca los extras que quieras y si limpiar el texto (ver abajo).
   - En **«Se creará una carpeta… dentro de»**, pulsa **Cambiar…** para elegir otra carpeta con el selector de Windows, o **Usar la de siempre** para volver a `transcripciones/`.
4. **Pulsa Transcribir.** La barra de progreso avanza por los pasos reales: leer los datos, descargar la transcripción, buscar capítulos y guardar. Un vídeo de 4 horas tarda unos segundos.
5. **Recoge el resultado.** Desde aquí puedes:
   - **Leer** en modo lectura;
   - **Copiar texto** (la versión sin tiempos, lista para pegar en un chat);
   - **Abrir carpeta**;
   - abrir cada archivo.

**Para terminar**, pulsa **Cerrar programa** arriba a la derecha. Si solo cierras la pestaña, el programa se apaga solo a los 15 minutos. Si vuelves a abrirlo mientras sigue encendido, reutiliza el que ya está abierto.

> Con el `.bat`, el único requisito es tener Python 3.11 o posterior (https://www.python.org/, marcando «Add Python to PATH»). El `.exe` no necesita nada.

Se procesa **un vídeo cada vez**. Para varios seguidos, usa el modo lote por consola (más abajo).

## Qué ofrece la página

| Zona | Para qué sirve |
| :--- | :--- |
| **Transcribir** | Pegar el enlace, ver la vista previa, elegir formatos y carpeta, y transcribir con barra de progreso. |
| **Leer** | Modo lectura: índice de capítulos, tiempo de lectura, letra más grande o pequeña, «Copiar todo». |
| **Biblioteca** | Todo lo transcrito, el más reciente primero. El buscador mira título, canal **y dentro del texto**. «Leer» te lleva al lector con las coincidencias resaltadas. También muestra lo guardado hoy en otras carpetas. |
| **Cerrar programa** | Apaga el programa. |

## Qué archivos genera

Cada vídeo tiene su **propia carpeta con el título del vídeo**: dentro de `transcripciones/`, o de la carpeta que elijas con «Cambiar…».

**Siempre** (los dos son obligatorios):

| Archivo | Contenido |
| :--- | :--- |
| `..._CON_TIEMPOS.txt` | Una línea por fragmento con su marca `[MM:SS]` (o `[HH:MM:SS]` si dura más de 1 h). |
| `..._SIN_TIEMPOS.txt` | Texto continuo en párrafos, sin marcas. Ideal para leer o pasar a una IA. |

**Opcionales** (casillas de la página, o `-f` por consola):

| Opción | Archivo | Para qué |
| :--- | :--- | :--- |
| `json` | `..._DATOS.json` | Datos brutos: segmentos, capítulos, fecha, duración, vistas. **Marcado por defecto.** |
| `md` | `....md` | Markdown con cabecera (título, canal, fecha…), índice de capítulos y **enlaces de tiempo clicables** a cada párrafo. Útil para Obsidian o notas. |
| `srt` / `vtt` | `....srt` / `....vtt` | Subtítulos estándar, para reproductores o editores de vídeo. |
| `capitulos` | `capitulos/01 - Título.txt`… | Un archivo de texto por capítulo. |
| `descripcion` | `..._DESCRIPCION.txt` | La descripción del vídeo. |

### Capítulos

Si el vídeo tiene capítulos, ambos `.txt` (y el resto de formatos) se **dividen en secciones por capítulo**, y la cabecera indica `Capítulos: N`. Un ejemplo de sección:
- en el texto para leer: `## 2.hyperlinks`;
- en el de tiempos: `## [00:11:07] 2.hyperlinks`.

Cómo se obtienen y se dividen:
- Se usan los capítulos oficiales de YouTube. Si no los hay, las marcas de tiempo de la descripción: mínimo 3 y la primera en 0:00, como exige YouTube.
- Sin capítulos, el formato es el de siempre, sin divisiones.
- La versión con tiempos siempre corta exactamente por tiempo.
- En la versión para leer, si un capítulo termina con una frase a medias, esa frase pasa al capítulo siguiente. Solo ocurre con subtítulos con puntuación, es decir, los del autor. Los automáticos no llevan puntuación y se cortan exactamente en el límite, así que a veces una frase queda partida.

### Limpiar el texto (opcional)

Casilla **Quitar `[Music]`, ♪ y `>>` del texto**: quita etiquetas de sonido (`[Music]`, `[Aplausos]`…), notas musicales y marcas de cambio de hablante. **Desmarcada** (por defecto), el texto queda exactamente como lo publica YouTube. El `.json` conserva siempre el original.

## Idioma

La transcripción es **siempre en el idioma original del vídeo** (el hablado). Se detecta con los subtítulos automáticos de YouTube, que van en el idioma hablado. Si además hay una pista del autor en ese idioma, se usa esa. La página nunca traduce; solo por consola se puede forzar otro idioma con `-l` o traducir con `-t`.

## Uso por consola (alternativa)

Desde la carpeta principal del proyecto:

```bash
python programa/extractor.py "https://www.youtube.com/watch?v=HGTJBPNC-Gw"
python programa/extractor.py "<URL>" -f md srt capitulos --clean
python programa/extractor.py "<URL>" --folder-pattern "{date} - {title}" --filename-pattern "{id}"
python programa/extractor.py --batch lista.txt --delay 3      # un enlace por línea; salta los ya extraídos
python programa/extractor.py                                  # modo interactivo
```

También hay atajos de doble clic en `programa/herramientas/`:
- `consola.bat`: el modo interactivo.
- `portapapeles.bat`: transcribe el enlace que tengas copiado.

| Opción | Qué hace |
| :--- | :--- |
| `-f md srt vtt json capitulos descripcion` | Formatos extra además de los dos `.txt`. |
| `--clean` / `--keep` | Limpiar o mantener el texto. |
| `-l es en` / `-t es` | Forzar idioma / traducir (por defecto, el original). |
| `--folder-pattern`, `--filename-pattern` | Nombre de carpeta y de archivo con `{title}` `{channel}` `{date}` `{id}`. |
| `--retry 3`, `--delay 3` | Reintentos ante fallos de red; segundos de espera entre vídeos del lote. |
| `--proxy http://host:puerto` | Salir por un proxy HTTP/HTTPS o SOCKS (`socks5://…`). |
| `-c`, `--clipboard` | Usar el enlace copiado en el portapapeles. |
| `-b lista.txt`, `--overwrite` | Lote desde un archivo; con `--overwrite` rehace los ya extraídos. |
| `-o carpeta`, `--config archivo.json` | Carpeta de salida; archivo de configuración. |

## Configuración fija (opcional)

Para no repetir opciones:
1. Copia `programa/config.ejemplo.json` como **`programa/config.json`**.
2. Cambia lo que quieras: formatos por defecto, limpiar o no, patrones de nombre, reintentos, proxy o carpeta de salida por defecto (`output_dir`).

Lo que escribas en la consola manda sobre el archivo. La página también lo lee: marca esas casillas por defecto y usa esa carpeta como «la de siempre».

## Compilar el `.exe` tú mismo (opcional)

`programa/herramientas/compilar_exe.bat` (o `python programa/herramientas/build_exe.py`) genera en `programa/dist/`:
- `Transcriptor/Transcriptor.exe`, la versión portable, sin ventana de consola;
- `Transcriptor-vX.Y.Z-windows.zip` y una copia con nombre fijo, `Transcriptor-windows.zip`, cada uno con su `.sha256`, listos para publicar. El nombre fijo hace que el enlace `…/releases/latest/download/Transcriptor-windows.zip` descargue siempre la última versión.

El `.exe` guarda `transcripciones/`, `config.json` y `registro.log` junto a sí mismo. Hay que volver a compilarlo después de cada cambio del código. Al publicar una etiqueta `vX.Y.Z` en GitHub, se compila y publica solo (`.github/workflows/publicar.yml`).

## Si algo falla

| Mensaje / síntoma | Causa y solución |
| :--- | :--- |
| Al abrir el `.bat` sale `[ERROR] El programa no ha podido arrancar` | La ventana muestra el final de `programa/registro.log` con el motivo. Si no lo entiendes, pásale ese archivo a quien te ayude. |
| «Windows protegió su PC» al abrir `Transcriptor.exe` | El programa no tiene firma digital de pago. Pulsa «Más información → Ejecutar de todas formas». Si dudas, compara la huella SHA-256 del `.zip` con la publicada. |
| Ventana «El programa no ha podido arrancar» (`.exe`) | El motivo está en `registro.log`, junto a `Transcriptor.exe`. |
| `No se ha encontrado Python` | Instálalo desde python.org (marca «Add Python to PATH») y vuelve a abrir el `.bat`. |
| Aviso «El programa está cerrado» en la página | Se cerró (botón o 15 min sin páginas abiertas). Vuelve a abrir el programa. |
| «Esto no parece un enlace de YouTube» | El enlace no es de YouTube o está cortado. Copia la dirección completa. |
| La vista previa dice que el vídeo no se puede transcribir | No tiene subtítulos, el autor los desactivó o el vídeo es privado o tiene restricción de edad. No hay nada que extraer. |
| El vídeo incrustado dice que no se puede reproducir aquí | El autor no permite verlo fuera de YouTube. Se puede transcribir igual; ábrelo con el enlace del título. |
| `YouTube está bloqueando las peticiones` | YouTube bloquea tu IP temporalmente (muchas peticiones, o IP de empresa/nube). Espera un rato, cambia de red o configura un proxy. |
| `Error al conectar con YouTube` | Sin internet. Se reintenta solo 3 veces antes de fallar. |
| Aviso «No se pudo leer la página del vídeo» | Se guardó la transcripción, pero sin capítulos ni fecha/duración. Suele ser un fallo de red puntual: repite. |
| Aviso «YouTube parece haber cambiado el formato de su página» | La transcripción está bien, pero faltan capítulos y metadatos hasta que se actualice `programa/ytpage.py`. |
| «La carpeta de destino ya no está disponible» | Se reinició el programa y se olvidó la carpeta elegida. Pulsa «Cambiar…» otra vez. |
| `config.json no es un JSON válido` / `Opciones desconocidas` | Revisa comas y nombres de opciones con `programa/config.ejemplo.json` al lado. |
| El navegador no se abre solo | Abre a mano http://127.0.0.1:8765/ |

La página solo es accesible desde tu propio equipo (127.0.0.1): no se publica en la red, y otras webs abiertas en el navegador no pueden usarla (se comprueban `Host`, el tipo de contenido y el origen).

## Qué NO hace (a propósito)

- No transcribe el audio con IA (Whisper): si un vídeo no tiene subtítulos, no hay resultado.
- No procesa listas de reproducción ni canales completos en una sola orden. Va un vídeo cada vez; para una lista de enlaces está `--batch`.
- No usa ninguna clave de API de Google/YouTube.
