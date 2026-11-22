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
