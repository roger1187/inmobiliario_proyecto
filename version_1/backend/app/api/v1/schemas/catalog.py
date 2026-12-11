"""Salida de ``GET /catalog``.

Conserva **exactamente la forma** de ``PROJECT``, ``TYPOLOGIES``, ``USES`` y ``PALETTES``
de ``js/data.js`` (nombres en camelCase, ``w``/``l``, ``img``, ``p``…) para no romper al frontend.
Los campos opcionales sin valor se omiten de la respuesta.
"""

from pydantic import BaseModel, ConfigDict, Field

from app.domain.catalog import Catalog, Palette, Plan, Render, Room, RoomUse, Typology


class _Schema(BaseModel):
    """Base: permite construir por nombre de campo y por alias."""

    model_config = ConfigDict(populate_by_name=True)


class RegistroSchema(_Schema):
    """Política de registro del cliente."""

    obligatorio: bool


class ProjectInfoSchema(_Schema):
    """Datos públicos del proyecto."""

    status: str
    floors: int
    bedrooms: str
    from_area: float = Field(alias="fromArea")
    from_price: int = Field(alias="fromPrice")
    hours: str
    financing: str
    amenities: list[str]


class BrandSchema(_Schema):
    """Marca de la inmobiliaria: colores base, tipografía y logo (los opcionales se omiten)."""

    primary: str | None = None
    secondary: str | None = None
    accent: str | None = None
    font: str | None = None
    logo: str | None = None


class ProjectSchema(_Schema):
    """Proyecto."""

    id: str
    name: str
    address: str
    agency: str
    brand: BrandSchema
    sales_phone: str | None = Field(default=None, alias="salesPhone")
    sales_whatsapp: str | None = Field(default=None, alias="salesWhatsapp")
    public_url: str = Field(alias="publicUrl")
    registro: RegistroSchema
    info: ProjectInfoSchema


class PlanSchema(_Schema):
    """Planta de una tipología."""

    label: str
    img: str
    crop: list[int]


class RenderSchema(_Schema):
    """Imagen realista de un ambiente (opción de diseño)."""

    id: int
    name: str
    status: str
    img: str | None = None
    error: str | None = None
    visible: bool = True  # si el cliente puede ver esta opción al publicar
    outdated: bool | None = None  # True si salió de una referencial que ya se regeneró


class RoomSchema(_Schema):
    """Ambiente de una tipología."""

    id: str
    name: str
    kind: str | None = None
    level: int | None = None
    default_use: str | None = Field(default=None, alias="defaultUse")
    w: float
    l: float  # noqa: E741  (nombre fijado por el contrato con el frontend)
    area: float
    renders: list[RenderSchema] | None = None  # se omite si el ambiente no tiene imágenes


class TypologySchema(_Schema):
    """Tipología de departamento."""

    id: str
    name: str
    area: float
    area_note: str | None = Field(default=None, alias="areaNote")
    bedrooms: int
    bathrooms: int
    plans: list[PlanSchema]
    rooms: list[RoomSchema]

    @classmethod
    def from_domain(cls, typology: Typology) -> "TypologySchema":
        """Convierte una tipología del dominio a la forma que consume el frontend.

        Args:
            typology: tipología del dominio.

        Returns:
            La tipología lista para serializarse.
        """
        return _typology(typology)


class UseSchema(_Schema):
    """Uso posible de un tipo de ambiente."""

    id: str
    name: str
    desc: str
    scene: str


class PaletteSchema(_Schema):
    """Paleta de color."""

    id: str
    name: str
    desc: str
    p: dict[str, str]


class CatalogSchema(_Schema):
    """Catálogo completo de un proyecto."""

    project: ProjectSchema
    typologies: list[TypologySchema]
    uses: dict[str, list[UseSchema]]
    palettes: list[PaletteSchema]

    @classmethod
    def from_domain(cls, catalog: Catalog) -> "CatalogSchema":
        """Convierte el catálogo del dominio a la forma que consume el frontend.

        Args:
            catalog: catálogo del dominio.

        Returns:
            El catálogo listo para serializarse.
        """
        project = catalog.project
        return cls(
            project=ProjectSchema(
                id=project.slug,
                name=project.name,
                address=project.address,
                agency=project.agency.name,
                brand=BrandSchema(
                    primary=project.agency.brand_primary_color,
                    secondary=project.agency.brand_secondary_color,
                    accent=project.agency.brand_accent_color,
                    font=project.agency.brand_font,
                    logo=project.agency.logo_path,
                ),
                sales_phone=project.sales_phone,
                sales_whatsapp=project.sales_whatsapp,
                public_url=project.public_url,
                registro=RegistroSchema(obligatorio=project.registration_required),
                info=ProjectInfoSchema(
                    status=project.status,
                    floors=project.floors,
                    bedrooms=project.bedrooms_label,
                    from_area=project.from_area,
                    from_price=project.from_price_pen,
                    hours=project.sales_hours,
                    financing=project.financing,
                    amenities=list(project.amenities),
                ),
            ),
            typologies=[_typology(t) for t in catalog.typologies],
            uses={kind.value: [_use(u) for u in uses] for kind, uses in catalog.uses.items()},
            palettes=[_palette(p) for p in catalog.palettes],
        )


def _typology(typology: Typology) -> TypologySchema:
    return TypologySchema(
        id=typology.code,
        name=typology.name,
        area=typology.area,
        area_note=typology.area_note,
        bedrooms=typology.bedrooms,
        bathrooms=typology.bathrooms,
        plans=[_plan(p) for p in typology.plans],
        rooms=[_room(r) for r in typology.rooms],
    )


def _plan(plan: Plan) -> PlanSchema:
    return PlanSchema(label=plan.label, img=plan.image_path, crop=list(plan.crop))


def _room(room: Room) -> RoomSchema:
    return RoomSchema(
        id=room.code,
        name=room.name,
        kind=room.kind.value if room.kind else None,
        level=room.level,
        default_use=room.default_use,
        w=room.width,
        l=room.length,
        area=room.area,
        renders=[_render(r) for r in room.renders] or None,
    )


def _render(render: Render) -> RenderSchema:
    return RenderSchema(
        id=render.id,
        name=render.name,
        status=render.status.value,
        img=render.image_path,
        error=render.error,
        visible=render.client_visible,
        outdated=render.outdated or None,
    )


def _use(use: RoomUse) -> UseSchema:
    return UseSchema(id=use.code, name=use.name, desc=use.description, scene=use.scene)


def _palette(palette: Palette) -> PaletteSchema:
    return PaletteSchema(
        id=palette.code, name=palette.name, desc=palette.description, p=palette.colors
    )
