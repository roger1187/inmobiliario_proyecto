"""Validación y normalización de los datos del proyecto, la inmobiliaria y el logo."""

import re
from urllib.parse import urlparse

from app.domain.administration import (
    AMENITY_OPTIONS,
    BEDROOM_OPTIONS,
    BRAND_FONTS,
    FINANCING_OPTIONS,
    PROJECT_STATUSES,
    SALES_HOURS_OPTIONS,
    AgencyUpdate,
    ProjectUpdate,
)
from app.domain.errors import InvalidProjectInput

HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE = re.compile(r"^[0-9]{9,15}$")
PHONE_SEPARATORS = re.compile(r"[\s()+-]")
TAX_ID = re.compile(r"^[0-9]{11}$")
HTTP_SCHEMES = frozenset({"http", "https"})

MAX_NAME = 120
MAX_ADDRESS = 200
MAX_URL = 300
MAX_LEGAL_NAME = 200
MAX_EMAIL = 200
MAX_FLOORS = 200
MAX_AREA_M2 = 1000.0
MAX_PRICE_PEN = 100_000_000

MAX_LOGO_BYTES = 1024 * 1024
LOGO_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
)
WEBP_RIFF = b"RIFF"
WEBP_TAG = b"WEBP"
WEBP_TAG_OFFSET = 8


def validate_project(update: ProjectUpdate) -> ProjectUpdate:
    """Revisa y normaliza los datos de un proyecto.

    Args:
        update: datos recibidos del formulario.

    Returns:
        Los mismos datos con los textos sin espacios sobrantes y los teléfonos solo con dígitos.

    Raises:
        InvalidProjectInput: si algún dato falta, excede su largo o no tiene un formato válido.
    """
    if not 1 <= update.floors <= MAX_FLOORS:
        raise InvalidProjectInput(f"Los pisos deben estar entre 1 y {MAX_FLOORS}.")
    if not 0 < update.from_area <= MAX_AREA_M2:
        raise InvalidProjectInput(f"El área desde debe ser mayor que 0 y hasta {MAX_AREA_M2:g} m².")
    if not 0 < update.from_price_pen <= MAX_PRICE_PEN:
        raise InvalidProjectInput("El precio desde debe ser mayor que 0.")
    return ProjectUpdate(
        name=_required(update.name, "El nombre del proyecto", MAX_NAME),
        address=_required(update.address, "La dirección", MAX_ADDRESS),
        status=_choice(update.status, PROJECT_STATUSES, "El estado"),
        floors=update.floors,
        bedrooms_label=_choice(update.bedrooms_label, BEDROOM_OPTIONS, "Los dormitorios"),
        from_area=update.from_area,
        from_price_pen=update.from_price_pen,
        sales_hours=_choice(update.sales_hours, SALES_HOURS_OPTIONS, "El horario de atención"),
        financing=_choice(update.financing, FINANCING_OPTIONS, "El financiamiento"),
        amenities=_amenities(update.amenities),
        public_url=_url(update.public_url, "La URL pública", required=True) or "",
        registration_required=update.registration_required,
        sales_phone=_phone(update.sales_phone, "El teléfono de la sala de ventas"),
        sales_whatsapp=_phone(update.sales_whatsapp, "El WhatsApp de la sala de ventas"),
    )


def validate_agency(update: AgencyUpdate) -> AgencyUpdate:
    """Revisa y normaliza los datos de la inmobiliaria y de su marca.

    Args:
        update: datos recibidos del formulario.

    Returns:
        Los mismos datos normalizados (colores en mayúsculas, textos vacíos como ``None``).

    Raises:
        InvalidProjectInput: si algún dato excede su largo o no tiene un formato válido.
    """
    tax_id = _optional(update.tax_id, "El RUC", MAX_NAME)
    if tax_id is not None and not TAX_ID.fullmatch(tax_id):
        raise InvalidProjectInput("El RUC debe tener 11 dígitos.")
    email = _optional(update.contact_email, "El correo", MAX_EMAIL)
    if email is not None and not EMAIL.fullmatch(email):
        raise InvalidProjectInput("El correo no tiene un formato válido.")
    return AgencyUpdate(
        name=_required(update.name, "El nombre de la inmobiliaria", MAX_NAME),
        legal_name=_optional(update.legal_name, "La razón social", MAX_LEGAL_NAME),
        tax_id=tax_id,
        website_url=_url(update.website_url, "La web", required=False),
        contact_email=email,
        contact_phone=_phone(update.contact_phone, "El teléfono"),
        address=_optional(update.address, "La dirección", MAX_ADDRESS),
        brand_primary_color=_color(update.brand_primary_color, "El color principal", True),
        brand_secondary_color=_color(update.brand_secondary_color, "El color secundario", True),
        brand_accent_color=_color(update.brand_accent_color, "El color de acento", False),
        brand_font=_font(update.brand_font),
    )


