"""Modelos ORM: catálogo (reemplaza a ``js/data.js`` del mockup), usuarios y bitácora."""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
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

from app.domain.enums import (
    AcquisitionMedium,
    AgeRange,
    AuditAction,
    ChatRole,
    ClientStage,
    ContactChannel,
    ContactDirection,
    ContactOutcome,
    DeviceType,
    Gender,
    InsightCategory,
    InsightConfidence,
    InsightFeedbackValue,
    InsightRunStatus,
    InsightSeverity,
    InsightTrigger,
    LostReason,
    RegistrationChannel,
    RenderStatus,
    RoomKind,
    SalesRoomVisitStatus,
    SceneStatus,
    ScoreBand,
    TaskOrigin,
    UnitStatus,
)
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
UNIT_STATUS_VALUES = ", ".join(f"'{item.value}'" for item in UnitStatus)
UNIT_STATUS_CHECK = f"status IN ({UNIT_STATUS_VALUES})"
CLIENT_STAGE_VALUES = ", ".join(f"'{item.value}'" for item in ClientStage)
CLIENT_STAGE_CHECK = f"stage IN ({CLIENT_STAGE_VALUES})"
LOST_REASON_VALUES = ", ".join(f"'{item.value}'" for item in LostReason)
LOST_REASON_CHECK = f"lost_reason IN ({LOST_REASON_VALUES})"
REGISTRATION_CHANNEL_VALUES = ", ".join(f"'{item.value}'" for item in RegistrationChannel)
REGISTRATION_CHANNEL_CHECK = f"registration_channel IN ({REGISTRATION_CHANNEL_VALUES})"
ACQUISITION_MEDIUM_VALUES = ", ".join(f"'{item.value}'" for item in AcquisitionMedium)
ACQUISITION_MEDIUM_CHECK = f"acquisition_medium IN ({ACQUISITION_MEDIUM_VALUES})"
AGE_RANGE_VALUES = ", ".join(f"'{item.value}'" for item in AgeRange)
AGE_RANGE_CHECK = f"age_range IN ({AGE_RANGE_VALUES})"
GENDER_VALUES = ", ".join(f"'{item.value}'" for item in Gender)
GENDER_CHECK = f"gender IN ({GENDER_VALUES})"
DEVICE_TYPE_VALUES = ", ".join(f"'{item.value}'" for item in DeviceType)
DEVICE_TYPE_CHECK = f"device_type IN ({DEVICE_TYPE_VALUES})"
CLIENT_TOKEN_LENGTH = 32
DNI_LENGTH = 8
MAX_SCORE = 100
INSIGHT_TITLE_LENGTH = 200
INSIGHT_SOURCES_LENGTH = 300
INSIGHT_ERROR_LENGTH = 300
TASK_TITLE_LENGTH = 200


def _in_check(column: str, enum: type[StrEnum]) -> str:
    """Condición CHECK de que ``column`` sea uno de los valores de ``enum``."""
    values = ", ".join(f"'{item.value}'" for item in enum)
    return f"{column} IN ({values})"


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
    levels: Mapped[int] = mapped_column(default=1, server_default="1")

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


