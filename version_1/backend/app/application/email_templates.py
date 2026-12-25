"""Cuerpo HTML de los correos del portal, con los colores y la tipografía de la inmobiliaria."""

import re
from html import escape

from app.domain.catalog import Agency

DEFAULT_PRIMARY = "#C10230"
DEFAULT_SECONDARY = "#424041"
DEFAULT_FONT = "Kumbh Sans"
FONT_FALLBACK = "Arial, Helvetica, sans-serif"
PLATFORM_NAME = "Planova"
WHITE = "#FFFFFF"
BLACK = "#000000"
MIN_CONTRAST = 4.5
PAGE_BACKGROUND = "#F4F2F2"
HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
FONT_NAME = re.compile(r"^[A-Za-z0-9 ]{1,60}$")


def render_worker_notice(
    agency: Agency | None,
    agency_name: str,
    title: str,
    paragraphs: list[str],
    button_label: str,
    button_url: str,
) -> str:
    """Arma el correo HTML que avisa a un trabajador.

    Args:
        agency: inmobiliaria, de la que salen colores y tipografía; ``None`` usa los de Dkasa.
        agency_name: nombre de la inmobiliaria que se muestra en la cabecera.
        title: título del mensaje.
        paragraphs: párrafos de texto simple (se escapan).
        button_label: texto del botón.
        button_url: dirección a la que lleva el botón.

    Returns:
        El documento HTML, con estilos en línea (los clientes de correo no leen hojas de estilo).
    """
    primary = _color(agency.brand_primary_color if agency else None, DEFAULT_PRIMARY)
    secondary = _color(agency.brand_secondary_color if agency else None, DEFAULT_SECONDARY)
    on_primary = WHITE if _contrast(primary, WHITE) >= MIN_CONTRAST else BLACK
    font = f"'{_font(agency.brand_font if agency else None)}', {FONT_FALLBACK}"
    paragraph_style = "margin:0 0 14px;font-size:16px;line-height:1.5;color:#333333;"
    body = "".join(f'<p style="{paragraph_style}">{escape(text)}</p>' for text in paragraphs)
    return (
        '<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">'
        f"<title>{escape(title)}</title></head>"
        f'<body style="margin:0;padding:24px 12px;background:{PAGE_BACKGROUND};'
        f'font-family:{font};">'
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0"><tr>'
        '<td align="center">'
        '<table role="presentation" width="560" cellspacing="0" cellpadding="0" border="0" '
        'style="max-width:560px;width:100%;background:#FFFFFF;border-radius:12px;overflow:hidden;">'
        f'<tr><td style="background:{primary};color:{on_primary};padding:20px 28px;'
        f'font-family:{font};font-size:22px;font-weight:700;">{escape(agency_name)}</td></tr>'
        f'<tr><td style="padding:28px;font-family:{font};">'
        f'<h1 style="margin:0 0 16px;font-size:22px;color:{secondary};">{escape(title)}</h1>'
        f"{body}"
        f'<p style="margin:24px 0;"><a href="{escape(button_url, quote=True)}" '
        f'style="display:inline-block;background:{primary};color:{on_primary};'
        "text-decoration:none;font-weight:700;font-size:16px;padding:12px 24px;"
        f'border-radius:999px;">{escape(button_label)}</a></p>'
        "</td></tr>"
        f'<tr><td style="padding:16px 28px;background:{secondary};color:{WHITE};'
        f'font-family:{font};font-size:13px;">Con tecnología {PLATFORM_NAME}</td></tr>'
        "</table></td></tr></table></body></html>"
    )


def _color(value: str | None, default: str) -> str:
    """Un color hexadecimal válido (``#RRGGBB``); si no lo es, el de por defecto."""
    return value.upper() if value and HEX_COLOR.fullmatch(value) else default


def _font(value: str | None) -> str:
    """El nombre de la tipografía si es seguro de poner en un estilo; si no, la de Dkasa."""
    return value if value and FONT_NAME.fullmatch(value) else DEFAULT_FONT


def _luminance(hex_color: str) -> float:
    """Luminancia relativa WCAG de un color ``#RRGGBB``."""
    channels = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(first: str, second: str) -> float:
    """Relación de contraste WCAG entre dos colores (de 1 a 21)."""
    high, low = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)
