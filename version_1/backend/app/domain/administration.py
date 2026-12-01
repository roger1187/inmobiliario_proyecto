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

PROJECT_STATUSES = ("En planos", "En construcción", "Entrega inmediata", "Entregado")
BEDROOM_OPTIONS = ("1", "2", "3", "4", "1 y 2", "2 y 3", "3 y 4", "1 a 3", "2 a 4")
SALES_HOURS_OPTIONS = (
    "Lunes a domingo, de 10 a. m. a 6 p. m.",
    "Lunes a domingo, de 9 a. m. a 7 p. m.",
    "Lunes a sábado, de 10 a. m. a 6 p. m.",
    "Lunes a viernes, de 9 a. m. a 6 p. m.",
    "Solo con cita previa",
)
FINANCING_OPTIONS = (
    "Interbank",
    "BCP",
    "BBVA",
    "Scotiabank",
    "Banco Pichincha",
    "Varios bancos",
    "Fondo Mivivienda",
    "Financiamiento directo",
)
AMENITY_OPTIONS = (
    "Lobby",
    "Bici parking",
    "SUM",
    "Zona de parrilla",
    "Piscina",
    "Gimnasio",
    "Lavandería",
    "Coworking",
    "Sala de juegos",
    "Juegos infantiles",
    "Terraza",
    "Áreas verdes",
    "Sala de cine",
    "Zona para mascotas",
    "Estacionamiento de visitas",
)
"""Opciones que se pueden elegir en el formulario del proyecto (evitan errores de tipeo)."""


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
