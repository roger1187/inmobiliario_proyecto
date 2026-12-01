"""Datos editables del proyecto y de la inmobiliaria (los cambia un administrador)."""

from dataclasses import dataclass

BRAND_FONTS = (
    "Kumbh Sans",
    "Inter",
    "Poppins",
    "Montserrat",
    "Lato",
    "Open Sans",
    "Roboto",
    "Nunito Sans",
    "Raleway",
    "Playfair Display",
)
"""Tipografías de Google Fonts permitidas para la marca (el frontend las carga por nombre)."""


@dataclass(frozen=True, slots=True)
class ProjectUpdate:
    """Datos del proyecto que un administrador puede editar."""

    name: str
    address: str
    status: str
    floors: int
    bedrooms_label: str
    from_area: float
    from_price_pen: int
    sales_hours: str
    financing: str
    amenities: tuple[str, ...]
    public_url: str
    registration_required: bool
    sales_phone: str | None
    sales_whatsapp: str | None


@dataclass(frozen=True, slots=True)
class AgencyUpdate:
    """Datos de la inmobiliaria y de su marca que un administrador puede editar."""

    name: str
    legal_name: str | None
    tax_id: str | None
    website_url: str | None
    contact_email: str | None
    contact_phone: str | None
    address: str | None
    brand_primary_color: str | None
    brand_secondary_color: str | None
    brand_accent_color: str | None
    brand_font: str | None
