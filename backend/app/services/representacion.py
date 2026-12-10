"""
Representantes de una empresa (trámites de empresa, spec 2026-12-09 §5.0 y §5.2).

Una vinculación es una fila de `ciudadano_empresa` (persona + empresa + tipo de representación). Una
persona tiene a lo sumo UNA vinculación activa con cada empresa; cambiar el tipo da de baja la fila y
crea (o reactiva) otra, así la validación de la vieja no pasa a la nueva. El único de la tabla incluye
el tipo, por eso revincular con un tipo que ya tuvo reactiva esa fila.

Qué tipos actúan en nombre de la empresa lo dice `tipo_representacion.puede_actuar` (mig 150).
La validación presencial de una vinculación vive en `ciudadano_empresa_validacion` (una activa por
vinculación). NO commitea: el llamador commitea.
"""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.cuenta_vecino import exigir_cuenta_vecino

MSG_YA_VINCULADA = "Ya está vinculada a esta empresa: cambiale el tipo de representación"
MSG_VINCULACION_NO_ENCONTRADA = "Vinculación no encontrada"
MSG_TIPO_INEXISTENTE = "Tipo de representación inexistente"
MOTIVO_BAJA = "Vinculación dada de baja"
MSG_YA_VALIDADA = "La representación ya está validada"
MSG_SIN_VALIDACION = "La representación no tiene una validación activa"


async def _empresa_del_municipio(db: AsyncSession, id_empresa: int, id_municipio: int) -> None:
    if not (await db.execute(
        text("SELECT 1 FROM empresas WHERE id_empresa = :e AND activo AND id_municipio = :m"),
        {"e": id_empresa, "m": id_municipio},
    )).fetchone():
        raise HTTPException(404, "Empresa no encontrada")


async def _tipo_valido(db: AsyncSession, id_tipo: int) -> None:
    if not (await db.execute(
        text("SELECT 1 FROM tipo_representacion WHERE id = :t AND activo IS NOT FALSE"), {"t": id_tipo},
    )).fetchone():
        raise HTTPException(422, MSG_TIPO_INEXISTENTE)


async def vinculacion_activa(db: AsyncSession, id_vinculacion: int, id_municipio: int) -> dict:
    """La vinculación activa del municipio, o 404 (ajena e inexistente son lo mismo)."""
    fila = (await db.execute(
        text("""SELECT ce.id, ce.id_ciudadano, ce.id_empresa, ce.id_tipo_representacion
                  FROM ciudadano_empresa ce
                  JOIN empresas e ON e.id_empresa = ce.id_empresa AND e.activo
                 WHERE ce.id = :i AND ce.activo AND ce.id_municipio = :m"""),
        {"i": id_vinculacion, "m": id_municipio},
    )).mappings().first()
    if not fila:
        raise HTTPException(404, MSG_VINCULACION_NO_ENCONTRADA)
    return dict(fila)


async def listar_vinculaciones(db: AsyncSession, id_empresa: int, id_municipio: int) -> list[dict]:
    await _empresa_del_municipio(db, id_empresa, id_municipio)
    filas = (await db.execute(
        text("""
            SELECT ce.id, ce.id_ciudadano, c.apellido, c.nombre, c.doc_nro,
                   ce.id_tipo_representacion, tr.tipo AS tipo_representacion, tr.puede_actuar,
                   EXISTS (SELECT 1 FROM ciudadano_credencial cc
                            WHERE cc.id_ciudadano = ce.id_ciudadano AND cc.activo) AS tiene_cuenta,
                   v.fecha AS validacion_fecha, v.documento_presentado AS validacion_documento,
                   NULLIF(TRIM(COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, ''), ', '), '')
                       AS validacion_agente
              FROM ciudadano_empresa ce
              JOIN ciudadanos c ON c.id_ciudadano = ce.id_ciudadano
              JOIN tipo_representacion tr ON tr.id = ce.id_tipo_representacion
              LEFT JOIN ciudadano_empresa_validacion v ON v.id_ciudadano_empresa = ce.id AND v.activo
              LEFT JOIN agentes a ON a.id_agente = v.id_agente
             WHERE ce.id_empresa = :e AND ce.activo AND ce.id_municipio = :m
             ORDER BY c.apellido, c.nombre, ce.id
        """),
        {"e": id_empresa, "m": id_municipio},
    )).mappings().all()
    out = []
    for f in filas:
        d = dict(f)
        fecha, doc, agente = d.pop("validacion_fecha"), d.pop("validacion_documento"), d.pop("validacion_agente")
        d["validacion"] = ({"fecha": fecha, "agente_nombre": agente, "documento_presentado": doc}
                           if fecha else None)
        out.append(d)
    return out


