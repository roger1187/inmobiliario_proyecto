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


class RoleCode(StrEnum):
    """Rol de un usuario del sistema. Hoy solo existe el agente inmobiliario."""

    REAL_ESTATE_AGENT = "real_estate_agent"


class AuditAction(StrEnum):
    """Acción registrada en la bitácora ``audit_log`` (solo se agregan filas)."""

    LOGIN = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "login_failed"
