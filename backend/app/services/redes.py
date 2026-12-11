"""
Redes sociales del municipio (2026-12-11): las carga el administrador en Configuración → Identidad y el
portal del vecino las muestra en la tarjeta «Accedé a nuestras redes» del inicio.

Una clave por red en configuracion_general (`municipio_red_<codigo>`, leída y guardada con
leer_configs/guardar_config, como el resto de la identidad). Vacía = el municipio no la tiene y el portal
no la muestra. Solo `https://` y, salvo el sitio web, solo el dominio de esa red: una dirección mal
copiada se rechaza al guardar y no llega al vecino.
"""
from urllib.parse import urlsplit

# (código, etiqueta, dominios aceptados). El orden es el de la tarjeta del portal.
REDES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("instagram", "Instagram", ("instagram.com",)),
    ("facebook", "Facebook", ("facebook.com", "fb.com")),
    ("x", "X", ("x.com", "twitter.com")),
    ("youtube", "YouTube", ("youtube.com", "youtu.be")),
    ("tiktok", "TikTok", ("tiktok.com",)),
    ("linkedin", "LinkedIn", ("linkedin.com",)),
    ("whatsapp", "WhatsApp", ("wa.me", "whatsapp.com")),
    ("web", "Sitio web", ()),  # cualquier dominio
)
CODIGOS = tuple(c for c, _, _ in REDES)
ETIQUETAS = {c: e for c, e, _ in REDES}
_DOMINIOS = {c: d for c, _, d in REDES}
MAX_LARGO = 300


def clave(codigo: str) -> str:
    return f"municipio_red_{codigo}"


CLAVES_REDES = tuple(clave(c) for c in CODIGOS)


def validar_red(codigo: str, url: str) -> str:
    """Devuelve la dirección limpia ('' = quitarla) o levanta ValueError con un mensaje para la pantalla."""
    if codigo not in _DOMINIOS:
        raise ValueError(f"Red desconocida: {codigo}")
    url = (url or "").strip()
    if not url:
        return ""
    etiqueta = ETIQUETAS[codigo]
    if len(url) > MAX_LARGO:
        raise ValueError(f"{etiqueta}: la dirección es demasiado larga.")
    partes = urlsplit(url)
    if partes.scheme != "https" or not partes.hostname or any(ch.isspace() for ch in url):
        raise ValueError(f"{etiqueta}: la dirección tiene que empezar con https:// y no llevar espacios.")
    dominios = _DOMINIOS[codigo]
    host = partes.hostname.lower()
    if dominios and not any(host == d or host.endswith("." + d) for d in dominios):
        raise ValueError(f"{etiqueta}: la dirección tiene que ser de {' o '.join(dominios)}.")
    return url


def redes_publicas(valores: dict[str, str]) -> list[dict[str, str]]:
    """Las redes cargadas, en el orden de la tarjeta: [{red, etiqueta, url}]. `valores` va por clave.
    Una dirección guardada que ya no pasa la validación (cargada a mano en Maestros) no se publica."""
    salida = []
    for codigo in CODIGOS:
        try:
            url = validar_red(codigo, valores.get(clave(codigo)) or "")
        except ValueError:
            continue
        if url:
            salida.append({"red": codigo, "etiqueta": ETIQUETAS[codigo], "url": url})
    return salida
