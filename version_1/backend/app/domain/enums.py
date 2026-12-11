"""Enumeraciones del dominio."""

from enum import StrEnum


class RoomKind(StrEnum):
    """Tipo de ambiente visualizable; define los usos disponibles.

    Los ambientes sin tipo solo se listan en la pantalla de planos.
    """

    SOCIAL = "social"
    COCINA = "cocina"
    PRINCIPAL = "principal"
    SECUNDARIO = "secundario"
    BANO = "bano"
    TERRAZA = "terraza"
    ESTAR = "estar"


class RenderStatus(StrEnum):
    """Estado de la imagen realista de un ambiente."""

    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


class SceneStatus(StrEnum):
    """Estado de la ficha de un ambiente: borrador o validada por un administrador."""

    DRAFT = "draft"
    VALIDATED = "validated"


class ChatRole(StrEnum):
    """Quién escribe un mensaje del chat de un ambiente."""

    AGENT = "agent"
    ASSISTANT = "assistant"


class RoleCode(StrEnum):
    """Rol de un usuario del sistema; un usuario puede tener varios (agente y admin)."""

    REAL_ESTATE_AGENT = "real_estate_agent"
    ADMIN = "admin"


class AuditAction(StrEnum):
    """Acción registrada en la bitácora ``audit_log`` (solo se agregan filas)."""

    LOGIN = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "login_failed"
    TYPOLOGY_CREATED = "typology_created"
    RENDER_REQUESTED = "render_requested"
    RENDER_ADDED = "render_added"
    PROJECT_UPDATED = "project_updated"
    AGENCY_UPDATED = "agency_updated"
    LOGO_CHANGED = "logo_changed"
    RENDER_VISIBILITY_CHANGED = "render_visibility_changed"
    ROOM_SCENE_SAVED = "room_scene_saved"
