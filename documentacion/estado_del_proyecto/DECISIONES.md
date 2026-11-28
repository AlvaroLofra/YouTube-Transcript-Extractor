# Registro de decisiones — Extractor de Transcripciones de YouTube

> Las decisiones antiguas no se borran: se marcan como `Sustituida` y se enlazan a la nueva.
> D-02 a D-06 se trasladan de `PLAN_DE_MEJORAS.md` §0 y §6 y del `CLAUDE.md` anterior. Se tomaron como muy tarde el 2026-11-03, fecha de esos documentos.

---

### D-01: Nivel del proyecto y perfil de documentación
- **Fecha:** 2026-11-03
- **Responsable:** Claude Code, a petición del usuario
- **Estado:** Tomada
- **Problema:** La metodología exige elegir un nivel S/M/L para no sobredimensionar el proyecto.
- **Opciones consideradas:** S (script) o M (producto usado durante varias sesiones).
- **Decisión adoptada y motivo:** **Nivel M en documentación.** Tiene interfaz, 45 tests y trabajo repartido en varias sesiones, con un plan y decisiones que conviene conservar. La infraestructura propia del nivel M (CI) no se monta mientras haya una sola persona usuaria y no exista repositorio.
- **Consecuencias:** `documentacion/` completa y `CHANGELOG.md`.

---

### D-02: Sin transcripción por audio (Whisper o IA)
- **Fecha:** 2026-11-03 o antes
- **Responsable:** Usuario
- **Estado:** Tomada
- **Problema:** Los vídeos sin subtítulos no dan resultado.
- **Decisión adoptada y motivo:** El proyecto se limita a los subtítulos que YouTube ya tiene.
- **Consecuencias:** Un vídeo sin subtítulos no genera resultado, y así se documenta.

---

### D-03: Un vídeo por uso
- **Fecha:** 2026-11-03 o antes
- **Responsable:** Usuario
- **Estado:** Actualizada por D-17 (2026-11-28)
- **Problema:** Se valoró procesar listas y canales, con o sin `yt-dlp`.
- **Decisión adoptada y motivo:** Un vídeo en cada uso. La pregunta sobre `yt-dlp` queda sin objeto.
- **Consecuencias:** Se descartan 2.1, 2.2, 2.5, 2.6, 2.7 y 3.1 del plan. `--batch` se mantiene para una lista de enlaces escrita a mano. *(En D-17 se añade una cola rápida de hasta 20 enlaces pegados a mano en la web, manteniendo descartados los canales y `yt-dlp`.)*

---

### D-04: Sin integración con Claude ni servidor MCP
- **Fecha:** 2026-11-03 o antes
- **Responsable:** Usuario
- **Estado:** Tomada, «en principio» según lo registrado
- **Decisión adoptada y motivo:** No se integra. El texto generado se puede copiar o pasar a una IA a mano.
- **Consecuencias:** Se descarta 5.2 del plan.

---

### D-05: Markdown como salida opcional
- **Fecha:** 2026-11-03 o antes
- **Responsable:** Usuario
- **Estado:** Tomada
- **Problema:** Markdown podía sustituir a los dos `.txt` o añadirse a ellos.
- **Decisión adoptada y motivo:** Se añade como opción. Los dos `.txt` siguen siendo obligatorios.

---

### D-06: Limpieza del texto opcional
- **Fecha:** 2026-11-03 o antes
- **Responsable:** Usuario
- **Estado:** Tomada
- **Decisión adoptada y motivo:** Quitar `[Music]`, ♪ y `>>` es opcional y está desactivado por defecto, para no perder el original. El JSON conserva siempre el texto sin limpiar.

---

### D-07: Mantener el código en la raíz
- **Fecha:** 2026-11-03
- **Responsable:** Usuario (restricción: no modificar código)
- **Estado:** Sustituida por D-09 (2026-11-22)
- **Problema:** La estructura universal propone `src/` y `config/`.
- **Opciones consideradas:** Mover los módulos a `src/` o dejarlos en la raíz.
- **Decisión adoptada y motivo:** Se quedan en la raíz. Moverlos obligaría a cambiar importaciones, rutas, lanzadores y tests, lo que está prohibido en esta adopción, y no resuelve ningún problema actual.
- **Consecuencias:** Solo se reorganizó la documentación. Revisable si el código crece.

---

### D-08: `transcripciones/` fuera del control de versiones
- **Fecha:** 2026-11-03
- **Responsable:** Claude Code, a petición del usuario
- **Estado:** Tomada (repositorio creado el 2026-11-03)
- **Problema:** La carpeta contiene resultados generados y texto de terceros.
- **Decisión adoptada y motivo:** Se excluye en `.gitignore`, porque se puede regenerar y no debe publicarse por accidente. `config.json` también se excluye porque puede contener la clave de un proxy.

