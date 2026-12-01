"""Carga del catálogo inicial en la base de datos.

Recibe el catálogo con la **misma forma** que tiene ``js/data.js`` en el mockup
(``PROJECT``, ``TYPOLOGIES``, ``USES`` y ``PALETTES``) más la clave ``AGENCY`` con los datos
de la inmobiliaria (campos de ``RealEstateAgencyModel``, en inglés).
"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.infrastructure.db.models import (
    PaletteModel,
    ProjectModel,
    RealEstateAgencyModel,
    RoomModel,
    RoomUseModel,
    TypologyModel,
    TypologyPlanModel,
)

FIRST_LEVEL = 1
AGENCY_FIELDS = (
    "name",
    "legal_name",
    "tax_id",
    "website_url",
    "contact_email",
    "contact_phone",
    "address",
    "brand_primary_color",
    "brand_secondary_color",
    "brand_accent_color",
    "brand_font",
)


@dataclass(frozen=True, slots=True)
class SeedSummary:
    """Cantidad de filas cargadas por el seed."""

    typologies: int
    rooms: int
    palettes: int
    room_uses: int


class CatalogSeeder:
    """Reemplaza el catálogo almacenado por el contenido recibido (operación repetible)."""

    def __init__(self, session: Session) -> None:
        """Crea el cargador.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def seed(self, document: dict[str, Any]) -> SeedSummary:
        """Carga el catálogo, reemplazando el que hubiera.

        Args:
            document: diccionario con las claves ``AGENCY``, ``PROJECT``, ``TYPOLOGIES``,
                ``USES`` y ``PALETTES`` (estas cuatro últimas con la forma de ``js/data.js``).

        Returns:
            Cuántas tipologías, ambientes, paletas y usos se cargaron.

        Raises:
            KeyError: si falta alguna de las claves del documento o de sus elementos.
        """
        self._clear()
        agency = self._upsert_agency(document["AGENCY"])
        project = self._build_project(agency, document["PROJECT"], document["TYPOLOGIES"])
        palettes = self._build_palettes(document["PALETTES"])
        uses = self._build_uses(document["USES"])
        self._session.add(project)
        self._session.add_all(palettes)
        self._session.add_all(uses)
        self._session.flush()
        return SeedSummary(
            typologies=len(project.typologies),
            rooms=sum(len(t.rooms) for t in project.typologies),
            palettes=len(palettes),
            room_uses=len(uses),
        )

    def _upsert_agency(self, data: dict[str, Any]) -> RealEstateAgencyModel:
        """Crea la inmobiliaria o actualiza la que ya tiene ese ``slug``.

        No se borra al reemplazar el catálogo: otras tablas pueden depender de ella.
        """
        agency = self._session.scalar(
            select(RealEstateAgencyModel).where(RealEstateAgencyModel.slug == data["slug"])
        )
        if agency is None:
            agency = RealEstateAgencyModel(slug=data["slug"], name=data["name"])
            self._session.add(agency)
        for field in AGENCY_FIELDS:
            setattr(agency, field, data.get(field))
        return agency

    def _clear(self) -> None:
        """Borra el catálogo actual (los hijos de cada proyecto caen en cascada)."""
        for model in (RoomUseModel, PaletteModel, ProjectModel):
            self._session.execute(delete(model))
        self._session.expire_all()

    @staticmethod
    def _build_project(
        agency: RealEstateAgencyModel, data: dict[str, Any], typologies: list[dict[str, Any]]
    ) -> ProjectModel:
        info = data["info"]
        return ProjectModel(
            slug=data["id"],
            name=data["name"],
            address=data["address"],
            agency=agency,
            status=info["status"],
            floors=info["floors"],
            bedrooms_label=info["bedrooms"],
            from_area=info["fromArea"],
            from_price_pen=info["fromPrice"],
            sales_hours=info["hours"],
            financing=info["financing"],
            amenities_json=info["amenities"],
            public_url=data["publicUrl"],
            registration_required=data["registro"]["obligatorio"],
            typologies=[
                CatalogSeeder._build_typology(item, order) for order, item in enumerate(typologies)
            ],
        )

    @staticmethod
    def _build_typology(data: dict[str, Any], order: int) -> TypologyModel:
        return TypologyModel(
            code=data["id"],
            name=data["name"],
            area=data["area"],
            bedrooms=data["bedrooms"],
            bathrooms=data["bathrooms"],
            area_note=data.get("areaNote"),
            sort_order=order,
            plans=[
                TypologyPlanModel(
                    level=level,
                    label=plan["label"],
                    image_path=plan["img"],
                    crop_x=plan["crop"][0],
                    crop_y=plan["crop"][1],
                    crop_w=plan["crop"][2],
                    crop_h=plan["crop"][3],
                )
                for level, plan in enumerate(data["plans"], start=FIRST_LEVEL)
            ],
            rooms=[
                RoomModel(
                    code=room["id"],
                    name=room["name"],
                    kind=room.get("kind"),
                    level=room.get("level"),
                    default_use=room.get("defaultUse"),
                    width=room["w"],
                    length=room["l"],
                    area=room["area"],
                    sort_order=position,
                )
                for position, room in enumerate(data["rooms"])
            ],
        )

    @staticmethod
    def _build_palettes(items: list[dict[str, Any]]) -> list[PaletteModel]:
        return [
            PaletteModel(
                code=item["id"],
                name=item["name"],
                description=item["desc"],
                colors_json=item["p"],
                sort_order=order,
            )
            for order, item in enumerate(items)
        ]

    @staticmethod
    def _build_uses(uses_by_kind: dict[str, list[dict[str, Any]]]) -> list[RoomUseModel]:
        flat = [(kind, use) for kind, uses in uses_by_kind.items() for use in uses]
        return [
            RoomUseModel(
                kind=kind,
                code=use["id"],
                name=use["name"],
                description=use["desc"],
                scene=use["scene"],
                sort_order=order,
            )
            for order, (kind, use) in enumerate(flat)
        ]
