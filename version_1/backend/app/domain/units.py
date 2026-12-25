"""Departamentos de un proyecto y su resumen por piso y tipología."""

from dataclasses import dataclass

from app.domain.enums import UnitDataStatus


@dataclass(frozen=True, slots=True)
class UnitRow:
    """Una fila ya validada del archivo de departamentos.

    Attributes:
        code: código del departamento (por ejemplo, ``101``).
        typology_name: nombre de su tipología, tal como lo escribió el administrador.
        floor: piso.
        price_pen: precio referencial en soles; ``None`` si no se indicó.
        area_m2: área del departamento.
        data_status: si el dato es provisional u oficial.
        levels: niveles de la tipología (1 o 2) si el archivo lo indica.
    """

    code: str
    typology_name: str
    floor: int
    price_pen: int | None
    area_m2: float
    data_status: UnitDataStatus
    levels: int | None = None


@dataclass(frozen=True, slots=True)
class Unit:
    """Un departamento guardado, con los datos de su tipología."""

    code: str
    typology_code: str
    typology_name: str
    floor: int
    price_pen: int | None
    area_m2: float
    data_status: UnitDataStatus


@dataclass(frozen=True, slots=True)
class TypologyInfo:
    """Una tipología del proyecto tal como está guardada.

    Attributes:
        code: código estable de la tipología.
        name: nombre.
        levels: niveles del departamento (1 o 2).
        has_plan: si ya tiene el plano cargado; si no, está pendiente de plano.
    """

    code: str
    name: str
    levels: int
    has_plan: bool


@dataclass(frozen=True, slots=True)
class UnitsOverview:
    """Los departamentos de un proyecto y sus tipologías, en el orden en que se muestran."""

    units: tuple[Unit, ...]
    typologies: tuple[TypologyInfo, ...]
