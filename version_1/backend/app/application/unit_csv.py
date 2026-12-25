"""Lectura y validación del CSV de departamentos de un proyecto.

Formato: una fila por departamento. Las columnas obligatorias son ``dpto``, ``tipologia``,
``piso`` y ``area_m2``; las demás son opcionales: ``precio`` (soles, referencial), ``estado``
(``provisional`` u ``oficial``; vacío es provisional) y ``niveles`` (1 o 2; vacío es 1).
Se acepta UTF-8 o Windows-1252, separado por comas o por punto y coma.
"""

import csv
import io
import math
import re

from app.application.text_normalization import normalize_text
from app.domain.enums import UnitDataStatus
from app.domain.errors import InvalidUnitsFile
from app.domain.units import UnitRow

CODE_COLUMN = "dpto"
TYPOLOGY_COLUMN = "tipologia"
FLOOR_COLUMN = "piso"
AREA_COLUMN = "area_m2"
PRICE_COLUMN = "precio"
STATUS_COLUMN = "estado"
LEVELS_COLUMN = "niveles"
REQUIRED_COLUMNS = (CODE_COLUMN, TYPOLOGY_COLUMN, FLOOR_COLUMN, AREA_COLUMN)

MAX_FILE_BYTES = 512 * 1024
MAX_UNITS = 2000
MAX_CODE_LENGTH = 20
MAX_NAME_LENGTH = 120
MAX_AREA_M2 = 2000.0
MAX_PRICE_PEN = 1_000_000_000
MAX_LEVELS = 2
MAX_PROBLEMS_SHOWN = 50
FIRST_DATA_LINE = 2
SEMICOLON = ";"
COMMA = ","
ENCODINGS = ("utf-8-sig", "cp1252")
AREA_DECIMALS = 2
PRICE_PATTERN = re.compile(r"^[0-9]+([.,]0+)?$")
TEMPLATE = (
    "dpto,tipologia,piso,precio,area_m2,estado,niveles\r\n"
    "101,Flat 1 dormitorio,1,250000,35.10,provisional,1\r\n"
    "102,Flat 3 dormitorios,1,400000,67.47,provisional,1\r\n"
)


def parse_units_csv(content: bytes, max_floor: int) -> list[UnitRow]:
    """Convierte el CSV en filas de departamentos, validando todo antes de fallar.

    Args:
        content: bytes del archivo.
        max_floor: último piso permitido (los pisos del proyecto).

    Returns:
        Las filas en el orden del archivo.

    Raises:
        InvalidUnitsFile: con la lista completa de problemas si el archivo no se puede leer o
            alguna fila no es válida.
    """
    if not content or len(content) > MAX_FILE_BYTES:
        raise InvalidUnitsFile(
            [f"El archivo es obligatorio y no debe pasar de {MAX_FILE_BYTES // 1024} KB."]
        )
    table = _read_table(_decode(content))
    problems: list[str] = []
    rows: list[UnitRow] = []
    seen: dict[str, int] = {}
    levels_by_name: dict[str, int] = {}
    for line, raw in table:
        try:
            row = _parse_row(raw, max_floor)
        except ValueError as error:
            problems.append(f"Fila {line}: {error}")
            continue
        if row.code in seen:
            problems.append(
                f"Fila {line}: el departamento «{row.code}» está repetido (ya estaba en la fila "
                f"{seen[row.code]})."
            )
        seen.setdefault(row.code, line)
        _check_levels(row, line, levels_by_name, problems)
        rows.append(row)
    if len(rows) > MAX_UNITS:
        problems.append(f"El archivo tiene más de {MAX_UNITS} departamentos.")
    if problems:
        raise InvalidUnitsFile(_with_limit(problems))
    return rows


def _check_levels(
    row: UnitRow, line: int, levels_by_name: dict[str, int], problems: list[str]
) -> None:
    """Una misma tipología no puede tener niveles distintos en filas distintas."""
    if row.levels is None:
        return
    key = row.typology_name.casefold()
    if levels_by_name.setdefault(key, row.levels) != row.levels:
        problems.append(
            f"Fila {line}: la tipología «{row.typology_name}» ya tiene otro número de niveles."
        )


def _decode(content: bytes) -> str:
    for encoding in ENCODINGS:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise InvalidUnitsFile(["No se pudo leer el archivo: guárdalo como CSV UTF-8."])