async def vincular(db: AsyncSession, *, id_empresa: int, id_ciudadano: int, id_tipo_representacion: int,
                   id_municipio: int) -> int:
    """Vincula a una persona del municipio, con cuenta del portal, a la empresa. Devuelve el id de la fila."""
    await _empresa_del_municipio(db, id_empresa, id_municipio)
    if not (await db.execute(
        text("SELECT 1 FROM ciudadanos WHERE id_ciudadano = :c AND activo AND id_municipio = :m"),
        {"c": id_ciudadano, "m": id_municipio},
    )).fetchone():
        raise HTTPException(404, "Ciudadano no encontrado")
    await _tipo_valido(db, id_tipo_representacion)
    # Toma las filas de la persona con la empresa. Si no tenía ninguna, dos altas en paralelo no tienen
    # qué bloquear: las frena el índice uq_ciudadano_empresa_activa (mig 151) y acá se vuelve 409.
    filas = (await db.execute(
        text("""SELECT id, id_tipo_representacion, activo FROM ciudadano_empresa
                 WHERE id_ciudadano = :c AND id_empresa = :e FOR UPDATE"""),
        {"c": id_ciudadano, "e": id_empresa},
    )).mappings().all()
    # Ya vinculada gana sobre «sin cuenta»: lo que hay que hacer es cambiarle el tipo, no darle cuenta.
    if any(f["activo"] for f in filas):
        raise HTTPException(409, MSG_YA_VINCULADA)
    await exigir_cuenta_vecino(db, id_ciudadano)
    previa = next((f for f in filas if f["id_tipo_representacion"] == id_tipo_representacion), None)
    try:
        async with db.begin_nested():
            if previa:
                await db.execute(text("UPDATE ciudadano_empresa SET activo = TRUE WHERE id = :i"), {"i": previa["id"]})
                return previa["id"]
            return (await db.execute(
                text("""INSERT INTO ciudadano_empresa (id_ciudadano, id_empresa, id_tipo_representacion, activo, id_municipio)
                        VALUES (:c, :e, :t, TRUE, :m) RETURNING id"""),
                {"c": id_ciudadano, "e": id_empresa, "t": id_tipo_representacion, "m": id_municipio},
            )).scalar_one()
    except IntegrityError as e:
        if "uq_ciudadano_empresa_activa" in str(e.orig):
            raise HTTPException(409, MSG_YA_VINCULADA) from e
        raise


async def _revocar_por_baja(db: AsyncSession, id_vinculacion: int, id_usuario: Optional[int]) -> None:
    await db.execute(
        text("""UPDATE ciudadano_empresa_validacion
                   SET activo = FALSE, motivo_revocacion = :mot, fecha_revocacion = NOW(),
                       fecha_modificacion = NOW(), id_usuario_modificacion = :u
                 WHERE id_ciudadano_empresa = :i AND activo"""),
        {"mot": MOTIVO_BAJA, "u": id_usuario, "i": id_vinculacion},
    )


