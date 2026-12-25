"""Lectura de los ambientes de una tipología desde su archivo DXF.

Convención de lectura: cada ambiente está rotulado con tres textos seguidos en la capa
``A-AREA-IDEN``: el nombre (``Dormitorio principal``), las medidas (``3.39 x 2.16 m``) y el área
(``7.3 m2``), en metros. El tipo de ambiente se deduce del nombre; lo que no se reconoce
(closet, lavandería…) queda sin tipo y solo se lista en la pantalla de planos.

Este formato es el de los DXF de demostración de Magna. Antes de usarlo con archivos reales del
arquitecto hay que validar que respeten la capa y el orden de los rótulos (pendiente de validar).
"""

import io
import re

from ezdxf.document import Drawing
from ezdxf.entities.mtext import MText
from ezdxf.entities.text import Text
from ezdxf.filemanagement import read
from ezdxf.lldxf.const import DXFError

from app.application.text_normalization import normalize_text
from app.domain.catalog import Room
from app.domain.enums import RoomKind
from app.domain.errors import InvalidTypologyInput
from app.domain.slug import MAX_CODE_LENGTH, slugify

LABEL_LAYER = "A-AREA-IDEN"
MAX_ROOMS = 40
MAX_NAME_LENGTH = 120
MAX_DIMENSION_M = 100.0
AREA_DECIMALS = 2
ENCODINGS = ("utf-8-sig", "cp1252")
NUMBER = r"(\d+(?:[.,]\d+)?)"
SIZE_PATTERN = re.compile(rf"^{NUMBER}\s*[x×]\s*{NUMBER}\s*m$", re.IGNORECASE)
AREA_PATTERN = re.compile(rf"^{NUMBER}\s*m(?:2|²)$", re.IGNORECASE)
KIND_KEYWORDS: tuple[tuple[tuple[str, ...], RoomKind], ...] = (
    (("principal", "master"), RoomKind.PRINCIPAL),
    (("dormitorio", "habitacion", "cuarto"), RoomKind.SECUNDARIO),
    (("bano",), RoomKind.BANO),
    (("cocina",), RoomKind.COCINA),
    (("terraza", "balcon"), RoomKind.TERRAZA),
    (("sala", "comedor"), RoomKind.SOCIAL),
    (("estar",), RoomKind.ESTAR),
)


def parse_rooms_dxf(content: bytes) -> tuple[Room, ...]:
    """Lee los ambientes rotulados en el DXF de una tipología.

    Args:
        content: bytes del archivo DXF en texto (UTF-8 o Windows-1252).

    Returns:
        Los ambientes en el orden en que aparecen en el archivo, sin nivel ni ubicación en la
        planta (el DXF no trae el contorno de cada ambiente).

    Raises:
        InvalidTypologyInput: si no es un DXF legible, no trae ambientes o un rótulo no
            sigue la convención.
    """
    labels = _read_labels(_open_document(content))
    if not labels:
        raise InvalidTypologyInput(
            f"El DXF no trae ambientes: se esperan rótulos en la capa «{LABEL_LAYER}»."
        )
    if len(labels) % 3:
        raise InvalidTypologyInput(
            "Cada ambiente del DXF debe tener tres rótulos seguidos: nombre, medidas y área."
        )
    rooms: list[Room] = []
    used_codes: set[str] = set()
    for name, size, area in zip(labels[0::3], labels[1::3], labels[2::3], strict=True):
        rooms.append(_build_room(name, size, area, used_codes))
    if len(rooms) > MAX_ROOMS:
        raise InvalidTypologyInput(f"El DXF tiene más de {MAX_ROOMS} ambientes.")
    return tuple(rooms)


def _open_document(content: bytes) -> Drawing:
    for encoding in ENCODINGS:
        try:
            text = "\n".join(content.decode(encoding).splitlines())  # CRLF dejaría el dibujo vacío
            return read(io.StringIO(text))
        except UnicodeDecodeError:
            continue
        except DXFError:
            raise InvalidTypologyInput(
                "No se pudo leer el DXF: debe ser un DXF en formato de texto."
            ) from None
    raise InvalidTypologyInput("No se pudo leer el DXF: guárdalo como UTF-8 o Windows-1252.")


def _read_labels(document: Drawing) -> list[str]:
    labels: list[str] = []
    for entity in document.modelspace():
        if entity.dxf.layer != LABEL_LAYER:
            continue
        if isinstance(entity, MText):
            text = str(entity.plain_text())  # sin split devuelve un solo texto
        elif isinstance(entity, Text):
            text = entity.dxf.text
        else:
            continue
        if text.strip():
            labels.append(" ".join(text.split()))
    return labels


def _build_room(name: str, size: str, area: str, used_codes: set[str]) -> Room:
    if len(name) > MAX_NAME_LENGTH:
        raise InvalidTypologyInput(f"El nombre «{name[:30]}…» pasa de {MAX_NAME_LENGTH} letras.")
    size_match = SIZE_PATTERN.match(size)
    area_match = AREA_PATTERN.match(area)
    if size_match is None or area_match is None:
        raise InvalidTypologyInput(
            f"Los rótulos de «{name}» no siguen el formato: medidas «3.5 x 2.1 m» y área «7.3 m2»."
        )
    width, length = (_to_meters(size_match.group(index), name) for index in (1, 2))
    return Room(
        code=_unique_code(name, used_codes),
        name=name,
        kind=_kind_of(name),
        level=None,
        default_use=None,
        width=width,
        length=length,
        area=round(_to_meters(area_match.group(1), name), AREA_DECIMALS),
    )


def _to_meters(text: str, name: str) -> float:
    value = float(text.replace(",", "."))
    if not 0 < value <= MAX_DIMENSION_M:
        raise InvalidTypologyInput(
            f"Una medida de «{name}» debe ser mayor que 0 y no pasar de {MAX_DIMENSION_M:g}."
        )
    return value


def _unique_code(name: str, used_codes: set[str]) -> str:
    base = slugify(name) or "ambiente"
    code, number = base, 1
    while code in used_codes:
        number += 1
        suffix = f"-{number}"
        code = f"{base[: MAX_CODE_LENGTH - len(suffix)]}{suffix}"
    used_codes.add(code)
    return code


def _kind_of(name: str) -> RoomKind | None:
    normalized = normalize_text(name)
    for keywords, kind in KIND_KEYWORDS:
        if any(keyword in normalized for keyword in keywords):
            return kind
    return None