def detect_logo_extension(content: bytes) -> str:
    """Reconoce el tipo de imagen del logo por su contenido (no por el nombre del archivo).

    Args:
        content: bytes del archivo subido.

    Returns:
        La extensión del archivo: ``png``, ``jpg`` o ``webp``.

    Raises:
        InvalidProjectInput: si está vacío, pesa más de 1 MB o no es PNG, JPG ni WebP.
    """
    if not content:
        raise InvalidProjectInput("El archivo del logo está vacío.")
    if len(content) > MAX_LOGO_BYTES:
        raise InvalidProjectInput("El logo pesa más de 1 MB.")
    for signature, extension in LOGO_SIGNATURES:
        if content.startswith(signature):
            return extension
    if content.startswith(WEBP_RIFF) and content[WEBP_TAG_OFFSET : WEBP_TAG_OFFSET + 4] == WEBP_TAG:
        return "webp"
    raise InvalidProjectInput("El logo debe ser una imagen PNG, JPG o WebP.")


def _required(value: str, label: str, max_length: int) -> str:
    """Quita espacios y exige un texto no vacío que no pase de ``max_length``."""
    text = value.strip()
    if not text:
        raise InvalidProjectInput(f"{label} es obligatorio.")
    if len(text) > max_length:
        raise InvalidProjectInput(f"{label} no puede pasar de {max_length} caracteres.")
    return text


def _optional(value: str | None, label: str, max_length: int) -> str | None:
    """Como :func:`_required`, pero un texto vacío se guarda como ``None``."""
    if value is None or not value.strip():
        return None
    return _required(value, label, max_length)


def _url(value: str | None, label: str, *, required: bool) -> str | None:
    """Exige una dirección http o https con servidor."""
    text = _required(value or "", label, MAX_URL) if required else _optional(value, label, MAX_URL)
    if text is None:
        return None
    parsed = urlparse(text)
    if parsed.scheme not in HTTP_SCHEMES or not parsed.netloc:
        raise InvalidProjectInput(f"{label} debe empezar con http:// o https://.")
    return text


def _phone(value: str | None, label: str) -> str | None:
    """Deja solo los dígitos de un teléfono y exige de 9 a 15."""
    if value is None or not value.strip():
        return None
    digits = PHONE_SEPARATORS.sub("", value)
    if not PHONE.fullmatch(digits):
        raise InvalidProjectInput(f"{label} debe tener de 9 a 15 dígitos.")
    return digits


def _color(value: str | None, label: str, required: bool) -> str | None:
    """Exige un color hexadecimal ``#RRGGBB`` y lo deja en mayúsculas."""
    text = (value or "").strip()
    if not text:
        if required:
            raise InvalidProjectInput(f"{label} es obligatorio.")
        return None
    if not HEX_COLOR.fullmatch(text):
        raise InvalidProjectInput(f"{label} debe tener el formato #RRGGBB.")
    return text.upper()


def _font(value: str | None) -> str | None:
    """Exige una tipografía de la lista permitida."""
    text = (value or "").strip()
    if not text:
        return None
    if text not in BRAND_FONTS:
        raise InvalidProjectInput("La tipografía no está en la lista permitida.")
    return text


def _choice(value: str, options: tuple[str, ...], label: str) -> str:
    """Exige que el valor sea una de las opciones de la lista."""
    text = value.strip()
    if text not in options:
        raise InvalidProjectInput(f"{label} debe ser una de las opciones de la lista.")
    return text


def _amenities(values: tuple[str, ...]) -> tuple[str, ...]:
    """Exige que cada área común sea una opción de la lista (sin repetidas, en su orden)."""
    chosen = {value.strip() for value in values}
    unknown = chosen - set(AMENITY_OPTIONS)
    if unknown:
        raise InvalidProjectInput("Las áreas comunes deben ser opciones de la lista.")
    return tuple(option for option in AMENITY_OPTIONS if option in chosen)