async def dar_de_baja(db: AsyncSession, *, id_vinculacion: int, id_municipio: int, id_usuario: Optional[int]) -> None:
    await vinculacion_activa(db, id_vinculacion, id_municipio)
    await db.execute(text("UPDATE ciudadano_empresa SET activo = FALSE WHERE id = :i"), {"i": id_vinculacion})
    await _revocar_por_baja(db, id_vinculacion, id_usuario)


async def cambiar_tipo(db: AsyncSession, *, id_vinculacion: int, id_tipo_representacion: int, id_municipio: int,
                       id_usuario: Optional[int]) -> int:
    """Baja de la vinculación y alta (o reactivación) con el tipo nuevo. Devuelve el id de la fila activa."""
    v = await vinculacion_activa(db, id_vinculacion, id_municipio)
    if v["id_tipo_representacion"] == id_tipo_representacion:
        return v["id"]
    await _tipo_valido(db, id_tipo_representacion)
    await dar_de_baja(db, id_vinculacion=id_vinculacion, id_municipio=id_municipio, id_usuario=id_usuario)
    return await vincular(db, id_empresa=v["id_empresa"], id_ciudadano=v["id_ciudadano"],
                          id_tipo_representacion=id_tipo_representacion, id_municipio=id_municipio)


async def representacion_validada(db: AsyncSession, id_vinculacion: int) -> Optional[dict]:
    """`{fecha, agente_nombre, documento_presentado}` de la validación activa de la vinculación, o None."""
    fila = (await db.execute(
        text("""SELECT v.fecha, v.documento_presentado,
                       NULLIF(TRIM(COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, ''), ', '), '') AS agente_nombre
                  FROM ciudadano_empresa_validacion v
                  LEFT JOIN agentes a ON a.id_agente = v.id_agente
                 WHERE v.id_ciudadano_empresa = :i AND v.activo
                 LIMIT 1"""),
        {"i": id_vinculacion},
    )).mappings().first()
    return dict(fila) if fila else None


async def validar_representacion(
    db: AsyncSession, *, id_vinculacion: int, id_municipio: int, id_agente: int, id_usuario: Optional[int],
    documento_presentado: str, observacion: Optional[str],
) -> None:
    await vinculacion_activa(db, id_vinculacion, id_municipio)
    if await representacion_validada(db, id_vinculacion):
        raise HTTPException(409, MSG_YA_VALIDADA)
    try:
        # SAVEPOINT: si pierde la carrera contra otra validación, la sesión sigue usable.
        async with db.begin_nested():
            await db.execute(
                text("""INSERT INTO ciudadano_empresa_validacion
                          (id_ciudadano_empresa, id_agente, documento_presentado, observacion,
                           id_municipio, id_usuario_alta, id_usuario_modificacion)
                        VALUES (:i, :ag, :doc, :obs, :mun, :u, :u)"""),
                {"i": id_vinculacion, "ag": id_agente, "doc": documento_presentado, "obs": observacion,
                 "mun": id_municipio, "u": id_usuario},
            )
    except IntegrityError:
        raise HTTPException(409, MSG_YA_VALIDADA)


async def revocar_representacion(
    db: AsyncSession, *, id_vinculacion: int, id_municipio: int, id_agente: Optional[int],
    id_usuario: Optional[int], motivo: str,
) -> None:
    await vinculacion_activa(db, id_vinculacion, id_municipio)
    res = await db.execute(
        text("""UPDATE ciudadano_empresa_validacion
                   SET activo = FALSE, motivo_revocacion = :m, id_agente_revoca = :ag,
                       fecha_revocacion = NOW(), fecha_modificacion = NOW(), id_usuario_modificacion = :u
                 WHERE id_ciudadano_empresa = :i AND activo"""),
        {"m": motivo, "ag": id_agente, "u": id_usuario, "i": id_vinculacion},
    )
    if res.rowcount == 0:
        raise HTTPException(404, MSG_SIN_VALIDACION)
