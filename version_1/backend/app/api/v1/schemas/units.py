"""Esquemas de los departamentos de un proyecto (solo el administrador los usa)."""

from pydantic import BaseModel

from app.domain.units import UnitsOverview


class UnitSchema(BaseModel):
    """Un departamento."""

    code: str
    typology_code: str
    typology_name: str
    floor: int
    price_pen: int | None
    area_m2: float
    data_status: str


class UnitTypologySchema(BaseModel):
    """Una tipología del proyecto; sin plano cargado está pendiente."""

    code: str
    name: str
    levels: int
    has_plan: bool


class UnitsOverviewSchema(BaseModel):
    """Los departamentos de un proyecto y sus tipologías."""

    units: list[UnitSchema]
    typologies: list[UnitTypologySchema]

    @classmethod
    def from_domain(cls, overview: UnitsOverview) -> "UnitsOverviewSchema":
        """Convierte el resumen del dominio a su forma de respuesta.

        Args:
            overview: departamentos y tipologías del dominio.

        Returns:
            La respuesta lista para serializarse.
        """
        return cls(
            units=[
                UnitSchema(
                    code=u.code,
                    typology_code=u.typology_code,
                    typology_name=u.typology_name,
                    floor=u.floor,
                    price_pen=u.price_pen,
                    area_m2=u.area_m2,
                    data_status=u.data_status.value,
                )
                for u in overview.units
            ],
            typologies=[
                UnitTypologySchema(code=t.code, name=t.name, levels=t.levels, has_plan=t.has_plan)
                for t in overview.typologies
            ],
        )
