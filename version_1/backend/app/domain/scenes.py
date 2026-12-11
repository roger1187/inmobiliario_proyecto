"""Escena de un ambiente: dónde está en el plano, desde dónde se fotografía y qué se ve.

Las coordenadas van normalizadas entre 0 y 1 sobre el recorte de la planta (``Plan.crop``):
``x`` crece hacia la derecha y ``y`` hacia abajo. Así no dependen de la resolución del plano.
"""

from dataclasses import dataclass
from datetime import datetime

from app.domain.catalog import Plan
from app.domain.enums import SceneStatus


@dataclass(frozen=True, slots=True)
class Point:
    """Punto del plano, normalizado entre 0 y 1."""

    x: float
    y: float


@dataclass(frozen=True, slots=True)
class Camera:
    """Posición de la cámara y hacia dónde mira.

    Attributes:
        position: punto del plano donde está la cámara.
        angle: dirección de la mirada en grados, en sentido horario: 0 mira hacia arriba del
            plano, 90 hacia la derecha, 180 hacia abajo y 270 hacia la izquierda.
    """

    position: Point
    angle: float


@dataclass(frozen=True, slots=True)
class RoomBrief:
    """Ficha del ambiente: lo que la cámara debe ver, escrito para el generador de imágenes.

    Attributes:
        camera: desde dónde se toma la foto y hacia qué mira.
        foreground: lo que está cerca de la cámara (puede quedar vacío).
        left_wall: lo que hay en la pared izquierda de la foto.
        right_wall: lo que hay en la pared derecha de la foto.
        background: lo que se ve al fondo.
        forbidden: lo que no existe en este ambiente y no debe aparecer (puede quedar vacío).
    """

    camera: str
    foreground: str
    left_wall: str
    right_wall: str
    background: str
    forbidden: str


@dataclass(frozen=True, slots=True)
class RoomScene:
    """Escena completa de un ambiente.

    Attributes:
        outline: esquinas del contorno del ambiente, en orden (admite formas en L).
        camera: posición y dirección de la cámara.
        brief: ficha del ambiente.
        status: borrador o validada; solo una escena validada genera imágenes.
        validated_at: cuándo se validó; ``None`` si es un borrador.
    """

    outline: tuple[Point, ...]
    camera: Camera
    brief: RoomBrief
    status: SceneStatus
    validated_at: datetime | None = None

    @property
    def is_validated(self) -> bool:
        """Indica si la escena ya puede usarse para generar imágenes."""
        return self.status is SceneStatus.VALIDATED


@dataclass(frozen=True, slots=True)
class SceneRoom:
    """Ambiente cuya escena se prepara, con lo necesario para describirlo.

    Attributes:
        room_id: identificador del ambiente.
        typology_name: nombre de la tipología.
        room_name: nombre del ambiente.
        width: ancho aproximado, en metros.
        length: largo aproximado, en metros.
        area: área aproximada, en metros cuadrados.
        plan: planta en la que se ubica el ambiente.
    """

    room_id: int
    typology_name: str
    room_name: str
    width: float
    length: float
    area: float
    plan: Plan