---

### D-09: Raíz mínima, con el código en `programa/`
- **Fecha:** 2026-11-22
- **Responsable:** Usuario
- **Estado:** Tomada (sustituye a D-07)
- **Problema:** La raíz mezclaba 25 elementos: 3 lanzadores, código, tests, compilación del `.exe` y restos generados. Para quien solo quiere usar el programa no quedaba claro qué abrir.
- **Opciones consideradas:**
  1. Mantener el código en la raíz (D-07).
  2. `src/` + `tests/` en la raíz, como la estructura universal (M1).
  3. Todo el código, los tests y las herramientas en una sola carpeta `programa/`.
- **Decisión adoptada y motivo:** La opción 3, porque el usuario pidió que en la raíz solo quede lo básico: el lanzador, `README.md` y `AGENTS.md` (más los punteros `CLAUDE.md`/`GEMINI.md`, que los agentes necesitan en la raíz). `programa/` es más claro que `src/` para quien no programa, y sigue la línea de las carpetas del proyecto en español.
- **Consecuencias:**
  - Los comandos se lanzan desde la raíz contra `programa/` (`python -m pytest programa`).
  - `transcripciones/` sigue en la raíz (`extractor.PROJECT_ROOT`), y `config.json` pasa a `programa/`.
  - `CHANGELOG.md` pasa a `documentacion/`.
  - Se borraron los restos generados (`build/`, `dist/` con el `.exe` antiguo, cachés).
  - Los lanzadores secundarios pasaron a `programa/herramientas/`.

---

### D-10: Lanzador único con servidor oculto y autocierre
- **Fecha:** 2026-11-22
- **Responsable:** Usuario (eligió «ventana oculta» frente a «minimizada»)
- **Estado:** Tomada
- **Problema:** La interfaz necesita un servidor Python en marcha, y antes había que dejar abierta una ventana negra.
- **Opciones consideradas:**
  1. Ventana minimizada: cerrarla apaga el programa.
  2. Servidor oculto que se cierra con un botón o solo tras un tiempo sin páginas abiertas.
  3. Un `.html` suelto: no puede leer YouTube sin servidor (CORS), así que se descarta.
- **Decisión adoptada y motivo:** La opción 2.
  - `Transcribir video de YouTube.bat` llama a `programa/lanzador.py`. Este reutiliza la instancia viva (`.puerto` + `/api/ping`) o arranca `interfaz.py --auto-close` sin ventana y abre el navegador.
  - Las páginas hacen ping cada 30 s, y el servidor se apaga tras 15 min sin peticiones si no hay transcripciones en marcha. Ese margen es tan amplio porque los navegadores ralentizan los temporizadores de las pestañas en segundo plano.
  - Se eligió el `.bat` y no el `.exe` porque siempre usa el código actual y no hay que recompilarlo.
- **Consecuencias:**
  - Los errores de arranque van a `programa/registro.log`, y el lanzador los muestra si falla.
  - Si el navegador descarta la pestaña mucho tiempo, el programa puede haberse cerrado. La página lo avisa y basta con volver a abrir el `.bat`.

---

### D-11: Carpeta de destino elegida solo con el selector nativo, sin recordarla
- **Fecha:** 2026-11-22
- **Responsable:** Claude Code, a petición del usuario («que te deje elegir dónde guardar, siendo el sitio por defecto el de siempre»)
- **Estado:** Actualizada por D-15 (2026-11-28)
- **Problema:** El navegador no puede dar rutas de carpeta. Aceptar rutas escritas desde la página abriría la puerta a escribir o leer en cualquier sitio del disco.
- **Opciones consideradas:**
  1. Campo de texto con la ruta.
  2. File System Access API del navegador: escribe el propio navegador, solo funciona en Chromium.
  3. Selector nativo de Windows abierto por el servidor (tkinter).
- **Decisión adoptada y motivo:** La opción 3.
  - El servidor guarda las carpetas elegidas en la sesión (`EXTRA_ROOTS`), y el navegador solo envía su índice. Así, solo se puede leer y escribir en la carpeta por defecto y en las que elegiste tú.
  - La elección no se recuerda al cerrar: «el sitio de siempre» sigue siendo `transcripciones/`, o `output_dir` de `config.json`.
  - Además se valida la cabecera `Host` contra DNS rebinding.
- **Consecuencias:**
  - Necesita tkinter, que viene con el Python oficial. Sin él, la página lo explica.
  - El selector se pone delante y con foco mediante `AttachThreadInput` (`_take_foreground`).
  - Tras reiniciar el programa hay que volver a elegir la carpeta.

