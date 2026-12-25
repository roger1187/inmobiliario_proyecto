"""Entidades del catálogo: proyecto, tipologías, ambientes, usos y paletas."""

from dataclasses import dataclass

from app.domain.enums import RenderStatus, RoomKind
from app.domain.geometry import RoomLayout

MAX_LEVELS = 4


@dataclass(frozen=True, slots=True)
class Agency:
    """Inmobiliaria que comercializa el proyecto. Los datos no cargados son ``None``."""

    slug: str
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
    logo_path: str | None


@dataclass(frozen=True, slots=True)
class Project:
    """Proyecto inmobiliario (por ejemplo, Magna)."""

    slug: str
    name: str
    address: str
    agency: Agency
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
class Plan:
    """Imagen de la planta de una tipología y el recorte (x, y, ancho, alto) que la muestra."""

    label: str
    image_path: str
    crop: tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class Render:
    """Imagen realista de un ambiente (una opción de diseño).

    Attributes:
        id: identificador del render.
        name: nombre de la opción (por ejemplo, «Referencial»).
        status: ``PENDING`` mientras se genera, ``READY`` si hay imagen, ``FAILED`` si falló.
        image_path: ruta pública de la imagen; ``None`` hasta que esté lista.
        error: motivo del fallo, en español; ``None`` si no falló.
        client_visible: si el cliente puede ver esta opción cuando se publique.
        outdated: si la opción salió de una imagen referencial que ya se regeneró.
    """

    id: int
    name: str
    status: RenderStatus
    image_path: str | None
    error: str | None
    client_visible: bool = True
    outdated: bool = False


@dataclass(frozen=True, slots=True)
class Room:
    """Ambiente de una tipología, con sus medidas aproximadas en metros.

    ``layout`` es la ubicación en la planta (contorno y cámara) que traiga el CSV; no se guarda
    en el ambiente: sirve para preparar su escena al cargar la tipología.
    """

    code: str
    name: str
    kind: RoomKind | None
    level: int | None
    default_use: str | None
    width: float
    length: float
    area: float
    renders: tuple[Render, ...] = ()
    layout: RoomLayout | None = None


@dataclass(frozen=True, slots=True)
class Typology:
    """Tipología de departamento con sus plantas y ambientes."""

    code: str
    name: str
    area: float
    bedrooms: int
    bathrooms: int
    area_note: str | None
    plans: tuple[Plan, ...]
    rooms: tuple[Room, ...]


@dataclass(frozen=True, slots=True)
class RoomUse:
    """Uso posible de un tipo de ambiente; ``scene`` es la ilustración que se dibuja."""

    code: str
    name: str
    description: str
    scene: str


@dataclass(frozen=True, slots=True)
class Palette:
    """Paleta de color; ``colors`` asocia cada rol (pared, piso…) con su color hexadecimal."""

    code: str
    name: str
    description: str
    colors: dict[str, str]


@dataclass(frozen=True, slots=True)
class Catalog:
    """Catálogo completo de un proyecto.

    Attributes:
        project: datos generales del proyecto.
        typologies: tipologías en el orden en que se muestran.
        uses: usos por tipo de ambiente; el primero de cada tipo es el estándar.
        palettes: paletas en orden; la primera es la estándar.
    """

    project: Project
    typologies: tuple[Typology, ...]
    uses: dict[RoomKind, tuple[RoomUse, ...]]
    palettes: tuple[Palette, ...]
