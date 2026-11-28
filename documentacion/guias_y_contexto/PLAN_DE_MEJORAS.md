# Plan de mejoras — Extractor de Transcripciones de YouTube

> Documento de trabajo para retomar otro día. Redactado el 2026-11-03 tras revisar el estado actual del proyecto y comparar con proyectos similares.
> **Decisión tomada:** NO se hará transcripción con Whisper / IA de audio. El proyecto sigue siendo "solo subtítulos que YouTube ya tiene".
> Las reglas inmutables de `AGENTS.md` siguen mandando (sin API keys, doble versión, UTF-8, nombres seguros, idioma original, una carpeta por vídeo, capítulos).

---

## 0. Estado de implementación (actualizado 2026-11-28)

> Desde el 2026-11-22 el código vive en `programa/`. Las rutas de las secciones 1–8 (p. ej. `INICIAR_INTERFAZ.bat`, `web/`) son las de entonces.

**Decisiones del usuario sobre las preguntas abiertas (sección 6):**
1. Listas/canales con página o yt-dlp → *no sabe*; **queda sin objeto** por la decisión 4.
2. Markdown → **opción añadida**, no sustituye a los dos `.txt`.
3. Limpieza de `[Music]`/`♪`/`>>` → **opcional**: mantener o limpiar.
4. Alcance de vídeos → **un vídeo en cada uso**.
5. Integración con Claude → **no, en principio**.

| Estado | Ítems |
| :--- | :--- |
| ✅ Hecho | **1.1** Markdown · **1.2** enlaces de tiempo (en el Markdown, en el lector y en la lista de capítulos de la interfaz) · **1.3** metadatos (fecha, duración oficial, vistas) y descripción aparte · **1.4** SRT/VTT · **1.5** un archivo por capítulo · **1.6** limpieza opcional · **1.7** frase sin cerrar pasa al capítulo siguiente (solo versión de lectura y solo con subtítulos con puntuación) · **2.3** saltar ya extraídos (en `--batch`, con `--overwrite`) · **2.4** `--retry` y `--delay` · **3.2** casillas de formato · **3.3** botón Copiar · **3.4** Biblioteca con buscador (título, canal y texto) · **3.5** modo lectura · **4.1** tests sin internet (46, más 3 `live`) · **4.2** avisos si YouTube cambia o no responde la página · **4.3** `--proxy` / `config.json` (HTTP/HTTPS y SOCKS4/SOCKS5) · **4.5** `config.json` con `config.ejemplo.json` · **4.6** patrones de carpeta y archivo + carpeta distinta si el título coincide con otro vídeo · **5.1** `.exe` con PyInstaller (`build_exe.py` y `COMPILAR_EXE.bat`) · **5.3** atajo para portapapeles (`--clipboard` y botón web) |
| ✅ Deuda técnica saldada | `result["folder"]` separado de `result["files"]` · eliminada `DEFAULT_PREFERRED_LANGUAGES` · tests automáticos de la interfaz (incluida la protección de rutas) · título/canal de respaldo desde la página si falla oEmbed · código dividido en `extractor.py` (< 400 líneas) / `cli.py` / `ytpage.py` / `formatos.py` · commit inicial en Git · dependencias fijadas y separadas (`requirements.txt` y `requirements-dev.txt`) · verificación en lanzadores `.bat` |
| ✅ Hecho el 2026-11-22 (petición nueva del usuario) | **Barra de progreso** por pasos reales para un vídeo (parte de 3.1) · **vista previa** del vídeo antes de transcribir (incrustado, datos, idioma, «ya transcrito») · **carpeta de destino** elegible · **lanzador único** sin ventana con autocierre · raíz limpia con el código en `programa/` (D-09 a D-11) |
| ✅ Hecho el 2026-11-28 (v1.0.0) | **5.1** sustituido por un único `Transcriptor.exe` portable con icono y versión, publicado en Releases · licencia MIT y aviso legal · CI, publicación automática y Dependabot · revisión de código completa (D-12 a D-14) |
| ⛔ Descartado por tus decisiones | **2.1, 2.2, 2.5, 2.6, 2.7** (listas, canales, resumen de lote, fusión, sincronización: un vídeo por uso) · **3.1** cancelar/reintentar fallidos (solo tiene sentido en lotes) · **5.2** servidor MCP (sin integración con Claude) |
| ⏸ Futuras mejoras registradas | **3.6** vista previa con selección de capítulos a guardar (poco valor con un vídeo por uso y el archivo por capítulo ya disponible) · **4.4** vídeos con restricción de edad (bloqueo externo de cookies sin resolver en la librería base; documentado con mensaje de error claro) |