def _read_table(text: str) -> list[tuple[int, dict[str, str]]]:
    """Devuelve las filas con datos (con su número de línea) y los encabezados normalizados."""
    lines = text.splitlines()
    if not lines:
        raise InvalidUnitsFile(["El archivo está vacío."])
    delimiter = SEMICOLON if SEMICOLON in lines[0] and COMMA not in lines[0] else COMMA
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    header = [normalize_text(cell) for cell in next(reader)]
    missing = [column for column in REQUIRED_COLUMNS if column not in header]
    if missing:
        raise InvalidUnitsFile(
            [f"Al archivo le faltan las columnas: {', '.join(missing)}. Descarga la plantilla."]
        )
    rows = [
        (number, dict(zip(header, (cell.strip() for cell in values), strict=False)))
        for number, values in enumerate(reader, start=FIRST_DATA_LINE)
        if any(cell.strip() for cell in values)
    ]
    if not rows:
        raise InvalidUnitsFile(["El archivo no tiene departamentos."])
    return rows


def _parse_row(row: dict[str, str], max_floor: int) -> UnitRow:
    """Valida una fila; si hay varios problemas los junta en un solo mensaje.

    Raises:
        ValueError: con la explicación en español de lo que está mal.
    """
    problems: list[str] = []
    code = row.get(CODE_COLUMN, "")
    if not code or len(code) > MAX_CODE_LENGTH:
        problems.append(f"el código del departamento es obligatorio (hasta {MAX_CODE_LENGTH}).")
    name = " ".join(row.get(TYPOLOGY_COLUMN, "").split())
    if not name or len(name) > MAX_NAME_LENGTH:
        problems.append(f"la tipología es obligatoria (hasta {MAX_NAME_LENGTH} caracteres).")
    floor = _parse_floor(row.get(FLOOR_COLUMN, ""), max_floor, problems)
    area = _parse_area(row.get(AREA_COLUMN, ""), problems)
    price = _parse_price(row.get(PRICE_COLUMN, ""), problems)
    status = _parse_status(row.get(STATUS_COLUMN, ""), problems)
    levels = _parse_levels(row.get(LEVELS_COLUMN, ""), problems)
    if problems:
        raise ValueError("; ".join(problems))
    return UnitRow(code, name, floor, price, area, status, levels)


def _parse_floor(text: str, max_floor: int, problems: list[str]) -> int:
    if text.isdigit() and 1 <= int(text) <= max_floor:
        return int(text)
    problems.append(
        f"«{FLOOR_COLUMN}» debe ser un número del 1 al {max_floor} (los pisos del proyecto)."
    )
    return 0


def _parse_area(text: str, problems: list[str]) -> float:
    try:
        value = float(text.replace(COMMA, "."))
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or not 0 < value <= MAX_AREA_M2:
        problems.append(f"«{AREA_COLUMN}» debe ser un número mayor que 0 (por ejemplo, 35.10).")
        return 0.0
    return round(value, AREA_DECIMALS)


def _parse_price(text: str, problems: list[str]) -> int | None:
    if not text:
        return None
    if not PRICE_PATTERN.match(text) or int(re.split(r"[.,]", text)[0]) > MAX_PRICE_PEN:
        problems.append(f"«{PRICE_COLUMN}» debe ser un número entero en soles, sin símbolos.")
        return None
    return int(re.split(r"[.,]", text)[0])


def _parse_status(text: str, problems: list[str]) -> UnitDataStatus:
    if not text:
        return UnitDataStatus.PROVISIONAL
    try:
        return UnitDataStatus(normalize_text(text))
    except ValueError:
        problems.append(f"«{STATUS_COLUMN}» debe ser «provisional» u «oficial» (o quedar vacío).")
        return UnitDataStatus.PROVISIONAL


def _parse_levels(text: str, problems: list[str]) -> int | None:
    if not text:
        return None
    if text.isdigit() and 1 <= int(text) <= MAX_LEVELS:
        return int(text)
    problems.append(f"«{LEVELS_COLUMN}» debe ser 1 o 2 (o quedar vacío).")
    return None


def _with_limit(problems: list[str]) -> list[str]:
    shown = problems[:MAX_PROBLEMS_SHOWN]
    hidden = len(problems) - len(shown)
    if hidden > 0:
        shown.append(f"… y {hidden} problema(s) más.")
    return shown
