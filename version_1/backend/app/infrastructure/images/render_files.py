"""Lectura de las plantas y escritura de las imágenes realistas en disco."""

import io
from pathlib import Path

from PIL import Image

from app.config import PLANS_URL_PATH, RENDERS_URL_PATH
from app.domain.catalog import Plan
from app.domain.errors import ImageGenerationError
from app.domain.renders import GeneratedImage, PlanReferences
from app.domain.scenes import RoomScene
from app.infrastructure.images.plan_annotator import annotate_plan, grid_plan

EXTENSION_BY_MIME = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
PNG_FORMAT = "PNG"


class FileRenderFiles:
    """Lee la planta de una tipología y guarda las imágenes generadas."""

    def __init__(self, plans_dir: Path, renders_dir: Path, frontend_dir: Path) -> None:
        """Crea el almacén.

        Args:
            plans_dir: carpeta de los planos subidos desde el formulario.
            renders_dir: carpeta donde se guardan las imágenes realistas.
            frontend_dir: carpeta del frontend, donde viven los planos originales (``assets/``).
        """
        self._plans_dir = plans_dir
        self._renders_dir = renders_dir
        self._frontend_dir = frontend_dir

    def plan_grid(self, plan: Plan) -> bytes:
        """Devuelve la planta recortada con una cuadrícula de coordenadas de 0 a 1.

        Args:
            plan: planta con su imagen y su recorte.

        Returns:
            La planta con la cuadrícula, en PNG.

        Raises:
            OSError: si no se puede leer la imagen de la planta.
        """
        return grid_plan(self._cropped(plan))

    def plan_references(self, plan: Plan, scene: RoomScene) -> PlanReferences:
        """Dibuja sobre la planta el contorno del ambiente y la cámara de su escena.

        Args:
            plan: planta con su imagen y su recorte.
            scene: escena del ambiente (contorno y cámara normalizados sobre el recorte).

        Returns:
            La planta marcada y la ampliación con la cámara, en PNG.

        Raises:
            OSError: si no se puede leer la imagen de la planta.
        """
        return annotate_plan(self._cropped(plan), scene)

    def _cropped(self, plan: Plan) -> Image.Image:
        """Abre la planta y la recorta a su contenido."""
        x, y, width, height = plan.crop
        with Image.open(self._resolve(plan.image_path)) as image:
            return image.convert("RGB").crop((x, y, x + width, y + height))

    def read_render(self, image_path: str) -> bytes:
        """Lee una imagen realista ya generada, como PNG, para usarla de referencia.

        Args:
            image_path: ruta pública de la imagen (``media/renders/...``).

        Returns:
            Los bytes del PNG.

        Raises:
            OSError: si la ruta no es de una imagen generada o no se puede leer.
        """
        if not image_path.startswith(f"{RENDERS_URL_PATH}/"):
            raise OSError(f"Ruta de imagen no válida: {image_path}")
        with Image.open(self._renders_dir / Path(image_path).name) as image:
            converted = image.convert("RGB")
        buffer = io.BytesIO()
        converted.save(buffer, format=PNG_FORMAT)
        return buffer.getvalue()

    def save_render(self, stem: str, image: GeneratedImage) -> str:
        """Guarda una imagen generada.

        Args:
            stem: nombre del archivo, sin extensión.
            image: imagen a guardar.

        Returns:
            La ruta pública con la que se sirve la imagen.

        Raises:
            ImageGenerationError: si el tipo de imagen no es compatible.
            OSError: si no se puede escribir el archivo.
        """
        extension = EXTENSION_BY_MIME.get(image.mime_type)
        if extension is None:
            raise ImageGenerationError(f"El tipo de imagen «{image.mime_type}» no es compatible.")
        file_name = f"{stem}.{extension}"
        self._renders_dir.mkdir(parents=True, exist_ok=True)
        (self._renders_dir / file_name).write_bytes(image.data)
        return f"{RENDERS_URL_PATH}/{file_name}"

    def _resolve(self, image_path: str) -> Path:
        """Ubica en disco la imagen de una planta (subida o del frontend)."""
        if image_path.startswith(f"{PLANS_URL_PATH}/"):
            return self._plans_dir / Path(image_path).name
        resolved = (self._frontend_dir / image_path).resolve()
        if not resolved.is_relative_to(self._frontend_dir.resolve()):
            raise OSError(f"Ruta de plano fuera del frontend: {image_path}")
        return resolved