**Comprobado de verdad con el vídeo de Bro Code (4 h 02 min, 42 capítulos):** todos los formatos generados, fecha 2023-05-31, duración 04:02:42, 6,4 M vistas leídas de la página, 5 etiquetas `[Music]` eliminadas con la limpieza (y conservadas en el JSON), 42 archivos de capítulo; en el navegador, opciones, biblioteca, búsqueda y lector funcionando.

> Las secciones 1–8 de abajo conservan el análisis original tal como se redactó antes de implementar; la tabla de arriba manda sobre el estado.

---

## 1. Estado actual (qué tenemos ya)

| Función | Estado |
| :--- | :--- |
| Transcripción con tiempos + sin tiempos (párrafos) | ✅ |
| División por capítulos (oficiales de YouTube o de la descripción) | ✅ — probado con Bro Code (42 capítulos, 5122 líneas, 0 fuera de su capítulo) |
| Idioma original siempre (manual en el idioma hablado > auto-generada) | ✅ |
| Una carpeta por vídeo con el título | ✅ |
| Interfaz web local (pegar enlace → transcribir; vista previa, capítulos, abrir archivos/carpeta) | ✅ `interfaz.py` / `INICIAR_INTERFAZ.bat` |
| JSON con segmentos y capítulos | ✅ (interfaz siempre; CLI con `--json`) |
| URLs: watch, youtu.be, shorts, embed, ID directo | ✅ |
| Lote desde archivo de texto (CLI) | ✅ `--batch` |
| Sin API key | ✅ (oEmbed + `youtube-transcript-api` + lectura de la página pública) |
| Tests | 11 pasan, pero 4 dependen de YouTube en vivo (frágiles) |

---

## 2. Qué hace la competencia (resumen de la investigación)

Fuentes consultadas: READMEs de cada repo/paquete (leídos el 2026-11-03). Lo marcado "no verificado" salió solo de resultados de búsqueda.

### 2.1 Librería base
**[jdepoix/youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api)** (la que usamos, ~7,5k★, MIT)
- Sin API key ni navegador. Idiomas por prioridad; `find_manually_created_transcript` / `find_generated_transcript`.
- Traducción de YouTube, `preserve_formatting` (conserva cursiva/negrita HTML).
- Formateadores: JSON, texto, pretty-print, **SRT, WebVTT** (y formateadores propios).
- CLI: `--list-transcripts`, `--exclude-generated`, `--exclude-manually-created`, `--format`, `--translate`.
- **Proxies** (Webshare rotativo o genérico) y sesión `requests` propia, por bloqueos de IP.
- Cookies para vídeos con restricción de edad: documentado pero **actualmente roto** según su README → esos vídeos no se pueden obtener.
- Límite: usa una parte no documentada de YouTube; puede romperse sin aviso.

