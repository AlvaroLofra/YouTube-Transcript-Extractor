# Estado actual — Transcriptor de vídeos (para YouTube)

> Última actualización: 2026-11-28 (sesión «preparación de la v1.0.0 para publicar»)
> Repositorio público: https://github.com/AlvaroLofra/YouTube-Transcript-Extractor (rama `main`). **v1.0.0 publicada en Releases el 2026-11-28.**

## 1. Dónde estamos

La **v1.0.0** está publicada en GitHub. Enlace fijo de descarga (siempre la última versión): https://github.com/AlvaroLofra/YouTube-Transcript-Extractor/releases/latest/download/Transcriptor-windows.zip
- **Dos formas de uso:**
  - `Transcriptor.exe` portable (sin Python, sin consola, con icono y versión), distribuido como `.zip` con su SHA-256;
  - `Transcribir video de YouTube.bat` para quien descarga el código.
- **Legal:** licencia MIT, aviso de no afiliación y de uso personal, créditos de terceros y nombre visible sin marcas (D-14).
- **Calidad:**
  - 73 tests (70 sin red y 3 con YouTube real);
  - ruff limpio y pip-audit sin vulnerabilidades;
  - revisión de código completa con los 10 hallazgos corregidos, entre ellos un fallo de seguridad (CSRF) y otro del lanzador con proxy.
- **Automatización funcionando:** las pruebas pasan en GitHub con Python 3.11, 3.12 y 3.14; la publicación del `.exe` al crear la etiqueta `vX.Y.Z` funcionó con la v1.0.0; Dependabot ya abrió sus primeras PR.

## 2. Comprobado

- [x] `python -m pytest programa -q`: 73 pasan. `python -m ruff check programa`: limpio. `pip-audit`: sin vulnerabilidades conocidas.
- [x] Los tests nuevos fallaron antes de cada arreglo y pasan después. Esto confirma, por ejemplo, el fallo del lanzador con proxy.
- [x] En la página real de YouTube, los capítulos vienen en `markersMap` con la clave `DESCRIPTION_CHAPTERS`, la que espera el arreglo.
- [x] **`Transcriptor.exe` compilado y probado:**
  - arranca sin consola y responde a `/api/ping` con la versión;
  - sirve el icono;
  - transcribió el vídeo de Bro Code (42 capítulos, 42 archivos de capítulo);
  - la biblioteca lo lista;
  - «Cerrar programa» termina el proceso y borra `.puerto`;
  - Propiedades → Detalles muestra el nombre, la versión 1.0.0 y la licencia MIT.
- [x] **Accesibilidad**, revisada en el navegador integrado, en modo claro y oscuro: sin texto por debajo del contraste WCAG AA, ningún control sin nombre accesible, ninguna imagen sin `alt`, y pestañas manejables con las flechas.
- [x] **En GitHub:** `pruebas.yml` pasa en Python 3.11, 3.12 y 3.14. `publicar.yml` compiló el `.exe`, superó la prueba de humo y publicó los `.zip` y sus `.sha256`.
- [x] El enlace fijo descarga el `.zip`, y su SHA-256 coincide con el publicado. Contiene `Transcriptor.exe`, `LEEME.txt`, `LICENSE.txt` y `config.ejemplo.json`.

## 3. No comprobado

- **El `.exe` en un PC sin Python** y el aviso de SmartScreen en otro equipo. La compilación en GitHub (máquina limpia) lo cubre en parte.
- **Lighthouse:** no está disponible en el navegador integrado. La accesibilidad se revisó con comprobaciones propias (contraste, nombres, teclado).
- **Firefox:** no probado.
- **Elegir una carpeta de verdad con «Cambiar…»:** sigue cubierto solo con el diálogo simulado.

## 4. Siguiente paso

1. **Revisar las PR de Dependabot** (`youtube-transcript-api` 1.2.5, `actions/checkout` y `actions/setup-python`):
   fusionarlas si sus pruebas pasan. Para la librería, comprobar antes los tests `live`.
2. Cancelar en *Actions* la primera ejecución de «Pruebas», que se quedó colgada por un test que abría el selector
   real (ya corregido). Si no, se cancela sola a las 6 horas.
3. Opcional: página de presentación con GitHub Pages, usando el mismo enlace fijo de descarga.

## 5. Futuras mejoras pendientes

| Ítem | Descripción y estado actual |
|---|---|
| **3.6 Selección de capítulos** | Elegir qué capítulos guardar antes de procesar. Valor bajo: ya existe un archivo por capítulo. |
| **4.4 Vídeos con restricción de edad** | Bloqueo externo de `youtube-transcript-api`; la vista previa ya avisa antes de transcribir. |
| **Firma digital del `.exe`** | Quitaría el aviso de SmartScreen. Cuesta un certificado anual; descartado por ahora (D-12). |

## 6. Problemas conocidos

| Prioridad | Problema | Dónde | Estado |
|---|---|---|---|
| Baja | Si el navegador descarta la pestaña más de 15 min, el programa se cierra. La página lo avisa y basta con volver a abrirlo. | `interfaz.py` (vigilante) | Aceptado (D-10) |
| Baja | La carpeta elegida con «Cambiar…» se olvida al cerrar el programa. | `interfaz.py` | A propósito (D-11) |
| Baja | Al transcribir otra vez, la carpeta conserva su nombre antiguo aunque el vídeo haya cambiado de título. | `extractor.save_outputs` | A propósito: así no se duplica |
| Baja | Vídeos con restricción de edad. | Externo | Bloqueo externo documentado |

## 7. Bloqueos

Ninguno. `youtube-transcript-api` y la lectura de la página usan partes no documentadas de YouTube, que pueden cambiar sin aviso. Dependabot y los tests `live` ayudan a detectarlo.

## 8. Eliminado a propósito (no recrear)

- `INICIAR_INTERFAZ.bat`, `INICIAR_EXTRACTOR.bat`, `INICIAR_DESDE_PORTAPAPELES.bat` y `COMPILAR_EXE.bat` en la raíz. Los sustituye el lanzador único; las versiones de consola están en `programa/herramientas/`.
- `Extractor.exe` e `Interfaz.exe`: los sustituye un único `Transcriptor.exe` (D-12).
- Reescribir en Rust: descartado (D-12).
