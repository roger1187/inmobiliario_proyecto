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


class UnitDataStatus(StrEnum):
    """Qué tan confiable es el dato de un departamento (precio, área, disponibilidad)."""

    PROVISIONAL = "provisional"
    OFFICIAL = "oficial"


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
    USER_CREATED = "user_created"
    USER_UPDATED = "user_updated"
    UNITS_IMPORTED = "units_imported"
    CLIENT_VIEWED = "client_viewed"
    CLIENT_STAGE_CHANGED = "client_stage_changed"
    CLIENT_CONTACTED = "client_contacted"


class UnitStatus(StrEnum):
    """Situación comercial de un departamento."""

    AVAILABLE = "disponible"
    RESERVED = "reservado"
    SOLD = "vendido"


class ClientStage(StrEnum):
    """Etapa de un cliente en el seguimiento comercial."""

    NEW = "nuevo"
    CONTACTED = "contactado"
    INTERESTED = "interesado"
    VISIT_SCHEDULED = "visita_agendada"
    NEGOTIATION = "negociacion"
    WON = "ganado"
    LOST = "perdido"


class LostReason(StrEnum):
    """Motivo por el que se cerró un cliente como perdido."""

    PRICE = "precio"
    LOCATION = "ubicacion"
    TIMING = "tiempo"
    OTHER = "otro"


class RegistrationChannel(StrEnum):
    """Quién registró al cliente: él mismo en el formulario público o un asesor."""

    WEB = "web"
    AGENT = "agent"


class AcquisitionMedium(StrEnum):
    """Cómo se enteró el cliente del proyecto."""

    SOCIAL = "redes"
    WEBSITE = "web"
    REFERRAL = "referido"
    WALK_IN = "visita"
    OTHER = "otro"


class AgeRange(StrEnum):
    """Rango de edad declarado por el cliente."""

    FROM_18 = "18-24"
    FROM_25 = "25-34"
    FROM_35 = "35-44"
    FROM_45 = "45-54"
    FROM_55 = "55+"


class Gender(StrEnum):
    """Género declarado por el cliente (no se usa para priorizar)."""

    FEMALE = "F"
    MALE = "M"
    OTHER = "O"
    UNDISCLOSED = "N"


class DeviceType(StrEnum):
    """Tipo de dispositivo desde el que el cliente entró al portal."""

    MOBILE = "mobile"
    DESKTOP = "desktop"
    TABLET = "tablet"


class ContactChannel(StrEnum):
    """Canal por el que un asesor contacta a un cliente."""

    WHATSAPP = "whatsapp"
    CALL = "llamada"
    EMAIL = "correo"
    IN_PERSON = "presencial"


class ContactDirection(StrEnum):
    """Quién inició el contacto: el equipo o el cliente."""

    OUTBOUND = "saliente"
    INBOUND = "entrante"


class ContactOutcome(StrEnum):
    """Resultado de un contacto con el cliente."""

    NO_ANSWER = "sin_respuesta"
    ANSWERED = "respondio"
    INTERESTED = "interesado"
    NOT_INTERESTED = "no_interesado"
    RESCHEDULE = "reprogramar"


class SalesRoomVisitStatus(StrEnum):
    """Estado de una visita a la sala de ventas."""

    SCHEDULED = "agendada"
    ATTENDED = "asistio"
    NO_SHOW = "no_asistio"
    CANCELLED = "cancelada"
    RESCHEDULED = "reprogramada"


class TaskOrigin(StrEnum):
    """Quién creó una tarea de seguimiento: un asesor o el sistema."""

    MANUAL = "manual"
    SYSTEM = "sistema"


class ScoreBand(StrEnum):
    """Rango del puntaje de prioridad de un cliente."""

    HOT = "caliente"
    WARM = "tibio"
    COLD = "frio"


class InsightTrigger(StrEnum):
    """Cómo se inició una corrida del agente de insights."""

    MANUAL = "manual"
    SCHEDULED = "programada"


class InsightRunStatus(StrEnum):
    """Estado de una corrida del agente de insights."""

    RUNNING = "en_curso"
    DONE = "lista"
    FAILED = "fallida"


class InsightCategory(StrEnum):
    """Tema de un hallazgo del agente."""

    DEMAND = "demanda"
    CHANNEL = "canal"
    FUNNEL = "embudo"
    FOLLOW_UP = "seguimiento"
    OPPORTUNITY = "oportunidad"
    SCHEDULE = "horario"
    DATA_QUALITY = "calidad_datos"


class InsightSeverity(StrEnum):
    """Prioridad de un hallazgo."""

    HIGH = "alta"
    MEDIUM = "media"
    OPPORTUNITY = "oportunidad"
    INFO = "info"


class InsightConfidence(StrEnum):
    """Confianza del agente en un hallazgo."""

    HIGH = "alta"
    MEDIUM = "media"
    LOW = "baja"


class InsightFeedbackValue(StrEnum):
    """Opinión de un usuario sobre un hallazgo."""

    USEFUL = "util"
    DISMISSED = "descartado"
