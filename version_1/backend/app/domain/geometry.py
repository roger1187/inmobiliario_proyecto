"""Geometría de una escena: puntos del plano, cámara y ubicación de un ambiente.

Las coordenadas van normalizadas entre 0 y 1 sobre el recorte de la planta: ``x`` crece hacia la
derecha y ``y`` hacia abajo. Así no dependen de la resolución del plano.
"""

from dataclasses import dataclass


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
class RoomLayout:
    """Dónde está un ambiente en la planta y desde dónde se lo fotografía (sin ficha todavía).

    Attributes:
        outline: esquinas del contorno del ambiente, en orden.
        camera: posición y dirección de la cámara.
    """

    outline: tuple[Point, ...]
    camera: Camera
