"""Convierte el PDF de un plano en imágenes PNG (una por página) y las guarda en disco."""

from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageChops

from app.config import PLANS_URL_PATH
from app.domain.catalog import MAX_LEVELS, Plan
from app.domain.errors import InvalidTypologyInput

PDF_MAGIC = b"%PDF-"
RENDER_SCALE = 2.0
MAX_SIDE_PX = 2400
CROP_PADDING_PX = 12
WHITE = (255, 255, 255)
SINGLE_PAGE = 1
SINGLE_LEVEL_LABEL = "Planta única"
LEVEL_LABEL = "Nivel {level}"


class PdfPlanStore:
    """Guarda cada página del PDF como imagen y calcula el recorte que muestra la planta."""

    def __init__(self, plans_dir: Path) -> None:
        """Crea el almacén.

        Args:
            plans_dir: carpeta donde se escriben las imágenes (se crea si no existe).
        """
        self._dir = plans_dir

    def save_pdf(self, code: str, pdf: bytes) -> tuple[Plan, ...]:
        """Convierte cada página del PDF en la planta de un nivel y la guarda.

        Args:
            code: código de la tipología, para nombrar los archivos.
            pdf: contenido del PDF.

        Returns:
            Una planta por página, en orden de nivel; el recorte quita los márgenes en blanco.

        Raises:
            InvalidTypologyInput: si no es un PDF legible, tiene demasiadas páginas o está en
                blanco.
        """
        pages = _render_pages(pdf)
        crops = [_content_crop(page) for page in pages]
        self._dir.mkdir(parents=True, exist_ok=True)
        plans: list[Plan] = []
        for level, (page, crop) in enumerate(zip(pages, crops, strict=True), start=1):
            file_name = f"{code}-n{level}.png"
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


def _render_pages(pdf: bytes) -> list[Image.Image]:
    if not pdf.startswith(PDF_MAGIC):
        raise InvalidTypologyInput("El archivo del plano no es un PDF.")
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
    """Rectángulo (x, y, ancho, alto) que contiene el dibujo, sin los márgenes en blanco."""
    box = ImageChops.difference(image, Image.new("RGB", image.size, WHITE)).getbbox()
    if box is None:
        raise InvalidTypologyInput("El PDF del plano está en blanco.")
    left = max(box[0] - CROP_PADDING_PX, 0)
    top = max(box[1] - CROP_PADDING_PX, 0)
    right = min(box[2] + CROP_PADDING_PX, image.width)
    bottom = min(box[3] + CROP_PADDING_PX, image.height)
    return left, top, right - left, bottom - top
