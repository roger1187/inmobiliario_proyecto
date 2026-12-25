"""Códigos estables a partir de nombres."""

import re
import unicodedata

MAX_CODE_LENGTH = 40


def slugify(title: str) -> str:
    """Convierte un título en un código estable (``Flat B`` → ``flat-b``)."""
    decomposed = unicodedata.normalize("NFKD", title.lower())
    ascii_text = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")[:MAX_CODE_LENGTH].strip("-")
