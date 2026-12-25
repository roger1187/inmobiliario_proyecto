"""Normalización de textos para compararlos sin depender de mayúsculas ni tildes."""

import unicodedata


def normalize_text(text: str) -> str:
    """Pasa a minúsculas y quita tildes (``Baño`` → ``bano``).

    Args:
        text: texto original; se recortan los espacios de los extremos.

    Returns:
        El texto en minúsculas y sin marcas de acento.
    """
    decomposed = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))
