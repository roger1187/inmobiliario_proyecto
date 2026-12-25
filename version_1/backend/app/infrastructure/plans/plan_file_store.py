"""Convierte el plano de una tipología (PDF, JPG o PNG) en imágenes PNG y las guarda en disco."""

import hashlib
import io
from collections import deque
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageFilter, UnidentifiedImageError

from app.config import PLANS_URL_PATH
from app.domain.catalog import MAX_LEVELS, Plan
from app.domain.errors import InvalidTypologyInput

PDF_MAGIC = b"%PDF-"
IMAGE_FORMATS = frozenset({"JPEG", "PNG"})
RENDER_SCALE = 2.0
MAX_SIDE_PX = 2400
CROP_PADDING_PX = 12
DIGEST_LENGTH = 8  # el nombre del archivo lleva parte del hash del contenido
INK_THRESHOLD = 8  # diferencia mínima con el blanco para contar como dibujo
GRID_CELLS = 200  # el dibujo se busca en una cuadrícula de este tamaño (lado mayor)
NEIGHBORS = ((1, 0), (-1, 0), (0, 1), (0, -1))
WHITE = (255, 255, 255)
SINGLE_PAGE = 1
SINGLE_LEVEL_LABEL = "Planta única"
LEVEL_LABEL = "Nivel {level}"
PLAN_FORMAT_ERROR = "El plano debe ser un PDF, una imagen JPG o una imagen PNG legible."


class PlanFileStore:
    """Guarda el plano (cada página del PDF o la imagen) y calcula el recorte de la planta."""

    def __init__(self, plans_dir: Path) -> None:
        """Crea el almacén.

        Args:
            plans_dir: carpeta donde se escriben las imágenes (se crea si no existe).
        """
        self._dir = plans_dir

    def save_plan(self, code: str, content: bytes) -> tuple[Plan, ...]:
        """Convierte el plano en la planta de uno o más niveles y la guarda.

        Args:
            code: código de la tipología, para nombrar los archivos.
            content: contenido del archivo: un PDF (cada página es un nivel) o una imagen
                JPG o PNG (un solo nivel).

        Returns:
            Una planta por página, en orden de nivel; el recorte deja solo el dibujo. Cada carga
            guarda archivos con nombre distinto (lleva parte del hash del contenido), para que el
            navegador no muestre un plano anterior guardado en caché.

        Raises:
            InvalidTypologyInput: si no es un PDF ni una imagen legible, tiene demasiadas
                páginas o está en blanco.
        """
        pages = _load_pages(content)
        crops = [_content_crop(page) for page in pages]
        digest = hashlib.sha256(content).hexdigest()[:DIGEST_LENGTH]
        self._dir.mkdir(parents=True, exist_ok=True)
        plans: list[Plan] = []
        for level, (page, crop) in enumerate(zip(pages, crops, strict=True), start=1):
            file_name = (
                f"{code}-n{level}-{digest}.png"  # nombre nuevo en cada carga: evita la caché
            )
            page.save(self._dir / file_name, format="PNG")
            label = (
                SINGLE_LEVEL_LABEL if len(pages) == SINGLE_PAGE else LEVEL_LABEL.format(level=level)
            )
            plans.append(Plan(label, f"{PLANS_URL_PATH}/{file_name}", crop))
        return tuple(plans)

    def discard(self, plans: tuple[Plan, ...]) -> None:
        """Borra las imágenes de unas plantas.

        Args:
            plans: plantas cuyas imágenes se borran.
        """
        for plan in plans:
            (self._dir / Path(plan.image_path).name).unlink(missing_ok=True)


def _load_pages(content: bytes) -> list[Image.Image]:
    if content.startswith(PDF_MAGIC):
        return _render_pages(content)
    return [_load_image(content)]


def _load_image(content: bytes) -> Image.Image:
    try:
        image = Image.open(io.BytesIO(content))
        if image.format not in IMAGE_FORMATS:
            raise InvalidTypologyInput(PLAN_FORMAT_ERROR)
        image.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX))
        return image.convert("RGB")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
        raise InvalidTypologyInput(PLAN_FORMAT_ERROR) from None


