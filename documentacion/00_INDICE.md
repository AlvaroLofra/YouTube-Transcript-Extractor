# Índice de la documentación — Transcriptor de vídeos (para YouTube)

Si eres una persona nueva o una sesión de IA sin contexto, lee en este orden:

| Paso | Documento | Para qué |
|---|---|---|
| 1 | [`estado_del_proyecto/ESTADO_ACTUAL.md`](estado_del_proyecto/ESTADO_ACTUAL.md) | Qué funciona, qué falta y cuál es el siguiente paso |
| 2 | [`estado_del_proyecto/DECISIONES.md`](estado_del_proyecto/DECISIONES.md) | Qué se decidió y por qué |
| 3 | Última entrada de [`estado_del_proyecto/bitacora_de_sesiones/`](estado_del_proyecto/bitacora_de_sesiones/) | Qué se hizo en la sesión más reciente |
| 4 | [`../AGENTS.md`](../AGENTS.md) (`CLAUDE.md` y `GEMINI.md` apuntan a él) | Comandos, mapa y reglas técnicas. El código está en `../programa/` |
| 5 | [`notas_tecnicas/mapa_codigo.md`](notas_tecnicas/mapa_codigo.md) | Dónde está cada funcionalidad y qué test la cubre |

## Qué hay en cada carpeta

| Carpeta | Contenido | ¿Se edita? |
|---|---|---|
| `estado_del_proyecto/` | Estado (se sobrescribe), decisiones (solo se añade) y bitácoras | Sí, en cada sesión de trabajo medio o grande |
| `guias_y_contexto/` | Guía de uso y plan de mejoras | Cuando cambie algo estable |
| `notas_tecnicas/` | Mapa de código y modelo de amenazas | Al cambiar módulos o la seguridad |
| `_archivo/` | Versiones anteriores, solo como referencia | No |

## Todos los documentos

| Documento | Contenido |
|---|---|
| [`../README.md`](../README.md) | Presentación del programa |
| [`CHANGELOG.md`](CHANGELOG.md) | Cambios visibles, por versión |
| [`../LICENSE`](../LICENSE) | Licencia MIT |
| [`CREDITOS.md`](CREDITOS.md) | Librerías, herramientas y recursos de terceros, con su licencia |
| [`notas_tecnicas/modelo_amenazas.md`](notas_tecnicas/modelo_amenazas.md) | Modelo de amenazas STRIDE del servidor local |
| [`guias_y_contexto/INSTRUCCIONES.md`](guias_y_contexto/INSTRUCCIONES.md) | Guía de uso completa y solución de problemas |
| [`guias_y_contexto/PLAN_DE_MEJORAS.md`](guias_y_contexto/PLAN_DE_MEJORAS.md) | Comparativa con proyectos similares, backlog y estado de cada mejora |
| [`estado_del_proyecto/bitacora_de_sesiones/2026-11-28_revision-cambios-v1-2.md`](estado_del_proyecto/bitacora_de_sesiones/2026-11-28_revision-cambios-v1-2.md) | Revisión de las Fases 1–3: publicación en Releases, test `live`, caché, ruta de Ajustes y `index.html` dividido |
| [`estado_del_proyecto/bitacora_de_sesiones/2026-11-28_mejoras-usabilidad-v1-2.md`](estado_del_proyecto/bitacora_de_sesiones/2026-11-28_mejoras-usabilidad-v1-2.md) | Auditoría post-v1.0.0 y Fases 1–3: correcciones, optimizaciones, Ajustes, Biblioteca, Lector, `.docx`, idiomas, cola y multiplataforma |
| [`estado_del_proyecto/bitacora_de_sesiones/2026-11-28_preparacion-v1.md`](estado_del_proyecto/bitacora_de_sesiones/2026-11-28_preparacion-v1.md) | v1.0.0: revisión de código, `.exe` portable, licencia, CI y pautas |
| [`estado_del_proyecto/bitacora_de_sesiones/2026-11-22_interfaz-usuario-final.md`](estado_del_proyecto/bitacora_de_sesiones/2026-11-22_interfaz-usuario-final.md) | Lanzador único, vista previa, progreso, destino elegible y raíz limpia (`programa/`) |
| [`estado_del_proyecto/bitacora_de_sesiones/2026-11-03_mejoras-pendientes.md`](estado_del_proyecto/bitacora_de_sesiones/2026-11-03_mejoras-pendientes.md) | Mejoras técnicas, dependencias, SOCKS, portapapeles y empaquetado |
| [`estado_del_proyecto/bitacora_de_sesiones/2026-11-03_adopcion-pautas.md`](estado_del_proyecto/bitacora_de_sesiones/2026-11-03_adopcion-pautas.md) | Adopción de la metodología y auditoría inicial |
| [`_archivo/2026-11-03_pre_adopcion/`](_archivo/2026-11-03_pre_adopcion/) | `CLAUDE.md` y `README.md` anteriores a la adopción |
