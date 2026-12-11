---
name: buc-cuil-sin-guiones
description: "CUIL de ciudadanos y CUIT de empresas: SOLO dígitos en la base desde la mig 157 (2026-12-11), con CHECK que rechaza guiones. La API ya guardaba limpio; los guiones eran de seeds viejos. La UI formatea al mostrar."
metadata:
  node_type: memory
  type: reference
  originSessionId: 4ed10f75-1110-405b-a93b-8ba08aa79fe3
  modified: 2026-12-11T20:17:50.546Z
---

`backend/app/schemas/buc.py` (`_validar_modulo11`) valida CUIL/CUIT y **guarda el valor limpio (sin guiones)**; todas las vías de la API (BUC, alta pública, completar ficha, cuenta ZARIS, empresas del portal) escriben solo dígitos.

**Mig 157 (2026-12-11, local y prod):** normalizó las filas viejas (prod: 600 ciudadanos y 1 empresa de San Andrés; local: 437 y 1) y agregó `ck_ciudadanos_cuil_digitos` (`cuil ~ '^[0-9]*$'`) y `ck_empresas_cuit_digitos` (solo para `doc_pais = 'AR'`). Respaldo en `_backup_cuil_cuit_2026_12_11` (prod y local).

**Por qué importaba:** los controles de «ya existe ese CUIL» (`buc.py` alta de ciudadano, `publico_alta.py`, `publico_auth.py` completar ficha) y el único `uqmun_ciudadanos_cuil` comparan **exacto**: una persona guardada con guiones no se detectaba como repetida.

**Origen de los guiones:** `seed_ciudadanos_csv.py` y `seed_inicial.py` formateaban el CUIL con guiones (corregidos el mismo día). Un seed nuevo que arme guiones ahora falla con el CHECK, no en silencio.

**How to apply:**
- Al escribir CUIL/CUIT (seed, migración, vía nueva): solo dígitos. Comparar exacto es correcto.
- Mostrar en UI: formatear al renderizar (`formatCuilInput()` en `web-app/src/modules/ciudadanos/lib/cuilUtils.ts`).
- Los 4 CUIL de 8 dígitos (CUIL = DNI) son marcadores (`publico_perfil._cuil_es_placeholder`): no tocarlos.
- Búsqueda: `digits_expr(col)` en `buc.py` sigue normalizando el texto buscado (teléfonos con guiones, etc.).
- Drift local: en `zaris_dev` no existen los triggers `trg_ciudadanos_modif`/`trg_empresas_modif` (en prod sí).
