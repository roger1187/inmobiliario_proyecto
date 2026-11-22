"""Modelos ORM del catálogo (reemplazan a ``js/data.js`` del mockup)."""

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.enums import RoomKind
from app.infrastructure.db.base import Base

ROOM_KIND_VALUES = ", ".join(f"'{kind.value}'" for kind in RoomKind)
ROOM_KIND_CHECK = f"kind IN ({ROOM_KIND_VALUES})"


class TimestampMixin:
    """Agrega ``created_at`` y ``updated_at`` a una tabla."""

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class RealEstateAgencyModel(TimestampMixin, Base):
    """Inmobiliaria que comercializa uno o varios proyectos (por ejemplo, Dkasa)."""

    __tablename__ = "real_estate_agencies"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    legal_name: Mapped[str | None] = mapped_column(String(200))
    tax_id: Mapped[str | None] = mapped_column(String(20))
    website_url: Mapped[str | None] = mapped_column(String(300))
    contact_email: Mapped[str | None] = mapped_column(String(200))
    contact_phone: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(String(200))
    brand_primary_color: Mapped[str | None] = mapped_column(String(7))
    brand_secondary_color: Mapped[str | None] = mapped_column(String(7))

    projects: Mapped[list["ProjectModel"]] = relationship(back_populates="agency")


class ProjectModel(TimestampMixin, Base):
    """Proyecto inmobiliario."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    address: Mapped[str] = mapped_column(String(200))
    agency_id: Mapped[int] = mapped_column(
        ForeignKey("real_estate_agencies.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(String(60))
    floors: Mapped[int]
    bedrooms_label: Mapped[str] = mapped_column(String(30))
    from_area: Mapped[float]
    from_price_pen: Mapped[int]
    sales_hours: Mapped[str] = mapped_column(String(120))
    financing: Mapped[str] = mapped_column(String(120))
    amenities_json: Mapped[list[str]] = mapped_column(JSON)
    public_url: Mapped[str] = mapped_column(String(300))
    registration_required: Mapped[bool]

    agency: Mapped[RealEstateAgencyModel] = relationship(back_populates="projects")
    typologies: Mapped[list["TypologyModel"]] = relationship(
        back_populates="project",
        order_by="TypologyModel.sort_order",
        cascade="all, delete-orphan",
    )


class TypologyModel(TimestampMixin, Base):
    """Tipología de departamento de un proyecto."""

    __tablename__ = "typologies"
    __table_args__ = (UniqueConstraint("project_id", "code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(120))
    area: Mapped[float]
    bedrooms: Mapped[int]
    bathrooms: Mapped[int]
    area_note: Mapped[str | None] = mapped_column(String(300))
    sort_order: Mapped[int]

    project: Mapped[ProjectModel] = relationship(back_populates="typologies")
    plans: Mapped[list["TypologyPlanModel"]] = relationship(
        back_populates="typology",
        order_by="TypologyPlanModel.level",
        cascade="all, delete-orphan",
    )
    rooms: Mapped[list["RoomModel"]] = relationship(
        back_populates="typology",
        order_by="RoomModel.sort_order",
        cascade="all, delete-orphan",
    )


class TypologyPlanModel(TimestampMixin, Base):
    """Planta de una tipología: imagen y recorte que la muestra."""

    __tablename__ = "typology_plans"
    __table_args__ = (UniqueConstraint("typology_id", "level"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    typology_id: Mapped[int] = mapped_column(ForeignKey("typologies.id", ondelete="CASCADE"))
    level: Mapped[int]
    label: Mapped[str] = mapped_column(String(60))
    image_path: Mapped[str] = mapped_column(String(300))
    crop_x: Mapped[int]
    crop_y: Mapped[int]
    crop_w: Mapped[int]
    crop_h: Mapped[int]

    typology: Mapped[TypologyModel] = relationship(back_populates="plans")


class RoomModel(TimestampMixin, Base):
    """Ambiente de una tipología (medidas aproximadas, en metros)."""

    __tablename__ = "rooms"
    __table_args__ = (
        UniqueConstraint("typology_id", "code"),
        CheckConstraint(f"kind IS NULL OR {ROOM_KIND_CHECK}", name="kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    typology_id: Mapped[int] = mapped_column(ForeignKey("typologies.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str | None] = mapped_column(String(20))
    level: Mapped[int | None]
    width: Mapped[float]
    length: Mapped[float]
    area: Mapped[float]
    default_use: Mapped[str | None] = mapped_column(String(40))
    sort_order: Mapped[int]

    typology: Mapped[TypologyModel] = relationship(back_populates="rooms")


class PaletteModel(TimestampMixin, Base):
    """Paleta de color; la de menor ``sort_order`` es la estándar."""

    __tablename__ = "palettes"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(String(200))
    colors_json: Mapped[dict[str, str]] = mapped_column(JSON)
    sort_order: Mapped[int]


class RoomUseModel(TimestampMixin, Base):
    """Uso posible de un tipo de ambiente; el de menor ``sort_order`` es el estándar."""

    __tablename__ = "room_uses"
    __table_args__ = (
        UniqueConstraint("kind", "code"),
        CheckConstraint(ROOM_KIND_CHECK, name="kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(200))
    scene: Mapped[str] = mapped_column(String(40))
    sort_order: Mapped[int]