### 2.2 Herramientas completas
| Proyecto | Tipo | Funciones destacadas |
| :--- | :--- | :--- |
| **[ytdl-transcript / yt-transcript-dl](https://pypi.org/project/ytdl-transcript/)** | CLI (yt-dlp) | **TXT, SRT, VTT, JSON, `all`**; vídeo, **canal y lista**; **sync incremental** (solo vídeos nuevos) con estado; config TOML; **patrón de nombre** (`{title} {channel} {date} {id}`); metadatos y **descripción** en la salida; `--retry`, `--delay` (rate limit), `--overwrite`, log a archivo |
| **[pradeepnegi88/youtube_playlist_transcript](https://github.com/pradeepnegi88/youtube_playlist_transcript)** | Web local | Vista previa de lista y selección de vídeos; elegir idioma y origen (manual/auto/ambos); **carpetas por lista**; duplicados: saltar/sobrescribir/renombrar; **progreso en navegador, cancelar, reintentar fallidos, trabajos persistentes (SQLite)**; **biblioteca con búsqueda/filtro**; **modo lectura** (índice, tiempo de lectura, tamaño de letra, tema claro/oscuro, resaltado de búsqueda, copiar/descargar) |
| **[liujiaqi222/transcriptly](https://github.com/liujiaqi222/transcriptly)** | Extensión Chrome | Vídeo suelto con vista previa o **lote de listas/canales**; gestor con **pausa/reanudar/reintentar por vídeo**; salida Markdown **"Timeline"** (`[mm:ss]` por párrafo) o **"Article"** (prosa continua); guarda en carpeta elegida; archivo público opcional |
| **[kalmigs/yt-toolkit](https://greasyfork.org/fil/scripts/584307-yt-toolkit)** | Userscript | Botón "Copiar" en la propia página de YouTube; **Markdown con frontmatter**; transcripción agrupada por capítulos con **enlaces de tiempo clicables**; descripción con enlaces de capítulo y `/redirect` desenrollados; copia las respuestas "Ask" de YouTube |
| **[LazyCodingKing/Bulk-Youtube-Transcript-Download](https://github.com/LazyCodingKing/Bulk-Youtube-Transcript-Download)** | GUI Tkinter (Playwright) | Descarga concurrente (5 a la vez); canales/listas; **fusionar** transcripciones en un archivo; limpio + `_raw` con tiempos; resumen JSON del lote |
| **[jonwestfall/youtube-transcript-download](https://github.com/jonwestfall/youtube-transcript-download)** | GUI Tkinter | Vídeos/listas/canales; un `.txt` por vídeo + **archivo de sesión** con todos juntos, pensado para subir a un LLM |
| **[violettance/youtube-transcript-extractor](https://github.com/violettance/youtube-transcript-extractor)** | Flask local | Vídeo o lista; selector de idioma con **respaldo automático**; **estadísticas** (total/éxito/respaldo/fallo); copiar/descargar; tema claro/oscuro |
| **[glebis/claude-skills (youtube-transcript)](https://skillselion.com/skills/glebis/claude-skills/youtube-transcript)** | Skill de Claude (yt-dlp) | Metadatos + subtítulos + capítulos; salida por capítulos (no verificado: la página no mostró el detalle) |
| **[jkawamoto/mcp-youtube-transcript](https://www.getdrio.com/mcp/io-github-jkawamoto-mcp-youtube-transcript/md)** y otros servidores MCP | Servidor MCP | Dar transcripciones directamente a un agente de IA (no verificado el listado de herramientas) |

### 2.3 yt-dlp (referencia, de conocimiento general; no verificado en esta sesión)
Capacidades relevantes si algún día se usa como complemento o respaldo: lista de vídeos de una lista/canal sin descargar (`--flat-playlist`), subtítulos (`--write-subs/--write-auto-subs`, `--sub-langs`), metadatos en JSON (`--dump-json` / `--write-info-json`, con fecha de subida, duración, capítulos), archivo de lo ya descargado (`--download-archive`), cookies del navegador (`--cookies-from-browser`) para restricciones de edad.

### 2.4 Lo que NADIE combina
Ninguno junta: sin API key + capítulos como estructura del texto + una carpeta por vídeo + idioma original automático + interfaz local simple. Esa combinación es nuestro hueco; mejorar sin perderla.

---

## 3. Comparativa de funciones

Leyenda: ✅ lo tiene · ➖ parcial · ❌ no · ? no verificado

| Función | Nosotros | yt-transcript-dl | playlist (Flask+SQLite) | transcriptly | yt-toolkit |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Vídeo suelto | ✅ | ✅ | ✅ | ✅ | ✅ |
| Lista / canal | ❌ | ✅ | ➖ lista | ✅ | ❌ |
| Texto por capítulos | ✅ | ❌ | ❌ | ❌ | ✅ |
| Idioma original automático | ✅ | ❌ (por defecto `en`) | ❌ | ? | ✅ (lo que muestra YouTube) |
| TXT | ✅ | ✅ | ✅ | ❌ | ❌ |
| SRT / VTT | ❌ | ✅ | ➖ VTT | ❌ | ❌ |
| Markdown | ❌ | ❌ | ❌ | ✅ | ✅ |
| JSON | ✅ | ✅ | ❌ | ❌ | ❌ |
| Metadatos (fecha, descripción) | ➖ título/canal | ✅ | ? | ❌ | ✅ |
| Enlaces de tiempo clicables | ❌ | ❌ | ❌ | ❌ | ✅ |
| Saltar lo ya descargado / sync | ❌ | ✅ | ✅ | ? | ❌ |
| Reintentos / pausa entre peticiones | ❌ | ✅ | ✅ reintentar | ✅ | ❌ |
| Progreso, cancelar, reanudar | ❌ | ❌ | ✅ | ✅ | ❌ |
| Biblioteca / buscador | ❌ | ❌ | ✅ | ❌ | ❌ |
| Modo lectura | ❌ | ❌ | ✅ | ❌ | ❌ |
| Proxy / cookies | ❌ | ? | ➖ doc | ❌ | ❌ |
| Interfaz | ✅ web local | ❌ | ✅ web local | ✅ extensión | ✅ en YouTube |

---

## 4. Plan de mejoras priorizado

Esfuerzo: S = menos de 1 h · M = una sesión · L = varias sesiones. "Valor" según uso probable (leer, estudiar, pasar a Claude/LLM).

### Fase 1 — Salidas más útiles (valor alto, riesgo bajo)
| # | Mejora | Esfuerzo | Notas |
| :-- | :--- | :-: | :--- |
| 1.1 | **Salida Markdown** con frontmatter (título, canal, URL, fecha, idioma, duración, capítulos) y **índice de capítulos** al principio | S | Ideal para Obsidian/LLM. Inspirado en yt-toolkit. Sería una tercera versión opcional, sin tocar la regla de "doble versión" |
| 1.2 | **Enlaces de tiempo clicables** (`https://youtu.be/ID?t=667`) en el Markdown y en los títulos de capítulo | S | Barato una vez hecho 1.1 |
| 1.3 | **Metadatos ampliados**: fecha de subida, duración oficial, vistas (opcional), **descripción** guardada aparte (`DESCRIPCION.txt`) | S–M | Se leen de la misma página que ya descargamos para los capítulos (`ytInitialPlayerResponse`), sin API key |
| 1.4 | **SRT y VTT** (formato estándar de subtítulos) | S | `youtube-transcript-api` ya los trae hechos |
| 1.5 | **Un archivo por capítulo** (opcional) | S | Muy útil para pasar solo una sección a un LLM sin gastar contexto; el nuestro es de los pocos con capítulos |
| 1.6 | **Limpieza del texto**: quitar `[Music]`, `♪`, `>>` de cambio de hablante, repeticiones típicas de auto-subtítulos | S–M | Mejora la versión "sin tiempos". Hacerlo con opción para no perder el original |
| 1.7 | **Mejor corte de párrafos en cambios de capítulo**: hoy una frase puede partirse justo en el límite (visto en Bro Code, cap. 2) | M | Hay que decidir: mover la frase al capítulo siguiente cuando empieza dentro de los últimos segundos del anterior |

### Fase 2 — Listas y canales (valor alto, esfuerzo medio)
| # | Mejora | Esfuerzo | Notas |
| :-- | :--- | :-: | :--- |
| 2.1 | **Listas de reproducción**: pegar la URL de una lista → transcribir todos; carpeta por lista con una subcarpeta por vídeo | M | Decisión pendiente: leer la lista de la propia página (sin dependencias, limitado en listas muy largas) o añadir `yt-dlp` como dependencia (más robusto) |
| 2.2 | **Canales** (`/@canal/videos`) | M | Mismo mecanismo que 2.1; cuidado con canales enormes (límite o selector de cuántos) |
| 2.3 | **Saltar lo ya extraído** (por ID de vídeo) + opción "sobrescribir" | S | Necesario antes de 2.1 para poder reanudar |
| 2.4 | **Reintentos y pausa entre peticiones** (`--retry`, `--delay`) | S | Evita bloqueos de YouTube en lotes grandes |
| 2.5 | **Resumen del lote**: cuántos fueron bien, cuántos sin subtítulos, cuántos fallaron, y por qué | S | Como las estadísticas de violettance |
| 2.6 | **Fusionar** todo el lote en un solo archivo (con capítulos y vídeos como secciones) | S–M | Inspirado en Bulk-Youtube y jonwestfall |
| 2.7 | **Sincronización incremental** de un canal/lista: solo vídeos nuevos | M | Inspirado en yt-transcript-dl; depende de 2.3 |

### Fase 3 — Interfaz (valor medio)
| # | Mejora | Esfuerzo | Notas |
| :-- | :--- | :-: | :--- |
| 3.1 | **Progreso en vivo, cancelar y reintentar fallidos** en la interfaz | M | Necesario para que la Fase 2 sea usable (hoy la petición es una sola y bloquea) |
| 3.2 | **Casillas de formato** (TXT, MD, SRT, VTT, JSON, por capítulo) | S | Depende de la Fase 1 |
| 3.3 | **Botón "Copiar"** el texto al portapapeles | S | Muy cómodo para pegar en un chat |
| 3.4 | **Biblioteca**: lista de lo ya transcrito con buscador | M | Inspirado en la app Flask+SQLite; basta con recorrer `transcripciones/` o un `indice.json`, sin base de datos |
| 3.5 | **Modo lectura** (índice de capítulos, tiempo de lectura, tamaño de letra) | M | Opcional; solo si se usa la biblioteca |
| 3.6 | **Vista previa por capítulos** con selección de cuáles guardar | M | Parecido al selector de transcriptly |

### Fase 4 — Robustez y mantenimiento (hacer pronto, valor alto a largo plazo)
| # | Mejora | Esfuerzo | Notas |
| :-- | :--- | :-: | :--- |
| 4.1 | **Tests sin internet**: guardar una página de YouTube y una transcripción de ejemplo como *fixtures* y probar contra ellas; dejar 1–2 tests en vivo marcados aparte | M | Hoy 4 de 11 tests dependen de YouTube; se rompen sin red o si cambia un título |
| 4.2 | **Detectar cuando YouTube cambia la página**: si no se encuentran capítulos ni metadatos en un vídeo que sí debería tenerlos, avisar claramente (no fallar en silencio) | S | Ya hay test en vivo; falta aviso en uso normal |
| 4.3 | **Soporte de proxy** (HTTP/SOCKS) por si YouTube bloquea la IP | S–M | La librería base ya lo admite |
| 4.4 | **Vídeos con restricción de edad**: investigar si hay forma sin API key. La librería base dice que está roto | ? | Mantener la limitación documentada si no hay solución |
| 4.5 | **Archivo de configuración** (TOML o JSON) para idioma forzado, formatos por defecto, carpeta de salida, patrón de nombre | S–M | Inspirado en yt-transcript-dl |
| 4.6 | **Patrón de nombre de archivo/carpeta** (`{title} {channel} {date} {id}`) | S | Hoy la carpeta es solo el título; dos vídeos con el mismo título comparten carpeta (los archivos no se pisan porque llevan el ID, pero quedan mezclados) |

### Fase 5 — Pulido y distribución (valor bajo/opcional)
- 5.1 Empaquetar como `.exe` (PyInstaller) para no necesitar Python instalado. M.
- 5.2 Servidor MCP propio para dar transcripciones a Claude directamente. M–L. Solo si se quiere esa integración.
- 5.3 Atajo para "transcribir lo que hay en el portapapeles". S.

---

## 5. Orden de ataque recomendado

1. **Fase 4.1 y 4.2** (tests sin red + aviso si YouTube cambia): protege todo lo demás.
2. **Fase 1.1 → 1.2 → 1.3 → 1.4** (Markdown, enlaces, metadatos, SRT/VTT): ganancia inmediata, poco riesgo.
3. **Fase 1.5 y 1.7** (por capítulo y mejor corte): es donde somos únicos.
4. **Fase 2.3 → 2.4 → 2.1 → 2.5**, con **3.1** a la vez (listas con progreso).
5. El resto según se necesite.

## 6. Decisiones abiertas (preguntar al retomar)

1. ¿Listas/canales leyendo la página de YouTube (sin dependencias nuevas, menos robusto) o añadiendo `yt-dlp` (más robusto, una dependencia más)?
2. ¿Markdown pasa a ser la salida principal o una tercera versión opcional junto a las dos `.txt`?
3. ¿La limpieza de `[Music]`/`♪`/`>>` debe ser siempre o solo opcional?
4. ¿Cuántos vídeos como máximo por canal/lista en una sola pasada?
5. ¿Interesa la integración con Claude (archivo por capítulo, servidor MCP) o se queda en leer/estudiar?

## 7. Deuda técnica conocida (arreglar de paso)

- `files["carpeta"]` es una ruta dentro del diccionario de archivos: funciona, pero mezcla tipos. Mejor devolverla como campo propio (`result["folder"]`).
- `DEFAULT_PREFERRED_LANGUAGES` en `extractor.py` ya no se usa por defecto (ahora el idioma es el original); eliminarla o dejarla solo para el modo forzado.
- `INICIAR_EXTRACTOR.bat` (consola) y `INICIAR_INTERFAZ.bat` conviven; valorar dejar solo la interfaz como principal.
- El lote CLI (`--batch`) no cuenta con reintentos ni reanudación (ver 2.3/2.4).
- Probar la interfaz solo se ha hecho a mano con el navegador; no hay test automático de `interfaz.py` (rutas `/file`, `/api/extract`, bloqueo de `..`). Conviene añadirlo: ya hubo un fallo de seguridad (acceso a `..`) detectado solo por prueba manual.

## 8. Riesgos

- **YouTube cambia su HTML o sus endpoints internos** → capítulos y metadatos (leídos de `ytInitialData`) y la librería base pueden romperse. Mitigación: 4.1, 4.2 y mantener el respaldo de capítulos desde la descripción.
- **Bloqueo de IP** si se hacen muchas peticiones → 2.4 y 4.3.
- **Vídeos sin subtítulos** (o con transcripciones desactivadas) seguirán sin resultado; se asume y se documenta (sin Whisper por decisión).