---

### D-12: Publicación en GitHub con un `.exe` portable, además del `.bat`
- **Fecha:** 2026-11-28
- **Responsable:** Usuario (aprobó el plan de publicación v1.0.0)
- **Estado:** Tomada. Completa D-10 sin anularla y actualiza D-01 (CI)
- **Problema:** Para publicar el programa, la gente debe poder usarlo sin instalar Python. En D-10 se eligió el `.bat` porque siempre usa el código actual.
- **Opciones consideradas:**
  1. Solo `.bat`: exige Python.
  2. Un `.exe` de un solo archivo (`--onefile`): se descomprime en cada arranque (más lento) y da más avisos falsos de antivirus.
  3. Un `.zip` portable con una carpeta (`--onedir`): `Transcriptor.exe` más `_internal/`.
  4. Reescribir en Rust para un binario más pequeño: descartado. La pieza clave (`youtube-transcript-api`) no tiene equivalente mantenido y el cuello de botella es la red.
- **Decisión adoptada y motivo:** Las opciones 1 y 3 a la vez.
  - El `.bat` sigue siendo el lanzador para quien descarga el código.
  - `Transcriptor.exe` (sin consola, con icono propio y versión en Propiedades) es para quien solo quiere usarlo. Se publica en Releases.
  - En el `.exe`, `lanzador.py` ejecuta la interfaz en el mismo proceso (`run_in_process`).
  - GitHub Actions compila, prueba y publica el `.zip` con su SHA-256 al subir una etiqueta `vX.Y.Z` (`publicar.yml`). Las pruebas se ejecutan en cada cambio (`pruebas.yml`), y Dependabot avisa de nuevas versiones.
- **Consecuencias:**
  - Sin firma digital, Windows muestra «Windows protegió su PC». El README y el `LEEME.txt` lo explican.
  - Cuando YouTube cambie algo, el `.exe` deja de funcionar hasta que se publique una versión nueva.
  - Excepciones a la raíz mínima (D-09), porque las herramientas las exigen ahí: `LICENSE`, `.gitattributes` y `.github/`.

---

### D-13: `extractor.py` e `interfaz.py` pueden pasar de unas 400 líneas
- **Fecha:** 2026-11-28
- **Responsable:** Claude Code (plan aprobado por el usuario)
- **Estado:** Tomada. Revisar si alguno pasa de 650 líneas
- **Problema:** La checklist de salud de la biblioteca pide justificar los ficheros de más de unas 400 líneas. `extractor.py` tiene 571 líneas e `interfaz.py`, 519.
- **Opciones consideradas:** dividirlos ahora o justificarlo.
- **Decisión adoptada y motivo:** Justificarlo. Cada uno tiene una sola responsabilidad clara (pipeline y guardado; servidor y rutas seguras), está cubierto por tests, y sus partes ya separables están fuera (`cli.py`, `ytpage.py`, `formatos.py`, `biblioteca.py`). Dividirlos más tiene más riesgo que beneficio justo antes de publicar.
- **Consecuencias:** Si crecen, lo primero que sale es la gestión de carpetas de destino de `interfaz.py` y el guardado de `extractor.py`.

---

### D-14: Licencia MIT y nombre visible «Transcriptor de vídeos (para YouTube)»
- **Fecha:** 2026-11-28
- **Responsable:** Usuario (aprobó las decisiones por defecto del plan)
- **Estado:** Tomada
- **Problema:** Un repositorio público sin licencia no da permiso legal de uso. Usar la marca YouTube como nombre principal, o su logo, puede infringir sus normas de marca.
- **Opciones consideradas:** MIT, Apache-2.0 o GPL; mantener «Extractor de Transcripciones de YouTube» o un nombre propio.
- **Decisión adoptada y motivo:**
  - **MIT:** la más simple y compatible con las dependencias (MIT, BSD, Apache-2.0, MPL-2.0 sin modificar).
  - **Nombre:** «Transcriptor de vídeos», con «para YouTube» solo como descripción. Icono propio sin marcas de terceros.
  - Aviso legal de no afiliación y de uso personal en el README, en el `LEEME.txt` del `.zip` y en el pie de la página.
- **Consecuencias:** `LICENSE`, `documentacion/CREDITOS.md` y el aviso legal se mantienen al día al añadir dependencias o recursos.


---

