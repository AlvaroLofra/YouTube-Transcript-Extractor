# Créditos y licencias de terceros

El código de este proyecto se publica con licencia **MIT** (ver [`LICENSE`](../LICENSE)).
Este documento lista lo que se usa de terceros, con su licencia, como pide la guía de arquitectura (§9).

## Librerías que usa el programa
Se instalan con `programa/requirements.txt` y van dentro de `Transcriptor.exe`.

| Componente | Versión | Licencia | Para qué |
|---|---|---|---|
| [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api) | 1.2.4 | MIT | Descargar la transcripción oficial |
| [requests](https://github.com/psf/requests) | 2.x (dependencia) | Apache-2.0 | Peticiones web de la librería anterior |
| [urllib3](https://github.com/urllib3/urllib3) | 2.x (dependencia) | MIT | Dependencia de requests |
| [certifi](https://github.com/certifi/python-certifi) | (dependencia) | MPL-2.0 | Certificados para conexiones seguras (código fuente público en su repositorio) |
| [idna](https://github.com/kjd/idna) · [charset-normalizer](https://github.com/jawah/charset_normalizer) | (dependencias) | BSD-3-Clause · MIT | Dependencias de requests |
| [defusedxml](https://github.com/tiran/defusedxml) | 0.7.1 (dependencia) | PSF | Lectura segura de XML |
| [PySocks](https://github.com/Anorov/PySocks) | 1.7.1 | BSD | Proxy SOCKS opcional |
| Python y Tcl/Tk (selector de carpetas) | 3.12 | PSF · licencia BSD de Tcl/Tk | Intérprete incluido en el `.exe` |

## Herramientas de desarrollo (no se distribuyen)
| Herramienta | Licencia | Para qué |
|---|---|---|
| [PyInstaller](https://pyinstaller.org/) | GPL-2.0 con excepción para el cargador | Crear el `.exe`. La excepción permite repartir ejecutables con cualquier licencia |
| [pytest](https://pytest.org/) | MIT | Tests |
| [ruff](https://github.com/astral-sh/ruff) | MIT | Revisión de estilo |
| [pip-audit](https://github.com/pypa/pip-audit) | Apache-2.0 | Vulnerabilidades conocidas |
| [Pillow](https://python-pillow.github.io/) | MIT-CMU | Dibujar el icono |

## Recursos gráficos
| Recurso | Origen | Licencia |
|---|---|---|
| Icono (`programa/web/icono.ico` y `.png`) | Diseño propio del proyecto, generado por `programa/herramientas/crear_icono.py` | MIT, como el código |
| Fuentes de la interfaz | Bahnschrift y Segoe UI, ya incluidas en Windows: no se distribuyen | — |

## Marcas
YouTube es una marca de Google LLC. Este proyecto no está afiliado a YouTube ni a Google, ni cuenta con su respaldo.
El nombre se usa solo para describir con qué vídeos funciona.
