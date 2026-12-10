"""
A quién se le avisa de un trámite de empresa y quién puede responder por ella (trámites de empresa,
spec 2026-12-09 §5.6 y §5.7).

- Avisos: a CADA persona con una vinculación activa con la empresa (cualquier tipo, también el
  Contacto autorizado) y con cuenta del portal: la bandeja y el push solo si ya la activó; el mail
  también si está pendiente (si no, un pedido podría salir sin que nadie se entere). El mail a la casilla de la empresa sigue
  saliendo aparte, como siempre (decisión de César: es el único canal de las empresas de ventanilla).
- Pedidos: solo se le pide algo a una empresa si alguien puede responder (vinculación activa que
  actúa, cuenta del portal y, si el tipo lo exige, representación validada).
"""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def vinculados_con_cuenta(db: AsyncSession, id_empresa: int) -> list[dict]:
    """`[{id_ciudadano, email, nombre, activada, puede_actuar}]` de los vinculados activos con cuenta del
    portal (activada o pendiente de activar). `puede_actuar` = su tipo de representación actúa en nombre
    de la empresa (el Contacto autorizado solo ve: sus avisos no le piden que responda)."""
    filas = (await db.execute(
        text("""
            SELECT c.id_ciudadano, c.email,
                   TRIM(COALESCE(c.nombre, '') || ' ' || COALESCE(c.apellido, '')) AS nombre,
                   bool_or(cc.activado_en IS NOT NULL) AS activada,
                   bool_or(COALESCE(tr.puede_actuar, FALSE)) AS puede_actuar
              FROM ciudadano_empresa ce
              LEFT JOIN tipo_representacion tr ON tr.id = ce.id_tipo_representacion
              JOIN ciudadanos c ON c.id_ciudadano = ce.id_ciudadano AND c.activo
              JOIN ciudadano_credencial cc ON cc.id_ciudadano = c.id_ciudadano AND cc.activo
             WHERE ce.id_empresa = :e AND ce.activo
             GROUP BY c.id_ciudadano, c.email, c.nombre, c.apellido
             ORDER BY c.id_ciudadano
        """),
        {"e": id_empresa},
    )).mappings().all()
    return [dict(f) for f in filas]


async def alguien_puede_responder(db: AsyncSession, *, id_empresa: int, exige_validacion: bool) -> bool:
    fila = (await db.execute(
        text("""
            SELECT 1
              FROM ciudadano_empresa ce
              JOIN tipo_representacion tr ON tr.id = ce.id_tipo_representacion AND tr.puede_actuar
              JOIN ciudadanos c ON c.id_ciudadano = ce.id_ciudadano AND c.activo
              JOIN ciudadano_credencial cc ON cc.id_ciudadano = c.id_ciudadano AND cc.activo
             WHERE ce.id_empresa = :e AND ce.activo
               AND (NOT CAST(:val AS boolean) OR EXISTS (
                     SELECT 1 FROM ciudadano_empresa_validacion v
                      WHERE v.id_ciudadano_empresa = ce.id AND v.activo))
             LIMIT 1
        """),
        {"e": id_empresa, "val": exige_validacion},
    )).fetchone()
    return fila is not None
