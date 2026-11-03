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
- **Estado:** Tomada
- **Problema:** Se valoró procesar listas y canales, con o sin `yt-dlp`.
- **Decisión adoptada y motivo:** Un vídeo en cada uso. La pregunta sobre `yt-dlp` queda sin objeto.
- **Consecuencias:** Se descartan 2.1, 2.2, 2.5, 2.6, 2.7 y 3.1 del plan. `--batch` se mantiene para una lista de enlaces escrita a mano.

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
- **Estado:** Tomada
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