def _render_pages(pdf: bytes) -> list[Image.Image]:
    try:
        document = pdfium.PdfDocument(pdf)
        if not 1 <= len(document) <= MAX_LEVELS:
            raise InvalidTypologyInput(f"El PDF debe tener entre 1 y {MAX_LEVELS} páginas.")
        return [_render_page(document[index]) for index in range(len(document))]
    except pdfium.PdfiumError:
        raise InvalidTypologyInput("No se pudo leer el PDF del plano.") from None


def _render_page(page: pdfium.PdfPage) -> Image.Image:
    width, height = page.get_size()
    scale = min(RENDER_SCALE, MAX_SIDE_PX / max(width, height))
    image: Image.Image = page.render(scale=scale).to_pil().convert("RGB")
    return image


def _content_crop(image: Image.Image) -> tuple[int, int, int, int]:
    """Rectángulo (x, y, ancho, alto) del plano: el bloque de dibujo más grande de la página.

    Una página puede traer, además del plano, una banda de título o una nota al pie; quedan
    fuera porque son bloques más chicos separados por espacio en blanco.
    """
    mask = _ink_mask(image)
    if mask.getbbox() is None:
        raise InvalidTypologyInput("El plano está en blanco.")
    box = _largest_block(mask)
    left = max(box[0] - CROP_PADDING_PX, 0)
    top = max(box[1] - CROP_PADDING_PX, 0)
    right = min(box[2] + CROP_PADDING_PX, image.width)
    bottom = min(box[3] + CROP_PADDING_PX, image.height)
    return left, top, right - left, bottom - top


def _ink_mask(image: Image.Image) -> Image.Image:
    """Imagen en blanco y negro: blanco (255) donde hay dibujo y negro donde la página es blanca."""
    difference = ImageChops.difference(image, Image.new("RGB", image.size, WHITE))
    return difference.convert("L").point(lambda value: 255 if value > INK_THRESHOLD else 0)


def _largest_block(mask: Image.Image) -> tuple[int, int, int, int]:
    """Caja (izquierda, arriba, derecha, abajo) del bloque conectado de dibujo más grande."""
    cell = max(1, max(mask.size) // GRID_CELLS)
    columns, rows = -(-mask.width // cell), -(-mask.height // cell)
    grid = mask.resize((columns, rows), Image.Resampling.BOX).point(lambda v: 255 if v else 0)
    cells = grid.filter(ImageFilter.MaxFilter(3)).tobytes()  # une huecos de una celda
    seen = bytearray(len(cells))
    best: list[int] = []
    for start in range(len(cells)):
        if cells[start] and not seen[start]:
            block = _flood(cells, seen, start, columns)
            if len(block) > len(best):
                best = block
    xs = [index % columns for index in best]
    ys = [index // columns for index in best]
    rough = (
        min(xs) * cell,
        min(ys) * cell,
        min((max(xs) + 1) * cell, mask.width),
        min((max(ys) + 1) * cell, mask.height),
    )
    exact = mask.crop(rough).getbbox()  # ajusta al borde real del dibujo
    assert exact is not None  # el bloque salió de celdas con dibujo
    return rough[0] + exact[0], rough[1] + exact[1], rough[0] + exact[2], rough[1] + exact[3]


def _flood(cells: bytes, seen: bytearray, start: int, columns: int) -> list[int]:
    """Celdas conectadas con ``start`` (arriba, abajo, izquierda y derecha)."""
    rows = len(cells) // columns
    block: list[int] = []
    pending = deque([start])
    seen[start] = 1
    while pending:
        index = pending.popleft()
        block.append(index)
        x, y = index % columns, index // columns
        for dx, dy in NEIGHBORS:
            nx, ny = x + dx, y + dy
            neighbor = ny * columns + nx
            if 0 <= nx < columns and 0 <= ny < rows and cells[neighbor] and not seen[neighbor]:
                seen[neighbor] = 1
                pending.append(neighbor)
    return block
