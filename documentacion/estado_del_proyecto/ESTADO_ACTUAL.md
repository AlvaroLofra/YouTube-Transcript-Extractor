# Estado actual — Extractor de Transcripciones de YouTube

> Última actualización: 2026-11-22 (sesión «interfaz para el usuario final y raíz limpia»)
> Repositorio Git local: rama `main`. Los cambios de esta sesión **no están confirmados (sin commit)**.

## 1. Dónde estamos

El programa está completo y orientado al usuario final:
- **Arranque:** un único lanzador en la raíz, `Transcribir video de YouTube.bat`, sin ventana visible. El programa se cierra con un botón o solo, tras 15 min sin páginas abiertas.
- **Página paso a paso:** pegar el enlace, vista previa con el vídeo incrustado y su mapa de capítulos, opciones (formatos, limpieza, carpeta de destino con el selector de Windows), barra de progreso por pasos reales y resultado. Siguen la biblioteca con buscador y el modo lectura.
- **Raíz mínima** (D-09): lanzador, `README.md`, `AGENTS.md` (+ punteros), `transcripciones/`, `documentacion/` y `programa/`.
- **Lo de siempre:** doble versión con y sin tiempos, capítulos, formatos opcionales, consola con lote, proxy HTTP/HTTPS/SOCKS, `.exe` opcional.
- **Tests:** pasan **62 de 62**, 59 sin red y 3 con YouTube real, en Python 3.14.7.

## 2. Comprobado

- [x] `python -m pytest programa -q`: 62 pasan, en 16,9 s.
- [x] Mutaciones de las protecciones nuevas: quitar la validación de `Host`, permitir índices de carpeta negativos o no validar el destino hace fallar algún test. Quitar la comprobación de carpeta padre en `safe_folder` no lo detecta ningún test: es una segunda capa redundante con la validación del nombre, igual que antes.
- [x] **Lanzador real:**
  - El `.bat` termina con código 0 y el servidor queda sin ventana.
  - Una segunda ejecución reutiliza la instancia, y un `.puerto` de un proceso muerto no le confunde.
  - El autocierre se probó con `EXTRACTOR_IDLE_SECONDS=4`.
  - «Cerrar programa» termina el proceso y borra `.puerto`.
- [x] **Navegador, con Bro Code (4 h 02 min, 42 capítulos):**
  - La vista previa muestra el vídeo incrustado, el mapa de capítulos, el idioma original y el aviso «ya transcrito».
  - La barra recorre los 4 pasos en 3,6 s.
  - Funcionan el resultado (archivos, 42 de capítulo), la biblioteca (búsqueda «flexbox») y el lector (42 secciones, 3 marcas).
- [x] **Selector de carpetas nativo:** aparece centrado, delante y con el foco, y «Cancelar» deja el destino como estaba.
- [x] `herramientas/build_exe.py` compila `Extractor.exe` e `Interfaz.exe`. `Interfaz.exe` sirve la página, guarda junto al `.exe` y se cierra con el botón. Lo compilado se borró tras la prueba.

## 3. No comprobado

- **Elegir de verdad una carpeta en el selector y transcribir allí:** la herramienta de control del escritorio no permite escribir en el campo «Folder» del diálogo. Ese flujo está cubierto con el diálogo simulado en `tests/test_interfaz.py`, pero conviene probarlo una vez a mano.
- **El `.bat` con doble clic desde el Explorador:** se ejecutó desde la consola, con la apertura del navegador desactivada para la prueba.

La página se revisó en modo oscuro y en modo claro.

## 4. Futuras mejoras pendientes

| Ítem | Descripción y estado actual |
|---|---|
| **3.6 Selección de capítulos** | Elegir qué capítulos guardar antes de procesar. Valor bajo: ya existe un archivo por capítulo. |
| **4.4 Vídeos con restricción de edad** | Bloqueo externo de `youtube-transcript-api`; la vista previa ya avisa antes de transcribir. |
| **Auditoría de accesibilidad** | Medición formal (Lighthouse) de `programa/web/`. |
| **CI** | Cuando haya repositorio remoto. |

## 5. Problemas conocidos

| Prioridad | Problema | Dónde | Estado |
|---|---|---|---|
| Baja | Si el navegador descarta la pestaña más de 15 min, el programa se cierra. La página lo avisa y basta con reabrir el `.bat`. | `interfaz.py` (vigilante) | Aceptado (D-10) |
| Baja | La carpeta elegida con «Cambiar…» se olvida al cerrar el programa. | `interfaz.py` | A propósito (D-11) |
| Baja | Vídeos con restricción de edad. | Externo | Bloqueo externo documentado |

## 6. Siguiente paso

1. Probar a mano «Cambiar…» eligiendo una carpeta.
2. Hacer el commit de esta reorganización. No se ha hecho porque no se ha pedido.

## 7. Bloqueos

Ninguno. `youtube-transcript-api` y la lectura de la página usan partes no documentadas de YouTube, que pueden cambiar sin aviso.

## 8. Eliminado a propósito (no recrear)

- `INICIAR_INTERFAZ.bat`, `INICIAR_EXTRACTOR.bat`, `INICIAR_DESDE_PORTAPAPELES.bat` y `COMPILAR_EXE.bat` en la raíz. Los sustituye el lanzador único; las versiones de consola están en `programa/herramientas/`.
- `build/` y `dist/` en la raíz, con el `Extractor.exe` antiguo. Se regeneran con `programa/herramientas/compilar_exe.bat` en `programa/dist/`.
