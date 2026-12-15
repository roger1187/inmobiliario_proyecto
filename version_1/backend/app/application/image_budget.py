"""Tope diario de gasto en generación de imágenes."""

from datetime import UTC, datetime

from app.domain.repositories import RenderRepository

BUDGET_MESSAGE = (
    "Se alcanzó el tope diario de generación de imágenes (IMAGE_DAILY_BUDGET_USD). "
    "Se reintenta mañana con: python -m scripts.generate_renders"
)


class ImageBudget:
    """Decide si todavía se puede generar otra imagen hoy sin pasar el tope diario."""

    def __init__(
        self, renders: RenderRepository, *, cost_per_image_usd: float, daily_budget_usd: float
    ) -> None:
        """Crea el control.

        Args:
            renders: almacenamiento de los renders, de donde sale cuántas imágenes se
                generaron hoy.
            cost_per_image_usd: costo estimado por imagen.
            daily_budget_usd: gasto máximo diario.
        """
        self._renders = renders
        self._cost = cost_per_image_usd
        self._budget = daily_budget_usd

    def reached(self, unsaved_images: int = 0) -> bool:
        """Indica si otra imagen pasaría el tope diario.

        Args:
            unsaved_images: imágenes ya generadas en el trabajo en curso que todavía no se
                guardaron (por ejemplo, los intentos que la revisión pidió repetir).

        Returns:
            ``True`` si ya no se puede generar otra imagen hoy.
        """
        today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        generated = self._renders.count_images_since(today) + unsaved_images
        return (generated + 1) * self._cost > self._budget
