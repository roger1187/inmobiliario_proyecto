"""Reglas del nombre de las opciones de diseño generadas por el asistente.

El nombre lo propone Claude: una frase corta (hasta ``MAX_TITLE_WORDS`` palabras). Si el nombre
queda igual al de otra opción del mismo ambiente, se reemplaza por «Opción 1», «Opción 2», etc.
"""

from collections.abc import Collection

MAX_TITLE_WORDS = 5
TRAILING_MARKS = " .,:;…!?¡¿\"'«»"
FALLBACK_PREFIX = "Opción"


def clean_title(title: str) -> str:
    """Deja el título en el formato estándar: hasta cinco palabras, sin signos al final.

    Args:
        title: nombre propuesto por el intérprete.

    Returns:
        El título recortado y con la primera letra en mayúscula; vacío si no queda nada.
    """
    words = title.split()[:MAX_TITLE_WORDS]
    text = " ".join(words).strip(TRAILING_MARKS)
    return text[:1].upper() + text[1:]


def unique_name(title: str, used: Collection[str]) -> str:
    """Devuelve el nombre final de la opción, sin repetir los ya usados en el ambiente.

    Args:
        title: nombre propuesto por el intérprete (se limpia con :func:`clean_title`).
        used: nombres de las demás opciones del ambiente.

    Returns:
        El título limpio si nadie lo usa; si está vacío o repetido (sin distinguir mayúsculas),
        «Opción N» con el menor N libre.
    """
    taken = {name.casefold() for name in used}
    name = clean_title(title)
    if name and name.casefold() not in taken:
        return name
    number = 1
    while f"{FALLBACK_PREFIX} {number}".casefold() in taken:
        number += 1
    return f"{FALLBACK_PREFIX} {number}"
