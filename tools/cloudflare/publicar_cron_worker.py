# -*- coding: utf-8 -*-
"""
Publica el Worker «zaris-cron-recordatorios» (tools/cloudflare/cron_recordatorios/worker.js) con su
Cron Trigger cada 30 minutos. Dispara POST /api/v1/avisos/mantenimiento/recordatorios en prod.

    python tools/cloudflare/publicar_cron_worker.py                                # código + cron
    python tools/cloudflare/publicar_cron_worker.py --dispatcher-token-file <ruta>  # + secreto
    python tools/cloudflare/publicar_cron_worker.py --solo-verificar                # no escribe nada

El secreto DISPATCHER_TOKEN es el mismo valor que la variable DISPATCHER_TOKEN de Railway. Se carga
desde un archivo y nunca se imprime; si no se pasa, el Worker conserva el que ya tenía. El subdominio
workers.dev queda apagado: el Worker no responde a pedidos, solo corre por el cron.

Token de la API de Cloudflare: credenciales-testing/cloudflare_api_token.txt (NUNCA en el repo), con
permiso Account/Workers Scripts/Edit. Solo biblioteca estándar.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

API = "https://api.cloudflare.com/client/v4"
ZONA = "zaris.com.ar"
NOMBRE = "zaris-cron-recordatorios"
CRON = "*/30 * * * *"
API_URL = "https://zaris-api-production-bf0b.up.railway.app"
FECHA_COMPATIBILIDAD = "2025-06-01"
CODIGO = Path(__file__).resolve().parent / "cron_recordatorios" / "worker.js"
TOKEN_POR_DEFECTO = Path.home() / "Documents" / "ZARIS" / "credenciales-testing" / "cloudflare_api_token.txt"


class Cloudflare:
    def __init__(self, token: str):
        self.token = token

    def pedir(self, metodo: str, ruta: str, cuerpo=None, tipo="application/json"):
        datos = None
        if cuerpo is not None:
            datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode()
        req = urllib.request.Request(API + ruta, data=datos, method=metodo)
        req.add_header("Authorization", f"Bearer {self.token}")
        if datos is not None:
            req.add_header("Content-Type", tipo)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            detalle = e.read().decode(errors="replace")[:500]
            raise RuntimeError(f"{metodo} {ruta} → HTTP {e.code}: {detalle}") from None

    def cuenta(self) -> str:
        zonas = self.pedir("GET", f"/zones?name={ZONA}")["result"]
        if not zonas:
            raise RuntimeError(f"El token no ve la zona {ZONA}")
        return zonas[0]["account"]["id"]


def multipart(partes):
    """partes: lista de (nombre, nombre_archivo, tipo, bytes). Devuelve (cuerpo, content-type)."""
    limite = uuid.uuid4().hex
    cuerpo = b""
    for nombre, archivo, tipo, contenido in partes:
        cuerpo += f"--{limite}\r\n".encode()
        cuerpo += f'Content-Disposition: form-data; name="{nombre}"; filename="{archivo}"\r\n'.encode()
        cuerpo += f"Content-Type: {tipo}\r\n\r\n".encode() + contenido + b"\r\n"
    cuerpo += f"--{limite}--\r\n".encode()
    return cuerpo, f"multipart/form-data; boundary={limite}"


def publicar(cf: Cloudflare, cuenta: str, archivo_secreto):
    base = f"/accounts/{cuenta}/workers/scripts/{NOMBRE}"
    metadata = {
        "main_module": "worker.js",
        "compatibility_date": FECHA_COMPATIBILIDAD,
        "bindings": [{"type": "plain_text", "name": "API_URL", "text": API_URL}],
        "keep_bindings": ["secret_text"],  # republicar el código no borra el secreto
        "observability": {"enabled": True},
    }
    cuerpo, tipo = multipart([
        ("metadata", "metadata.json", "application/json", json.dumps(metadata).encode()),
        ("worker.js", "worker.js", "application/javascript+module", CODIGO.read_bytes()),
    ])
    cf.pedir("PUT", base, cuerpo, tipo)
    print(f"  código publicado ({CODIGO.name})")

    if archivo_secreto:
        valor = Path(archivo_secreto).read_text(encoding="utf-8").strip()
        if not valor:
            raise RuntimeError("El archivo del token del dispatcher está vacío")
        cf.pedir("PUT", f"{base}/secrets", {"name": "DISPATCHER_TOKEN", "text": valor, "type": "secret_text"})
        print(f"  secreto DISPATCHER_TOKEN cargado ({len(valor)} caracteres)")

    cf.pedir("PUT", f"{base}/schedules", [{"cron": CRON}])
    print(f"  cron «{CRON}» configurado")
    cf.pedir("POST", f"{base}/subdomain", {"enabled": False})
    print("  subdominio workers.dev apagado")


def verificar(cf: Cloudflare, cuenta: str) -> bool:
    """Lee el estado por rutas de solo lectura. Las que listan secretos y bindings
    (`/secrets`, `/settings`) responden 404 «This Worker does not exist» con este token aunque el
    Worker exista (2026-12-09): el secreto se verifica con una corrida real (logs del Worker)."""
    cuentas = f"/accounts/{cuenta}/workers/scripts"
    script = next((s for s in cf.pedir("GET", cuentas)["result"] if s["id"] == NOMBRE), None)
    if not script:
        print("  el Worker no existe")
        return False
    base = f"{cuentas}/{NOMBRE}"
    crons = [s["cron"] for s in cf.pedir("GET", f"{base}/schedules")["result"]["schedules"]]
    sub = cf.pedir("GET", f"{base}/subdomain")["result"]
    obs = cf.pedir("GET", f"{base}/script-settings")["result"].get("observability") or {}
    print(f"  manejadores: {script.get('handlers')} · modificado {script.get('modified_on')}")
    print(f"  cron: {crons}")
    print(f"  workers.dev: {'encendido' if sub.get('enabled') else 'apagado'}")
    print(f"  registros: {'activados' if obs.get('enabled') else 'apagados'}")
    return (crons == [CRON] and "scheduled" in (script.get("handlers") or [])
            and not sub.get("enabled") and bool(obs.get("enabled")))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--token-file", default=str(TOKEN_POR_DEFECTO), help="token de la API de Cloudflare")
    p.add_argument("--dispatcher-token-file", help="archivo con el valor de DISPATCHER_TOKEN (Railway)")
    p.add_argument("--solo-verificar", action="store_true")
    args = p.parse_args()

    cf = Cloudflare(Path(args.token_file).read_text(encoding="utf-8").strip())
    cuenta = cf.cuenta()
    if not args.solo_verificar:
        print(f"Publicando {NOMBRE}:")
        publicar(cf, cuenta, args.dispatcher_token_file)
    print(f"Estado de {NOMBRE}:")
    return 0 if verificar(cf, cuenta) else 1


if __name__ == "__main__":
    sys.exit(main())
