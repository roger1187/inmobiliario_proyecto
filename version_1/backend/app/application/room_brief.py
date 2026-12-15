"""Convierte la ficha de un ambiente en el texto que se inserta en los prompts de imagen."""

from app.domain.scenes import RoomBrief

BRIEF_LABELS = {
    "camera": "Cámara",
    "foreground": "Primer plano",
    "left_wall": "Pared izquierda",
    "right_wall": "Pared derecha",
    "background": "Fondo",
}
NO_BRIEF_TEXT = "- Sin ficha: conserva la estructura que muestra la imagen adjunta."


def brief_text(brief: RoomBrief | None) -> str:
    """Escribe la ficha como una lista, una línea por parte; omite las partes vacías.

    Args:
        brief: ficha del ambiente; ``None`` si no tiene.

    Returns:
        La lista en texto, o un aviso para conservar la estructura si no hay ficha.
    """
    if brief is None:
        return NO_BRIEF_TEXT
    lines = [
        f"- {label}: {value}"
        for field, label in BRIEF_LABELS.items()
        if (value := getattr(brief, field).strip())
    ]
    return "\n".join(lines)


def forbidden_text(brief: RoomBrief | None) -> str:
    """Escribe lo que el ambiente no tiene, como una línea más de la lista de prohibiciones.

    Args:
        brief: ficha del ambiente; ``None`` si no tiene.

    Returns:
        La línea, o un texto vacío si la ficha no indica nada.
    """
    value = brief.forbidden.strip() if brief else ""
    return f"- {value}" if value else ""


def meters(value: float) -> str:
    """Formatea una medida para los prompts, con coma decimal.

    Args:
        value: medida en metros (o metros cuadrados).

    Returns:
        La medida sin ceros sobrantes, por ejemplo ``3,4`` para ``3.4``.
    """
    return f"{value:g}".replace(".", ",")
