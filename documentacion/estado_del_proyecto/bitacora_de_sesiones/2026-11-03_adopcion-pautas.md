# Bitácora de sesión: 2026-11-03 — Adopción de la metodología

- **Agente:** Claude Code (Opus 5.5)
- **Rama:** sin Git

## 1. Objetivo
Aplicar la biblioteca central de pautas a la documentación, la estructura y las instrucciones de agente, **sin modificar el código**.

## 2. Punto de partida
`CLAUDE.md` con todo el contenido, `README.md` con detalles técnicos, `INSTRUCCIONES.md` y `PLAN_DE_MEJORAS.md` en la raíz. Sin `AGENTS.md`, `.gitignore`, `documentacion/`, registro de decisiones ni Git.

## 3. Trabajo realizado
- Contenido de `CLAUDE.md` trasladado a `AGENTS.md`; `CLAUDE.md` y `GEMINI.md` son punteros; añadido `CLAUDE.local.md`.
- `README.md` reducido a lo que ve quien usa el programa. Los comandos y el mapa siguen en `AGENTS.md`, y el uso por consola en `INSTRUCCIONES.md`.
- `INSTRUCCIONES.md` y `PLAN_DE_MEJORAS.md` movidos a `documentacion/guias_y_contexto/`. En el plan solo cambió la referencia de `CLAUDE.md` a `AGENTS.md`.
- Decisiones dispersas reunidas en `DECISIONES.md`; creados estado, índice, mapa de código y `CHANGELOG.md`.
- Como no hay Git, las versiones anteriores de `CLAUDE.md` y `README.md` se conservan en `documentacion/_archivo/2026-11-03_pre_adopcion/`.
- Auditoría contra `CHECKLISTS_CALIDAD.md` §4:

| Área | Estado | Brecha | Prioridad | Esfuerzo |
|---|---|---|---|---|
| Instrucciones de agente | Todo en `CLAUDE.md`, sin `AGENTS.md` ni proporcionalidad | Resuelta | Alta | S |
| Documentación | README mezclado con detalle técnico; decisiones en el plan | Resuelta | Alta | S |
| Calidad | 45 tests en verde; sin CI | Falta CI (requiere Git) | Media | S |
| Dependencias | Versión mínima, no fijada; `pytest` junto a las de uso | Pendiente | Media | S |
| Git | Sin repositorio | Pendiente de decisión del usuario | Media | S |
| Arquitectura | Módulos separados; config centralizada; `extractor.py` con 540 líneas | Vigilar, sin urgencia | Baja | M |
| Seguridad | Interfaz solo local y rutas probadas; posible clave de proxy en `config.json` | `config.json` excluido en `.gitignore` | Baja | S |
| Rendimiento/Accesibilidad | No medidos | Pendiente | Baja | S |

**Decisiones conscientes respetadas:** D-02 a D-06.

## 4. Ficheros
- **Creados:** `AGENTS.md`, `GEMINI.md`, `CLAUDE.local.md`, `.gitignore`, `CHANGELOG.md`, `documentacion/00_INDICE.md`, `ESTADO_ACTUAL.md`, `DECISIONES.md`, esta bitácora y `notas_tecnicas/mapa_codigo.md`.
- **Reescritos:** `CLAUDE.md` y `README.md`.
- **Movidos:** `INSTRUCCIONES.md` y `PLAN_DE_MEJORAS.md`.
- **Sin tocar:** código, tests, web, lanzadores, `requirements.txt`, `pytest.ini`, `config.ejemplo.json` y `transcripciones/`. La huella SHA-256 coincide antes y después.

## 5. Verificación
En una copia temporal, para no generar cachés en el proyecto:

```text
python -m pytest -q -m "not live"   # 42 passed, 3 deselected in 5.27s
python -m pytest -q -m live         # 3 passed, 42 deselected in 26.49s
```

## 6. Pendiente
Ver `ESTADO_ACTUAL.md`: hacer el commit inicial y fijar las dependencias.

## 7. Añadido después
A petición del usuario, se creó el repositorio Git local (rama `main`, sin commits). `git status --ignored` confirma que `transcripciones/`, `CLAUDE.local.md`, `.pytest_cache/` y los `__pycache__/` quedan excluidos.
