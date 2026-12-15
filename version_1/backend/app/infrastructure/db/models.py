"""Modelos ORM: catálogo (reemplaza a ``js/data.js`` del mockup), usuarios y bitácora."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.enums import AuditAction, ChatRole, RenderStatus, RoomKind, SceneStatus
from app.infrastructure.db.base import Base

ROOM_KIND_VALUES = ", ".join(f"'{kind.value}'" for kind in RoomKind)
ROOM_KIND_CHECK = f"kind IN ({ROOM_KIND_VALUES})"
RENDER_STATUS_VALUES = ", ".join(f"'{status.value}'" for status in RenderStatus)
RENDER_STATUS_CHECK = f"status IN ({RENDER_STATUS_VALUES})"
RENDER_ERROR_LENGTH = 300
CHAT_ROLE_VALUES = ", ".join(f"'{role.value}'" for role in ChatRole)
CHAT_ROLE_CHECK = f"role IN ({CHAT_ROLE_VALUES})"
SCENE_STATUS_VALUES = ", ".join(f"'{status.value}'" for status in SceneStatus)
SCENE_STATUS_CHECK = f"status IN ({SCENE_STATUS_VALUES})"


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
    brand_accent_color: Mapped[str | None] = mapped_column(String(7))
    brand_font: Mapped[str | None] = mapped_column(String(60))
    logo_path: Mapped[str | None] = mapped_column(String(200))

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
    sales_phone: Mapped[str | None] = mapped_column(String(15))
    sales_whatsapp: Mapped[str | None] = mapped_column(String(15))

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
    renders: Mapped[list["RenderModel"]] = relationship(
        back_populates="room",
        order_by="RenderModel.id",
        cascade="all, delete-orphan",
    )
    scene: Mapped["RoomSceneModel | None"] = relationship(
        back_populates="room", cascade="all, delete-orphan"
    )


class RenderModel(TimestampMixin, Base):
    """Imagen realista de un ambiente; un ambiente puede tener varias (opciones de diseño)."""

    __tablename__ = "room_renders"
    __table_args__ = (CheckConstraint(RENDER_STATUS_CHECK, name="status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(10))
    in_options: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    client_visible: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    outdated: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    prompt: Mapped[str | None] = mapped_column(Text)
    image_path: Mapped[str | None] = mapped_column(String(300))
    model: Mapped[str | None] = mapped_column(String(80))
    error: Mapped[str | None] = mapped_column(String(RENDER_ERROR_LENGTH))
    review_score: Mapped[int | None]  # 0-100 según la revisión de Claude; None si no se revisó
    review_issues: Mapped[list[str] | None] = mapped_column(JSON)  # contradicciones restantes
    image_attempts: Mapped[int] = mapped_column(default=1, server_default="1")

    room: Mapped[RoomModel] = relationship(back_populates="renders")


class RoomSceneModel(TimestampMixin, Base):
    """Escena de un ambiente: contorno y cámara sobre su planta (normalizados) y su ficha."""

    __tablename__ = "room_scenes"
    __table_args__ = (CheckConstraint(SCENE_STATUS_CHECK, name="status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"), unique=True)
    outline_json: Mapped[list[dict[str, float]]] = mapped_column(JSON)
    camera_x: Mapped[float]
    camera_y: Mapped[float]
    camera_angle: Mapped[float]
    brief_json: Mapped[dict[str, str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(10))
    validated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    room: Mapped[RoomModel] = relationship(back_populates="scene")


class ChatMessageModel(Base):
    """Mensaje del chat del asistente de un ambiente (solo se agregan filas)."""

    __tablename__ = "room_chat_messages"
    __table_args__ = (CheckConstraint(CHAT_ROLE_CHECK, name="role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    role: Mapped[str] = mapped_column(String(10))
    text: Mapped[str] = mapped_column(Text)
    render_id: Mapped[int | None] = mapped_column(
        ForeignKey("room_renders.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    render: Mapped[RenderModel | None] = relationship()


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


class RoleModel(TimestampMixin, Base):
    """Rol de un usuario: ``real_estate_agent`` y ``admin`` (se cargan en las migraciones)."""

    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(200))


class UserModel(TimestampMixin, Base):
    """Usuario que inicia sesión (agente inmobiliario de una inmobiliaria)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    agency_id: Mapped[int] = mapped_column(
        ForeignKey("real_estate_agencies.id", ondelete="RESTRICT")
    )
    username: Mapped[str] = mapped_column(String(40), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(15))
    is_active: Mapped[bool] = mapped_column(default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    roles: Mapped[list[RoleModel]] = relationship(secondary="user_roles", order_by="RoleModel.id")
    agency: Mapped[RealEstateAgencyModel] = relationship()


class UserRoleModel(Base):
    """Un rol de un usuario. Un usuario puede tener varios roles."""

    __tablename__ = "user_roles"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), primary_key=True
    )


class UserSessionModel(Base):
    """Sesión de un usuario. Guarda el hash del token de la cookie, nunca el token."""

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_masked: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(300))


class AuditLogModel(Base):
    """Bitácora de cambios: quién hizo qué y en qué sesión. Solo se agregan filas."""

    __tablename__ = "audit_log"
    __table_args__ = (
        CheckConstraint(
            "action IN ({})".format(", ".join(f"'{action.value}'" for action in AuditAction)),
            name="action",
        ),
        Index("ix_audit_log_user_id_created_at", "user_id", "created_at"),
        Index("ix_audit_log_session_id", "session_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_sessions.id", ondelete="RESTRICT")
    )
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str | None] = mapped_column(String(60))
    entity_id: Mapped[str | None] = mapped_column(String(60))
    detail_json: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
