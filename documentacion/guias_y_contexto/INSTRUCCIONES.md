# Cómo usar el Extractor de Transcripciones de YouTube

## Lo más fácil: la interfaz (3 pasos)

1. **Doble clic en `INICIAR_INTERFAZ.bat`.** Se abre una ventana negra (déjala abierta) y, a los pocos segundos, tu navegador con la página del extractor. La primera vez instala solo lo que falte.
2. **Pega el enlace del vídeo** de YouTube y pulsa **Transcribir**. Un vídeo de 4 horas tarda unos segundos.
3. **Recoge el resultado:** la página muestra los datos del vídeo, sus capítulos (cada hora es un enlace al vídeo en ese punto), los archivos generados y una vista previa. Todo queda en `transcripciones/<título del vídeo>/`.

Para cerrar: cierra la ventana negra (o `Ctrl+C`).

> Requisito único: tener Python instalado (https://www.python.org/, marcando "Add Python to PATH").

Se procesa **un vídeo cada vez**. Para varios, repite, o usa el modo lote por consola (más abajo).

## Qué ofrece la interfaz

| Zona | Para qué sirve |
| :--- | :--- |
| **Transcribir** | Pegar el enlace y transcribir. En *Formatos y opciones* eliges extras y si limpiar el texto. |
| **Leer** | Abre el modo lectura: índice de capítulos, tiempo de lectura, letra más grande o pequeña, "Copiar todo". |
| **Copiar texto** | Copia la versión sin tiempos al portapapeles, lista para pegar en un chat. |
| **Abrir carpeta** | Abre la carpeta del vídeo en el Explorador. |
| **Biblioteca** | Lista todo lo transcrito. El buscador mira título, canal **y dentro del texto**; "Leer" te lleva al lector con las coincidencias resaltadas. |

## Qué archivos genera

Cada vídeo tiene su **propia carpeta con el título del vídeo** dentro de `transcripciones/`.

**Siempre** (los dos son obligatorios):

| Archivo | Contenido |
| :--- | :--- |
| `..._CON_TIEMPOS.txt` | Una línea por fragmento con su marca `[MM:SS]` (o `[HH:MM:SS]` si dura más de 1 h). |
| `..._SIN_TIEMPOS.txt` | Texto continuo en párrafos, sin marcas. Ideal para leer o pasar a una IA. |

**Opcionales** (casillas de *Formatos y opciones*, o `-f` por consola):

| Opción | Archivo | Para qué |
| :--- | :--- | :--- |
| `json` | `..._DATOS.json` | Datos brutos: segmentos, capítulos, fecha, duración, vistas. **Marcado por defecto.** |
| `md` | `....md` | Markdown con cabecera (título, canal, fecha…), índice de capítulos y **enlaces de tiempo clicables** a cada párrafo. Útil para Obsidian o notas. |
| `srt` / `vtt` | `....srt` / `....vtt` | Subtítulos estándar, para reproductores o editores de vídeo. |
| `capitulos` | `capitulos/01 - Título.txt`… | Un archivo de texto por capítulo. |
| `descripcion` | `..._DESCRIPCION.txt` | La descripción del vídeo. |

### Capítulos

Si el vídeo tiene capítulos, ambos `.txt` (y el resto de formatos) se **dividen en secciones por capítulo** (`## 2.hyperlinks`; en el de tiempos `## [00:11:07] 2.hyperlinks`) y la cabecera indica `Capítulos: N`.

- Se usan los capítulos oficiales de YouTube; si no los hay, las marcas de tiempo de la descripción (mínimo 3, la primera en 0:00, como exige YouTube).
- Sin capítulos, el formato es el de siempre, sin divisiones.
- En la versión para leer, si un capítulo termina con una frase a medias (solo ocurre con subtítulos con puntuación, es decir, manuales), esa frase pasa al capítulo siguiente. Los subtítulos automáticos no llevan puntuación y se cortan exactamente en el límite: a veces una frase queda partida. La versión con tiempos siempre corta exactamente por tiempo.

### Limpiar el texto (opcional)

Casilla **Limpiar `[Music]`, ♪ y `>>`**: quita etiquetas de sonido (`[Music]`, `[Aplausos]`…), notas musicales y marcas de cambio de hablante. **Desmarcada** (por defecto), el texto queda exactamente como lo publica YouTube. El `.json` conserva siempre el original.

## Idioma

La transcripción es **siempre en el idioma original del vídeo** (el hablado). Se detecta con los subtítulos automáticos de YouTube, que van en el idioma hablado; si hay además una pista manual en ese idioma, se usa esa. La interfaz nunca traduce. (Solo por consola se puede forzar otro idioma con `-l` o traducir con `-t`.)

## Uso por consola (alternativa)

```bash
python extractor.py "https://www.youtube.com/watch?v=HGTJBPNC-Gw"
python extractor.py "<URL>" -f md srt capitulos --clean
python extractor.py "<URL>" --folder-pattern "{date} - {title}" --filename-pattern "{id}"
python extractor.py --batch lista.txt --delay 3      # un enlace por línea; salta los ya extraídos
python extractor.py                                  # modo interactivo
```

| Opción | Qué hace |
| :--- | :--- |
| `-f md srt vtt json capitulos descripcion` | Formatos extra además de los dos `.txt`. |
| `--clean` / `--keep` | Limpiar o mantener el texto. |
| `-l es en` / `-t es` | Forzar idioma / traducir (por defecto, el original). |
| `--folder-pattern`, `--filename-pattern` | Nombre de carpeta y de archivo con `{title}` `{channel}` `{date}` `{id}`. |
| `--retry 3`, `--delay 3` | Reintentos ante fallos de red; segundos de espera entre vídeos del lote. |
| `--proxy http://host:puerto` | Salir por un proxy HTTP/HTTPS. |
| `-b lista.txt`, `--overwrite` | Lote desde un archivo; con `--overwrite` rehace los ya extraídos. |
| `-o carpeta`, `--config archivo.json` | Carpeta de salida; archivo de configuración. |

## Configuración fija (opcional)

Para no repetir opciones, copia `config.ejemplo.json` como **`config.json`** (junto a `extractor.py`) y cambia lo que quieras: formatos por defecto, limpiar o no, patrones de nombre, reintentos, proxy, carpeta de salida. Lo que escribas en la consola manda sobre el archivo. La interfaz también lo lee (marca esas casillas por defecto).

## Si algo falla

| Mensaje / síntoma | Causa y solución |
| :--- | :--- |
| `No se pudo identificar un ID válido` | El enlace no es de YouTube o está cortado. Copia la URL completa. |
| `transcripciones desactivadas` | El autor las desactivó. No hay nada que extraer. |
| `no está disponible` | Vídeo privado, borrado o con restricción geográfica. |
| `restricción de edad` | Limitación conocida: la librería no puede leer esos vídeos sin iniciar sesión. |
| `YouTube está bloqueando las peticiones` | YouTube bloquea tu IP temporalmente (muchas peticiones, o IP de empresa/nube). Espera un rato, cambia de red o configura un proxy. |
| `Error al conectar con YouTube` | Sin internet. Se reintenta solo 3 veces antes de fallar. |
| Aviso amarillo "No se pudo leer la página del vídeo" | Se guardó la transcripción, pero sin capítulos ni fecha/duración. Suele ser un fallo de red puntual: repite. |
| Aviso "YouTube parece haber cambiado el formato de su página" | La transcripción está bien, pero faltan capítulos y metadatos hasta que se actualice `ytpage.py`. |
| `config.json no es un JSON válido` / `Opciones desconocidas` | Revisa comas y nombres de opciones con `config.ejemplo.json` al lado. |
| La interfaz no abre el navegador | Abre manualmente la dirección que muestra la ventana negra (normalmente http://127.0.0.1:8765/). |
| `No se encontró Python` | Instálalo desde python.org y vuelve a abrir el `.bat`. |

La interfaz solo es accesible desde tu propio equipo (127.0.0.1); no se publica en la red.

## Qué NO hace (a propósito)

- No transcribe el audio con IA (Whisper): si un vídeo no tiene subtítulos, no hay resultado.
- No procesa listas de reproducción ni canales completos en una sola orden (un vídeo cada vez; `--batch` para una lista de enlaces).
- No usa ninguna clave de API de Google/YouTube.
