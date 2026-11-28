# Bitácora 2026-11-28 — Preparación de la v1.0.0 para publicar en GitHub

## Objetivo
El usuario preguntó tres cosas:
1. si el proyecto se puede publicar legalmente;
2. si es de calidad, y cómo darle un `.exe` portable con icono;
3. qué aportan las pautas de la biblioteca general.

Más tarde preguntó por migrar a Rust y pidió revisar todo el código. Aprobó un plan de 8 fases con todas las mejoras.

## Qué se hizo (un commit por fase)
0. **Reorganización pendiente confirmada:** el código ya estaba en `programa/`.
1. **Revisión de código completa:** 10 hallazgos, cada uno con su test escrito antes del arreglo.
   - **Seguridad (CSRF):** el `Content-Type` se comprobaba buscando un texto dentro de la cabecera. Ahora se exige el tipo exacto y se comprueba `Origin`.
   - **Lanzador:** el `ping` usaba el proxy del sistema.
   - **Transcribir otra vez:** reutiliza la carpeta y sustituye los archivos anteriores.
   - **Capítulos:** una sola lista, sin repetidos.
   - **IDs de vídeo:** reglas estrictas, iguales en Python y JS.
   - **`-l`:** si no existe ese idioma, se usa el original y se avisa.
   - **Lector:** capítulos con el mismo título enlazan a su propio minuto.
   - **Nombres:** se evitan los nombres reservados de Windows.
   - **Modo lote:** admite BOM y comentarios con sangría, y devuelve código 1 si algo falla.
2. **Calidad:** ruff (`programa/ruff.toml`), versión única en `version.py` (1.0.0), dependencias de desarrollo fijadas, pip-audit limpio y `.gitattributes`.
3. **`.exe`:**
   - un único `Transcriptor.exe` (onedir, sin consola, icono propio, Propiedades → Detalles);
   - en el `.exe`, la interfaz corre en el mismo proceso;
   - `.zip` con `LEEME.txt`, licencia, configuración de ejemplo y SHA-256.
4. **Legal:** `LICENSE` (MIT), aviso legal en el README, `documentacion/CREDITOS.md` y nombre visible «Transcriptor de vídeos».
5. **GitHub:** `pruebas.yml`, `publicar.yml` (comprueba que la etiqueta coincide con la versión, compila, hace una prueba de humo y publica) y `dependabot.yml`.
6. **Pautas y documentación:**
   - modelo de amenazas STRIDE;
   - revisión de accesibilidad (sin problemas de contraste; se añadió el cambio de pestaña con las flechas);
   - decisiones D-12 a D-14;
   - CHANGELOG 1.0.0, guía de uso, `AGENTS.md`, mapa de código, índice y este estado.

## Decisiones
- **D-12:** `.exe` portable además del `.bat`. Rust descartado.
- **D-13:** se justifican los dos ficheros de más de 400 líneas.
- **D-14:** licencia MIT y nombre sin marcas de terceros.

## Verificación
- `python -m pytest programa -q`: 73 pasan (70 sin red y 3 con YouTube). `ruff`: limpio. `pip-audit`: sin vulnerabilidades.
- `.exe` probado de principio a fin con un vídeo real de 42 capítulos.

## No comprobado
- Workflows en GitHub (no hay remoto), Python 3.11 y 3.14, el `.exe` en un PC sin Python, Lighthouse y Firefox.

## Publicación (misma sesión)
- Se reescribió el autor de los commits: `AlvaroLofra` con el correo anónimo de GitHub. Se comprobó que el árbol es idéntico y que no quedan datos personales.
- Enlace fijo de descarga: `build_exe.py` genera también `Transcriptor-windows.zip`, y `…/releases/latest/download/Transcriptor-windows.zip` aparece en el README.
- La primera CI se colgó: un test nuevo abría el selector de carpetas real. Se corrigió, se añadió una fixture automática que prohíbe ventanas reales en los tests y se puso `timeout-minutes: 20` en los workflows.
- Las pruebas pasan en GitHub (Python 3.11, 3.12 y 3.14). La etiqueta `v1.0.0` publicó el `.zip`, y la descarga coincide con su SHA-256.

## Pendiente
- Revisar las PR de Dependabot y cancelar la ejecución colgada (ver `ESTADO_ACTUAL.md`).