class UnitModel(TimestampMixin, Base):
    """Departamento de un proyecto: su código, piso, tipología, precio referencial y área."""

    __tablename__ = "units"
    __table_args__ = (
        UniqueConstraint("project_id", "code"),
        CheckConstraint(UNIT_STATUS_CHECK, name="status"),
        Index("ix_units_project_id_floor", "project_id", "floor"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    typology_id: Mapped[int] = mapped_column(ForeignKey("typologies.id", ondelete="RESTRICT"))
    code: Mapped[str] = mapped_column(String(20))
    floor: Mapped[int]
    price_pen: Mapped[int | None]
    area_m2: Mapped[float]
    data_status: Mapped[str] = mapped_column(String(20), default="provisional")
    status: Mapped[str] = mapped_column(
        String(20), default=UnitStatus.AVAILABLE.value, server_default=UnitStatus.AVAILABLE.value
    )
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    typology: Mapped[TypologyModel] = relationship()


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
    first_name: Mapped[str | None] = mapped_column(String(80))
    last_name: Mapped[str | None] = mapped_column(String(80))
    email: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(15))
    dni: Mapped[str | None] = mapped_column(String(8), unique=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"))
    is_active: Mapped[bool] = mapped_column(default=True)
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    roles: Mapped[list[RoleModel]] = relationship(secondary="user_roles", order_by="RoleModel.id")
    agency: Mapped[RealEstateAgencyModel] = relationship()
    project: Mapped[ProjectModel | None] = relationship()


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


class ClientModel(TimestampMixin, Base):
    """Cliente registrado en un proyecto. La misma persona en dos proyectos son dos filas."""

    __tablename__ = "clients"
    __table_args__ = (
        UniqueConstraint("project_id", "dni"),
        CheckConstraint(CLIENT_STAGE_CHECK, name="stage"),
        CheckConstraint(f"lost_reason IS NULL OR {LOST_REASON_CHECK}", name="lost_reason"),
        CheckConstraint(REGISTRATION_CHANNEL_CHECK, name="registration_channel"),
        CheckConstraint(
            f"acquisition_medium IS NULL OR {ACQUISITION_MEDIUM_CHECK}", name="acquisition_medium"
        ),
        CheckConstraint(f"age_range IS NULL OR {AGE_RANGE_CHECK}", name="age_range"),
        CheckConstraint(f"gender IS NULL OR {GENDER_CHECK}", name="gender"),
        Index("ix_clients_project_id_stage", "project_id", "stage"),
        Index("ix_clients_assigned_user_id_stage", "assigned_user_id", "stage"),
        Index("ix_clients_project_id_created_at", "project_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="RESTRICT"))
    assigned_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    dni: Mapped[str] = mapped_column(String(DNI_LENGTH))
    first_name: Mapped[str] = mapped_column(String(80))
    last_name: Mapped[str | None] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str] = mapped_column(String(15))
    access_token: Mapped[str] = mapped_column(String(CLIENT_TOKEN_LENGTH), unique=True)
    consent_accepted: Mapped[bool] = mapped_column(default=False)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consent_text_version: Mapped[str | None] = mapped_column(String(20))
    registration_channel: Mapped[str] = mapped_column(String(10))
    acquisition_medium: Mapped[str | None] = mapped_column(String(10))
    district: Mapped[str | None] = mapped_column(String(60))
    age_range: Mapped[str | None] = mapped_column(String(5))
    gender: Mapped[str | None] = mapped_column(String(1))
    has_family: Mapped[bool | None]
    stage: Mapped[str] = mapped_column(
        String(20), default=ClientStage.NEW.value, server_default=ClientStage.NEW.value
    )
    lost_reason: Mapped[str | None] = mapped_column(String(20))
    first_visit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_contacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    anonymized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ClientVisitModel(Base):
    """Un ingreso al portal con el enlace del cliente.

    Si ``agent_user_id`` tiene valor, lo hizo ese asesor «como el cliente»: se conserva para
    mostrar lo que vio, pero **no cuenta** en los indicadores. Vacío: lo hizo el propio cliente.
    """

    __tablename__ = "client_visits"
    __table_args__ = (
        CheckConstraint(f"device_type IS NULL OR {DEVICE_TYPE_CHECK}", name="device_type"),
        Index("ix_client_visits_client_id_started_at", "client_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    device_type: Mapped[str | None] = mapped_column(String(10))
    is_first: Mapped[bool] = mapped_column(default=False)
    agent_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class ClientTypologyViewModel(Base):
    """Una tipología que el cliente recorrió, con el tiempo que estuvo en ella."""

    __tablename__ = "client_typology_views"
    __table_args__ = (
        Index("ix_client_typology_views_client_id_typology_id", "client_id", "typology_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    visit_id: Mapped[int | None] = mapped_column(
        ForeignKey("client_visits.id", ondelete="SET NULL")
    )
    typology_id: Mapped[int] = mapped_column(ForeignKey("typologies.id", ondelete="CASCADE"))
    viewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    seconds_spent: Mapped[int | None]


class ClientTypologyInterestModel(Base):
    """Tipología en la que el cliente marcó interés (una vez por cliente y tipología)."""

    __tablename__ = "client_typology_interests"
    __table_args__ = (UniqueConstraint("client_id", "typology_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    typology_id: Mapped[int] = mapped_column(ForeignKey("typologies.id", ondelete="CASCADE"))
    marked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    agent_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class ClientFavoriteModel(Base):
    """Favorita de un cliente: la opción de imagen o la paleta que guardó para un ambiente."""

    __tablename__ = "client_favorites"
    __table_args__ = (
        UniqueConstraint("client_id", "room_id"),
        CheckConstraint("render_id IS NOT NULL OR palette_id IS NOT NULL", name="option"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    typology_id: Mapped[int] = mapped_column(ForeignKey("typologies.id", ondelete="CASCADE"))
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"))
    render_id: Mapped[int | None] = mapped_column(ForeignKey("room_renders.id", ondelete="CASCADE"))
    palette_id: Mapped[int | None] = mapped_column(ForeignKey("palettes.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    agent_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class ClientContactModel(Base):
    """Contacto de un asesor con un cliente (llamada, WhatsApp, correo o presencial)."""

    __tablename__ = "client_contacts"
    __table_args__ = (
        CheckConstraint(_in_check("channel", ContactChannel), name="channel"),
        CheckConstraint(_in_check("direction", ContactDirection), name="direction"),
        CheckConstraint(
            f"outcome IS NULL OR {_in_check('outcome', ContactOutcome)}", name="outcome"
        ),
        Index("ix_client_contacts_client_id_contacted_at", "client_id", "contacted_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    channel: Mapped[str] = mapped_column(String(12))
    direction: Mapped[str] = mapped_column(String(10))
    outcome: Mapped[str | None] = mapped_column(String(15))
    summary: Mapped[str | None] = mapped_column(Text)
    contacted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ClientNoteModel(Base):
    """Nota de un asesor sobre un cliente. Solo se agregan."""

    __tablename__ = "client_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ClientStageChangeModel(Base):
    """Cambio de etapa de un cliente (``user_id`` vacío: lo sugirió el sistema). Solo se agregan."""

    __tablename__ = "client_stage_changes"
    __table_args__ = (
        CheckConstraint(
            f"from_stage IS NULL OR {_in_check('from_stage', ClientStage)}", name="from_stage"
        ),
        CheckConstraint(_in_check("to_stage", ClientStage), name="to_stage"),
        Index("ix_client_stage_changes_client_id_changed_at", "client_id", "changed_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    from_stage: Mapped[str | None] = mapped_column(String(20))
    to_stage: Mapped[str] = mapped_column(String(20))
    suggested_by_system: Mapped[bool] = mapped_column(default=False)
    reason: Mapped[str | None] = mapped_column(String(300))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SalesRoomVisitModel(TimestampMixin, Base):
    """Visita de un cliente a la sala de ventas, con el asesor que la atiende."""

    __tablename__ = "sales_room_visits"
    __table_args__ = (
        CheckConstraint(_in_check("status", SalesRoomVisitStatus), name="status"),
        Index("ix_sales_room_visits_user_id_scheduled_at", "user_id", "scheduled_at"),
        Index("ix_sales_room_visits_client_id", "client_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id", ondelete="SET NULL"))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(15),
        default=SalesRoomVisitStatus.SCHEDULED.value,
        server_default=SalesRoomVisitStatus.SCHEDULED.value,
    )
    notes: Mapped[str | None] = mapped_column(Text)


class ClientTaskModel(Base):
    """Tarea pendiente de un asesor sobre un cliente («Para hoy»)."""

    __tablename__ = "client_tasks"
    __table_args__ = (
        CheckConstraint(_in_check("origin", TaskOrigin), name="origin"),
        Index("ix_client_tasks_assigned_user_id_due_at", "assigned_user_id", "due_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    assigned_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(String(TASK_TITLE_LENGTH))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    origin: Mapped[str] = mapped_column(
        String(10), default=TaskOrigin.MANUAL.value, server_default=TaskOrigin.MANUAL.value
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ClientRoomViewModel(Base):
    """Ambiente (y opción de imagen) que el cliente miró durante un ingreso."""

    __tablename__ = "client_room_views"
    __table_args__ = (Index("ix_client_room_views_client_id_room_id", "client_id", "room_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("client_visits.id", ondelete="CASCADE"))
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"))
    render_id: Mapped[int | None] = mapped_column(
        ForeignKey("room_renders.id", ondelete="SET NULL")
    )
    seconds_spent: Mapped[int | None]
    viewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ClientScoreSnapshotModel(Base):
    """Puntaje de prioridad de un cliente en un día (uno por cliente y día)."""

    __tablename__ = "client_score_snapshots"
    __table_args__ = (
        UniqueConstraint("client_id", "score_date"),
        CheckConstraint(f"score BETWEEN 0 AND {MAX_SCORE}", name="score"),
        CheckConstraint(_in_check("band", ScoreBand), name="band"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    score_date: Mapped[date] = mapped_column(Date)
    score: Mapped[int]
    band: Mapped[str] = mapped_column(String(10))
    factors_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    rules_version: Mapped[str] = mapped_column(String(20))


class InsightRunModel(Base):
    """Corrida del agente (Claude) que analiza las cifras agregadas de un proyecto."""

    __tablename__ = "insight_runs"
    __table_args__ = (
        CheckConstraint(_in_check("trigger", InsightTrigger), name="trigger"),
        CheckConstraint(_in_check("status", InsightRunStatus), name="status"),
        Index("ix_insight_runs_project_id_started_at", "project_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    triggered_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    trigger: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(10))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    model: Mapped[str | None] = mapped_column(String(60))
    input_summary_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    error_message: Mapped[str | None] = mapped_column(String(INSIGHT_ERROR_LENGTH))


class InsightModel(Base):
    """Hallazgo escrito por el agente, con su evidencia y la acción sugerida."""

    __tablename__ = "insights"
    __table_args__ = (
        CheckConstraint(_in_check("category", InsightCategory), name="category"),
        CheckConstraint(_in_check("severity", InsightSeverity), name="severity"),
        CheckConstraint(_in_check("confidence", InsightConfidence), name="confidence"),
        Index("ix_insights_project_id_created_at", "project_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("insight_runs.id", ondelete="CASCADE"))
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    category: Mapped[str] = mapped_column(String(15))
    severity: Mapped[str] = mapped_column(String(12))
    confidence: Mapped[str] = mapped_column(String(5))
    title: Mapped[str] = mapped_column(String(INSIGHT_TITLE_LENGTH))
    finding: Mapped[str] = mapped_column(Text)
    evidence_json: Mapped[list[str]] = mapped_column(JSON)
    recommended_action: Mapped[str] = mapped_column(Text)
    data_sources: Mapped[str] = mapped_column(String(INSIGHT_SOURCES_LENGTH))
    data_ready: Mapped[bool] = mapped_column(default=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    is_new: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class InsightFeedbackModel(Base):
    """Opinión de un usuario sobre un hallazgo (útil o descartado); una por usuario."""

    __tablename__ = "insight_feedback"
    __table_args__ = (
        UniqueConstraint("insight_id", "user_id"),
        CheckConstraint(_in_check("value", InsightFeedbackValue), name="value"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    insight_id: Mapped[int] = mapped_column(ForeignKey("insights.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    value: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
