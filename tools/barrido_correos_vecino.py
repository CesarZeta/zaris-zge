"""
Barrido de los correos al vecino (baja de la cuenta del portal, Ley 25.326, mig 152).

    python tools/barrido_correos_vecino.py

Después de dar de baja su cuenta, al vecino no se le escribe más (salvo el correo que confirma la baja).
El control es `cuenta_vecino.acepta_correos`. Este barrido recorre backend/app (salvo services/email.py,
que define los envíos) y falla (exit 1, con archivo:línea) si:

  - aparece un uso de `enviar_mail` o `enviar_mail_*` (llamada o referencia, p. ej. en add_task) que no
    está en CLASIFICADOS;
  - un uso clasificado como "vecino" está en una función que no consulta el control
    (`acepta_correos`, o el `_acepta` de notificaciones.py), o "vecino@<función>" y esa función del
    mismo archivo no lo consulta.

Clasificar un uso nuevo es decidir a quién le escribe. Si le escribe a un vecino que puede haber dado de
baja su cuenta, va "vecino" y la función consulta el control.
Spec: planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md §5.2
"""
import ast
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent / "backend" / "app"
PATRON = re.compile(r"^enviar_mail(_\w+)?$")
CONTROL = ("acepta_correos", "_acepta(")

# "<archivo>::<función que contiene el uso>" -> clasificación.
#   "vecino"            la función consulta el control
#   "vecino@<función>"  lo consulta esa función del mismo archivo (la que llama al helper)
#   "interno: …"        le escribe a una cuenta interna (usuarios)
#   "empresa: …"        le escribe a la casilla de una empresa
#   "sesion: …"         le escribe al vecino que está operando (cuenta activa por definición) o a quien
#                       está activando o recuperando su cuenta
#   "baja: …"           el correo que confirma la baja (sale siempre)
CLASIFICADOS: dict[str, str] = {
    # Al vecino que puede haber dado de baja su cuenta: consultan el control.
    "services/push.py::notificar_alta_reclamo_agente": "vecino",
    "services/push.py::notificar_retrabajo_auditoria": "vecino",
    "services/avisos_turnos.py::_enviar": "vecino",
    "services/encuestas_service.py::enviar_email_encuesta": "vecino",
    "services/notificaciones.py::notificar_inicio_a_iniciador": "vecino",
    "services/notificaciones.py::notificar_estado_final_a_iniciador": "vecino",
    "services/tramites/ciclo_vida.py::_mail_vecino": "vecino@_avisar_vecino",
    # La persona que está operando, activando o recuperando su cuenta.
    "api/routes/publico_alta.py::alta_cuenta": "sesion: verificación del correo de quien se registra",
    "api/routes/publico_auth.py::activar_cuenta": "sesion: usuario generado, a quien acaba de activar",
    "api/routes/publico_auth.py::reenviar_activacion": "sesion: reenvío pedido por la persona (credencial activa)",
    "api/routes/publico_auth.py::recuperar_password": "sesion: recuperación pedida por la persona (credencial activa)",
    "api/routes/publico_reclamos.py::crear_mi_reclamo": "sesion: el vecino logueado carga su reclamo",
    "services/cuenta_vecino.py::_encolar_activacion": "sesion: activación (alta, o reapertura pedida por la persona)",
    # Baja: el último correo, sale siempre.
    "services/baja_cuenta.py::dar_baja_cuenta": "baja: confirma la baja de la cuenta",
    # Empresa.
    "api/routes/publico_alta.py::alta_empresa": "empresa: verificación de la casilla de la empresa",
    # Cuentas internas (usuarios).
    "api/routes/auth.py::recuperar_password": "interno: recuperación de clave de una cuenta interna",
    "api/routes/auth.py::recuperar_usuario": "interno: recordatorio de usuario de una cuenta interna",
    "services/cuenta_zaris.py::crear_usuario_interno": "interno: credenciales de una cuenta interna",
    "services/municipios/invitacion.py::crear_invitacion": "interno: invitación a una cuenta interna",
    "services/encuestas_service.py::_notificar_solicitud_contacto": "interno: aviso a administradores y supervisores",
    "services/notificaciones.py::_enviar_mail_y_marcar": "interno: notificaciones a usuarios del backoffice",
}


def _usos(arbol: ast.AST):
    """(línea, nombre, función que lo contiene) por cada Name/Attribute que matchea el patrón."""
    pila: list[str] = []
    out = []

    class V(ast.NodeVisitor):
        def _func(self, n):
            pila.append(n.name)
            self.generic_visit(n)
            pila.pop()

        visit_FunctionDef = _func
        visit_AsyncFunctionDef = _func

        def visit_Name(self, n):
            if isinstance(n.ctx, ast.Load) and PATRON.match(n.id):
                out.append((n.lineno, n.id, pila[-1] if pila else "<módulo>"))

        def visit_Attribute(self, n):
            if PATRON.match(n.attr):
                out.append((n.lineno, n.attr, pila[-1] if pila else "<módulo>"))
            self.generic_visit(n)

    V().visit(arbol)
    return out


def _fuentes_de_funciones(src: str, arbol: ast.AST) -> dict[str, str]:
    lineas = src.splitlines()
    return {n.name: "\n".join(lineas[n.lineno - 1:n.end_lineno])
            for n in ast.walk(arbol) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def main() -> int:
    errores: list[str] = []
    vistos: set[str] = set()
    for ruta in sorted(RAIZ.rglob("*.py")):
        rel = ruta.relative_to(RAIZ).as_posix()
        if rel == "services/email.py":
            continue
        src = ruta.read_text(encoding="utf-8")
        if "enviar_mail" not in src:
            continue
        arbol = ast.parse(src)
        funciones = _fuentes_de_funciones(src, arbol)
        for linea, nombre, func in _usos(arbol):
            clave = f"{rel}::{func}"
            vistos.add(clave)
            clase = CLASIFICADOS.get(clave)
            if clase is None:
                errores.append(f"backend/app/{rel}:{linea}: {nombre} en {func} sin clasificar ({clave!r})")
                continue
            if clase == "vecino" or clase.startswith("vecino@"):
                donde = func if clase == "vecino" else clase.split("@", 1)[1]
                cuerpo = funciones.get(donde, "")
                if not any(c in cuerpo for c in CONTROL):
                    errores.append(f"backend/app/{rel}:{linea}: {nombre} le escribe a un vecino y {donde} "
                                   f"no consulta acepta_correos")
    sobrantes = sorted(set(CLASIFICADOS) - vistos)
    for clave in sobrantes:
        errores.append(f"CLASIFICADOS tiene {clave!r}, que ya no envía correos: sacarlo")
    for e in errores:
        print(e)
    print(f"barrido_correos_vecino: {len(vistos)} usos clasificados revisados, {len(errores)} problemas")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
