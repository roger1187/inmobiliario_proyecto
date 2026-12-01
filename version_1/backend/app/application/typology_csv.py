"""Lectura y validación del CSV de ambientes de una tipología.

Formato: una fila por ambiente. Las columnas obligatorias son ``codigo``, ``nombre``,
``ancho_m`` y ``largo_m``; las demás son opcionales (``nivel``, ``area_m2``, ``tipo`` y
``uso_inicial``). Para una tipología de varios pisos, la columna ``nivel`` indica en qué
planta está cada ambiente (1, 2…), y se corresponde con la página del PDF del plano.
"""

import csv
import io
import math
import re
import unicodedata
from collections.abc import Mapping

from app.domain.catalog import MAX_LEVELS, Room
from app.domain.enums import RoomKind
from app.domain.errors import InvalidTypologyInput

CODE_COLUMN = "codigo"
NAME_COLUMN = "nombre"
LEVEL_COLUMN = "nivel"
WIDTH_COLUMN = "ancho_m"
LENGTH_COLUMN = "largo_m"
AREA_COLUMN = "area_m2"
KIND_COLUMN = "tipo"
USE_COLUMN = "uso_inicial"
REQUIRED_COLUMNS = (CODE_COLUMN, NAME_COLUMN, WIDTH_COLUMN, LENGTH_COLUMN)

MAX_ROOMS = 40
MAX_NAME_LENGTH = 120
MAX_DIMENSION_M = 100.0
AREA_DECIMALS = 2
FIRST_DATA_LINE = 2
MAX_ERRORS_SHOWN = 8
ROOM_CODE_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
SEMICOLON = ";"
COMMA = ","
ENCODINGS = ("utf-8-sig", "cp1252")


def parse_rooms_csv(
    content: bytes, uses_by_kind: Mapping[RoomKind, frozenset[str]]
) -> tuple[Room, ...]:
    """Convierte el CSV en ambientes, validando cada fila.

    Args:
        content: bytes del archivo (UTF-8 o Windows-1252; separado por comas o punto y coma).
        uses_by_kind: códigos de uso permitidos por tipo de ambiente, para ``uso_inicial``.

    Returns:
        Los ambientes en el orden del archivo. ``level`` siempre trae un número (1 si la
        columna ``nivel`` va vacía o no existe).

    Raises:
        InvalidTypologyInput: si el archivo no se puede leer o alguna fila no es válida;
            el mensaje enumera las filas con error.
    """
    rows = _read_rows(_decode(content))
    errors: list[str] = []
    rooms: list[Room] = []
    seen_codes: set[str] = set()
    for line, row in rows:
        try:
            room = _parse_row(row, uses_by_kind)
        except ValueError as error:
            errors.append(f"Fila {line}: {error}")
            continue
        if room.code in seen_codes:
            errors.append(f"Fila {line}: el código «{room.code}» está repetido.")
        seen_codes.add(room.code)
        rooms.append(room)
    if len(rooms) > MAX_ROOMS:
        errors.append(f"El CSV tiene más de {MAX_ROOMS} ambientes.")
    if errors:
        raise InvalidTypologyInput(_format_errors(errors))
    return tuple(rooms)


def _decode(content: bytes) -> str:
    for encoding in ENCODINGS:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise InvalidTypologyInput("No se pudo leer el CSV: guárdalo como UTF-8.")


def _read_rows(text: str) -> list[tuple[int, dict[str, str]]]:
    """Devuelve las filas con datos (con su número de línea), con los encabezados normalizados."""
    lines = text.splitlines()
    if not lines:
        raise InvalidTypologyInput("El CSV está vacío.")
    delimiter = SEMICOLON if SEMICOLON in lines[0] and COMMA not in lines[0] else COMMA
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    header = [_normalize(cell) for cell in next(reader)]
    missing = [column for column in REQUIRED_COLUMNS if column not in header]
    if missing:
        raise InvalidTypologyInput(f"Al CSV le faltan las columnas: {', '.join(missing)}.")
    rows = [
        (number, dict(zip(header, (cell.strip() for cell in values), strict=False)))
        for number, values in enumerate(reader, start=FIRST_DATA_LINE)
        if any(cell.strip() for cell in values)
    ]
    if not rows:
        raise InvalidTypologyInput("El CSV no tiene ambientes.")
    return rows


def _parse_row(row: dict[str, str], uses_by_kind: Mapping[RoomKind, frozenset[str]]) -> Room:
    """Valida una fila.

    Raises:
        ValueError: con la explicación en español de lo que está mal.
    """
    code = row[CODE_COLUMN]
    if not ROOM_CODE_PATTERN.match(code):
        raise ValueError(
            f"el código «{code}» debe usar solo letras minúsculas, números y guiones (máx. 40)."
        )
    name = row[NAME_COLUMN]
    if not name or len(name) > MAX_NAME_LENGTH:
        raise ValueError(f"el nombre debe tener entre 1 y {MAX_NAME_LENGTH} caracteres.")
    width = _parse_measure(row[WIDTH_COLUMN], WIDTH_COLUMN)
    length = _parse_measure(row[LENGTH_COLUMN], LENGTH_COLUMN)
    area_text = row.get(AREA_COLUMN, "")
    area = (
        _parse_measure(area_text, AREA_COLUMN)
        if area_text
        else round(width * length, AREA_DECIMALS)
    )
    kind = _parse_kind(row.get(KIND_COLUMN, ""))
    return Room(
        code=code,
        name=name,
        kind=kind,
        level=_parse_level(row.get(LEVEL_COLUMN, "")),
        default_use=_parse_use(row.get(USE_COLUMN, ""), kind, uses_by_kind),
        width=width,
        length=length,
        area=area,
    )


def _parse_measure(text: str, column: str) -> float:
    try:
        value = float(text.replace(COMMA, "."))
    except ValueError:
        raise ValueError(f"«{column}» debe ser un número (por ejemplo, 3.5).") from None
    if not math.isfinite(value) or not 0 < value <= MAX_DIMENSION_M:
        raise ValueError(f"«{column}» debe ser mayor que 0 y no pasar de {MAX_DIMENSION_M:g}.")
    return value


def _parse_level(text: str) -> int:
    if not text:
        return 1
    if not text.isdigit() or not 1 <= int(text) <= MAX_LEVELS:
        raise ValueError(f"«{LEVEL_COLUMN}» debe ser un número del 1 al {MAX_LEVELS}.")
    return int(text)


def _parse_kind(text: str) -> RoomKind | None:
    if not text:
        return None
    try:
        return RoomKind(_normalize(text))
    except ValueError:
        allowed = ", ".join(kind.value for kind in RoomKind)
        raise ValueError(f"«{KIND_COLUMN}» debe ser uno de: {allowed} (o quedar vacío).") from None


def _parse_use(
    text: str, kind: RoomKind | None, uses_by_kind: Mapping[RoomKind, frozenset[str]]
) -> str | None:
    if not text:
        return None
    use = _normalize(text)
    if kind is None or use not in uses_by_kind.get(kind, frozenset()):
        raise ValueError(f"«{USE_COLUMN}» no es un uso válido para el tipo de ambiente indicado.")
    return use


def _normalize(text: str) -> str:
    """Pasa a minúsculas y quita tildes (``Baño`` → ``bano``)."""
    decomposed = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _format_errors(errors: list[str]) -> str:
    shown = errors[:MAX_ERRORS_SHOWN]
    hidden = len(errors) - len(shown)
    if hidden > 0:
        shown.append(f"… y {hidden} error(es) más.")
    return "El CSV tiene errores:\n" + "\n".join(shown)
