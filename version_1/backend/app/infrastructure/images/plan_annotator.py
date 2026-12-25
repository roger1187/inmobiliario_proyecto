"""Dibuja sobre la planta el contorno de un ambiente y la cámara de su escena.

Produce las dos imágenes que acompañan al prompt: la planta completa con el ambiente marcado
y una ampliación del ambiente con la cámara y su cono de visión. Las marcas van solo en
contorno (sin relleno) para no teñir los muebles del plano.
"""

import io
import math

from PIL import Image, ImageDraw

from app.domain.renders import PlanReferences
from app.domain.scenes import Point, RoomScene

MIN_LONG_SIDE_PX = 1200
OUTLINE_COLOR = (220, 0, 40)
CONE_COLOR = (255, 150, 0)
CAMERA_BORDER_COLOR = (255, 255, 255)
LINE_WIDTH_RATIO = 0.005
CAMERA_RADIUS_RATIO = 0.012
CONE_HALF_ANGLE_DEG = 35.0
CONE_LENGTH_RATIO = 0.6
ZOOM_MARGIN_RATIO = 0.08
GRID_STEPS = 10  # líneas por lado: una cada 0,1 del plano
GRID_COLOR = (0, 120, 255)
GRID_LABEL_COLOR = (0, 70, 200)
GRID_LINE_WIDTH = 1
PNG_FORMAT = "PNG"

Pixel = tuple[float, float]


def annotate_plan(plan: Image.Image, scene: RoomScene) -> PlanReferences:
    """Marca el ambiente y la cámara sobre la planta ya recortada.

    Args:
        plan: planta recortada, en RGB.
        scene: escena con el contorno y la cámara normalizados sobre ese recorte.

    Returns:
        La planta marcada y la ampliación con la cámara, en PNG.
    """
    base = _enlarged(plan)
    long_side = max(base.size)
    width = max(1, round(long_side * LINE_WIDTH_RATIO))
    outline = [_to_pixel(point, base) for point in scene.outline]
    camera = _to_pixel(scene.camera.position, base)

    marked = base.copy()
    ImageDraw.Draw(marked).line([*outline, outline[0]], fill=OUTLINE_COLOR, width=width)

    view = marked.copy()
    _draw_camera(ImageDraw.Draw(view), camera, scene.camera.angle, long_side, width)
    zoom = view.crop(_zoom_box([*outline, camera], view.size, long_side))
    return PlanReferences(marked_plan=_png(marked), camera_view=_png(zoom))


def grid_plan(plan: Image.Image) -> bytes:
    """Dibuja sobre la planta una cuadrícula rotulada con las coordenadas de 0 a 1.

    Sirve para que Claude pueda leer posiciones: cada línea lleva el valor de ``x`` (arriba) o
    de ``y`` (a la izquierda) que le corresponde.

    Args:
        plan: planta recortada, en RGB.

    Returns:
        La planta con la cuadrícula, en PNG.
    """
    image = _enlarged(plan)
    draw = ImageDraw.Draw(image)
    for step in range(GRID_STEPS + 1):
        fraction = step / GRID_STEPS
        x, y = fraction * (image.width - 1), fraction * (image.height - 1)
        draw.line([(x, 0), (x, image.height)], fill=GRID_COLOR, width=GRID_LINE_WIDTH)
        draw.line([(0, y), (image.width, y)], fill=GRID_COLOR, width=GRID_LINE_WIDTH)
        label = f"{fraction:.1f}"
        draw.text((x + 2, 2), label, fill=GRID_LABEL_COLOR)
        draw.text((2, y + 2), label, fill=GRID_LABEL_COLOR)
    return _png(image)


def _enlarged(plan: Image.Image) -> Image.Image:
    """Amplía la planta para que las puertas y ventanas se distingan."""
    factor = max(1, math.ceil(MIN_LONG_SIDE_PX / max(plan.size)))
    if factor == 1:
        return plan.copy()
    return plan.resize((plan.width * factor, plan.height * factor), Image.Resampling.LANCZOS)


def _to_pixel(point: Point, image: Image.Image) -> Pixel:
    return (point.x * image.width, point.y * image.height)


def _draw_camera(
    draw: ImageDraw.ImageDraw, camera: Pixel, angle: float, long_side: int, width: int
) -> None:
    """Dibuja el cono de visión y el punto de la cámara."""
    length = long_side * CONE_LENGTH_RATIO
    for edge in (angle - CONE_HALF_ANGLE_DEG, angle + CONE_HALF_ANGLE_DEG):
        radians = math.radians(edge)
        end = (camera[0] + length * math.sin(radians), camera[1] - length * math.cos(radians))
        draw.line([camera, end], fill=CONE_COLOR, width=width)
    radius = long_side * CAMERA_RADIUS_RATIO
    x, y = camera
    draw.ellipse(
        [x - radius, y - radius, x + radius, y + radius],
        fill=OUTLINE_COLOR,
        outline=CAMERA_BORDER_COLOR,
        width=width,
    )


def _zoom_box(
    pixels: list[Pixel], size: tuple[int, int], long_side: int
) -> tuple[int, int, int, int]:
    """Recuadro que contiene el ambiente y la cámara, con margen, dentro de la imagen."""
    margin = long_side * ZOOM_MARGIN_RATIO
    xs = [x for x, _ in pixels]
    ys = [y for _, y in pixels]
    return (
        max(0, math.floor(min(xs) - margin)),
        max(0, math.floor(min(ys) - margin)),
        min(size[0], math.ceil(max(xs) + margin)),
        min(size[1], math.ceil(max(ys) + margin)),
    )


def _png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format=PNG_FORMAT)
    return buffer.getvalue()
