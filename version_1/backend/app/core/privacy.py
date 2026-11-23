"""Utilidades para no guardar datos personales completos."""

import ipaddress

IPV6_VISIBLE_GROUPS = 3
HIDDEN_PART = "x"


def mask_ip(address: str | None) -> str | None:
    """Oculta la parte final de una dirección IP.

    Args:
        address: dirección IPv4 o IPv6; puede ser ``None``.

    Returns:
        La IP con su último tramo oculto (``192.168.1.x``), o ``None`` si no hay una
        dirección válida.
    """
    if not address:
        return None
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv4Address):
        return ".".join([*str(ip).split(".")[:3], HIDDEN_PART])
    groups = ip.exploded.split(":")[:IPV6_VISIBLE_GROUPS]
    return ":".join([*groups, HIDDEN_PART])