### D-15: Ajustes desde la web y carpeta fija opcional (sin enviar rutas desde el navegador)
- **Fecha:** 2026-11-28
- **Responsable:** Usuario (aprobó el plan de mejoras tras v1.0.0)
- **Estado:** Tomada (actualiza D-11)
- **Problema:** Una persona no técnica no va a copiar `config.ejemplo.json` ni editar JSON para recordar sus formatos favoritos, un proxy o una carpeta fija de salida.
- **Opciones consideradas:**
  1. Mantener la edición manual de `config.json` (D-11).
  2. Permitir escribir rutas en un campo de texto web (descartado por seguridad).
  3. Panel de Ajustes en la web que guarda en `config.json` (y fija una carpeta elegida antes con el selector nativo usando solo su índice entero).
- **Decisión adoptada y motivo:** Opción 3. Mantiene intacta la invariante de seguridad (el navegador nunca envía rutas) y permite restaurar `transcripciones/` en un clic. Si la carpeta del programa es de solo lectura (p. ej. `Archivos de programa`), se usa la carpeta de configuración del usuario (`%LOCALAPPDATA%\Transcriptor` o `~/.config/transcriptor`).
- **Consecuencias:** `POST /api/settings` y `destinos.save_user_config` escriben `config.json` de forma atómica; `extractor.load_config` consulta la ruta alternativa si no existe `programa/config.json`.

---

### D-16: Selector opcional de idioma y traducción en la interfaz web
- **Fecha:** 2026-11-28
- **Responsable:** Usuario (aprobó el plan de mejoras tras v1.0.0)
- **Estado:** Tomada (actualiza Regla 9 de `AGENTS.md`)
- **Problema:** La consola ya admitía `-l` y `-t`, pero en la web era imposible elegir otra pista manual disponible o una traducción de YouTube aunque el usuario la necesitara.
- **Decisión adoptada y motivo:** El valor por defecto sigue siendo **siempre el idioma original hablado** (cero clics extra). Cuando el vídeo ofrece varias pistas o traducción, se muestra un selector discreto en la vista previa.
- **Consecuencias:** `/api/preview` añade `tracks` manteniendo intacto `transcript`; `POST /api/extract` valida códigos de idioma (`_LANG_CODE_RE`).

---

### D-17: Cola rápida de varios enlaces en la web (sin canales ni `yt-dlp`)
- **Fecha:** 2026-11-28
- **Responsable:** Usuario (aprobó el plan de mejoras tras v1.0.0)
- **Estado:** Tomada (actualiza D-03)
- **Problema:** Quien quiere transcribir 3–10 vídeos de un curso tenía que abrir la consola (`--batch`) o ir pegando uno por uno.
- **Decisión adoptada y motivo:** Añadir un modo conmutable «¿Varios vídeos a la vez?» (hasta 20 enlaces pegados, uno por línea) con salto de ya transcritos, barra de progreso por vídeo, cancelación y reintento de fallidos. Siguen descartados los canales completos y `yt-dlp`.
- **Consecuencias:** Nuevos endpoints `POST /api/extract-batch` y `POST /api/job/cancel` delegados en `trabajos.py`.

---

### D-18: Exportación Word (`.docx`) sin dependencias, modularización (D-13) y empaquetado multiplataforma
- **Fecha:** 2026-11-28
- **Responsable:** Usuario (aprobó el plan de mejoras tras v1.0.0)
- **Estado:** Tomada (desarrolla D-12 y D-13)
- **Problema:** Muchos usuarios no técnicos prefieren abrir la transcripción en Word/LibreOffice/Google Docs antes que en Markdown, y parte del público usa macOS o Linux. Además, `extractor.py` e `interfaz.py` superaban el umbral de 650 líneas de D-13 al crecer las funciones.
- **Opciones consideradas para `.docx`:** añadir `python-docx` (nueva dependencia y mayor tamaño del `.exe`) o generar OOXML estándar con `zipfile` + XML de la librería estándar.
- **Decisión adoptada y motivo:**
  - **`.docx` sin dependencias (`programa/docx_export.py`):** genera OOXML válido con estilos, metadatos y `Heading 2` para el Panel de Navegación de Word, sin añadir dependencias ni superficie en `pip-audit`.
  - **Modularización (D-13):** se extraen `programa/destinos.py` (carpetas seguras, papelera, ZIP, ajustes y actualizaciones), `programa/guardado.py` (nombres, recorte `MAX_PATH` y escritura en disco) y `programa/trabajos.py` (trabajos asíncronos y cola), manteniendo todos los módulos por debajo de 650 líneas.
  - **Multiplataforma:** `build_exe.py` y `publicar.yml` compilan y prueban paquetes portables para Windows (`.zip`), macOS (`.zip`) y Linux (`.tar.gz`), más un generador de manifiestos Winget (`programa/herramientas/winget/generar_manifiesto.py`).
- **Consecuencias:** `CREDITOS.md` no requiere librerías nuevas; el `.exe` sigue ligero y la CI comprueba también Linux (`ubuntu-latest`).
