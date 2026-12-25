"""Repositorio SQL del catálogo."""

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.domain.catalog import (
    Agency,
    Catalog,
    Palette,
    Plan,
    Project,
    Render,
    Room,
    RoomUse,
    Typology,
)
from app.domain.enums import RenderStatus, RoomKind
from app.infrastructure.db.models import (
    PaletteModel,
    ProjectModel,
    RealEstateAgencyModel,
    RenderModel,
    RoomModel,
    RoomUseModel,
    TypologyModel,
)


class SqlCatalogRepository:
    """Lee el catálogo desde la base de datos y lo entrega como entidades de dominio."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy con la que se consulta.
        """
        self._session = session

    def get_catalog(self) -> Catalog | None:
        """Devuelve el catálogo del primer proyecto registrado.

        Returns:
            El catálogo, o ``None`` si no hay ningún proyecto cargado.
        """
        project = self._session.scalars(
            select(ProjectModel)
            .order_by(ProjectModel.id)
            .options(
                joinedload(ProjectModel.agency),
                selectinload(ProjectModel.typologies).selectinload(TypologyModel.plans),
                selectinload(ProjectModel.typologies)
                .selectinload(TypologyModel.rooms)
                .selectinload(RoomModel.renders),
            )
        ).first()
        if project is None:
            return None
        return Catalog(
            project=to_project(project),
            typologies=tuple(_to_typology(model) for model in project.typologies if model.plans),
            uses=self._load_uses(),
            palettes=self._load_palettes(),
        )

    def _load_uses(self) -> dict[RoomKind, tuple[RoomUse, ...]]:
        """Agrupa los usos por tipo de ambiente, conservando su orden."""
        grouped: dict[RoomKind, list[RoomUse]] = {}
        for model in self._session.scalars(select(RoomUseModel).order_by(RoomUseModel.sort_order)):
            grouped.setdefault(RoomKind(model.kind), []).append(_to_use(model))
        return {kind: tuple(uses) for kind, uses in grouped.items()}

    def _load_palettes(self) -> tuple[Palette, ...]:
        """Devuelve las paletas en su orden de presentación."""
        models = self._session.scalars(select(PaletteModel).order_by(PaletteModel.sort_order))
        return tuple(Palette(m.code, m.name, m.description, dict(m.colors_json)) for m in models)


def to_project(model: ProjectModel) -> Project:
    """Convierte un modelo ORM de proyecto en la entidad de dominio."""
    return Project(
        slug=model.slug,
        name=model.name,
        address=model.address,
        agency=to_agency(model.agency),
        status=model.status,
        floors=model.floors,
        bedrooms_label=model.bedrooms_label,
        from_area=model.from_area,
        from_price_pen=model.from_price_pen,
        sales_hours=model.sales_hours,
        financing=model.financing,
        amenities=tuple(model.amenities_json),
        public_url=model.public_url,
        registration_required=model.registration_required,
        sales_phone=model.sales_phone,
        sales_whatsapp=model.sales_whatsapp,
    )


def to_agency(model: RealEstateAgencyModel) -> Agency:
    """Convierte un modelo ORM de inmobiliaria en la entidad de dominio."""
    return Agency(
        slug=model.slug,
        name=model.name,
        legal_name=model.legal_name,
        tax_id=model.tax_id,
        website_url=model.website_url,
        contact_email=model.contact_email,
        contact_phone=model.contact_phone,
        address=model.address,
        brand_primary_color=model.brand_primary_color,
        brand_secondary_color=model.brand_secondary_color,
        brand_accent_color=model.brand_accent_color,
        brand_font=model.brand_font,
        logo_path=model.logo_path,
    )


def _to_typology(model: TypologyModel) -> Typology:
    return Typology(
        code=model.code,
        name=model.name,
        area=model.area,
        bedrooms=model.bedrooms,
        bathrooms=model.bathrooms,
        area_note=model.area_note,
        plans=tuple(
            Plan(p.label, p.image_path, (p.crop_x, p.crop_y, p.crop_w, p.crop_h))
            for p in model.plans
        ),
        rooms=tuple(_to_room(room) for room in model.rooms),
    )


def _to_room(model: RoomModel) -> Room:
    return Room(
        code=model.code,
        name=model.name,
        kind=RoomKind(model.kind) if model.kind else None,
        level=model.level,
        default_use=model.default_use,
        width=model.width,
        length=model.length,
        area=model.area,
        renders=tuple(_to_render(render) for render in model.renders if render.in_options),
    )


def _to_render(model: RenderModel) -> Render:
    return Render(
        id=model.id,
        name=model.name,
        status=RenderStatus(model.status),
        image_path=model.image_path,
        error=model.error,
        client_visible=model.client_visible,
        outdated=model.outdated,
    )


def _to_use(model: RoomUseModel) -> RoomUse:
    return RoomUse(model.code, model.name, model.description, model.scene)
