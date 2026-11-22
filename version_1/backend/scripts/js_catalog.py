"""Lectura del catálogo de ``js/data.js`` (mockup) como diccionarios de Python.

``data.js`` declara ``const NOMBRE = <literal>;``. Los literales usan claves sin
comillas, comas finales y comentarios ``//``: este módulo los convierte a JSON válido.
"""

import json
import re
from pathlib import Path
from typing import Any

DECLARATION = re.compile(r"^const (\w+) = ", re.MULTILINE)
OPENERS = "{["
CLOSERS = "}]"


class JsCatalogError(Exception):
    """El archivo no tiene el formato esperado de ``data.js``."""


def load_js_catalog(path: Path) -> dict[str, Any]:
    """Lee un archivo ``data.js`` y devuelve sus constantes.

    Args:
        path: ruta del archivo.

    Returns:
        Un diccionario ``{NOMBRE: valor}`` con cada ``const`` del archivo
        (``PROJECT``, ``TYPOLOGIES``, ``USES`` y ``PALETTES``).

    Raises:
        JsCatalogError: si algún literal no se puede convertir a JSON.
        OSError: si el archivo no se puede leer.
    """
    return parse_js_constants(path.read_text(encoding="utf-8"))


def parse_js_constants(source: str) -> dict[str, Any]:
    """Convierte las declaraciones ``const NOMBRE = <literal>;`` de un texto JavaScript.

    Args:
        source: contenido del archivo JavaScript.

    Returns:
        Un diccionario ``{NOMBRE: valor}``.

    Raises:
        JsCatalogError: si algún literal no se puede convertir a JSON.
    """
    constants: dict[str, Any] = {}
    for match in DECLARATION.finditer(source):
        literal = _extract_literal(source, match.end())
        try:
            constants[match.group(1)] = json.loads(_to_json(literal))
        except json.JSONDecodeError as error:
            raise JsCatalogError(f"No se pudo leer {match.group(1)}: {error}") from error
    return constants


def _extract_literal(source: str, start: int) -> str:
    """Devuelve el literal ``{...}`` o ``[...]`` que empieza en ``start``."""
    depth = 0
    index = start
    while index < len(source):
        char = source[index]
        if char == '"':
            index = _skip_string(source, index)
            continue
        if source.startswith("//", index):
            index = source.find("\n", index)
            if index == -1:
                break
            continue
        if char in OPENERS:
            depth += 1
        elif char in CLOSERS:
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
        index += 1
    raise JsCatalogError("Literal sin cerrar")


def _skip_string(source: str, start: int) -> int:
    """Devuelve la posición siguiente al cierre de la cadena que empieza en ``start``."""
    index = start + 1
    while index < len(source):
        if source[index] == "\\":
            index += 2
        elif source[index] == '"':
            return index + 1
        else:
            index += 1
    raise JsCatalogError("Cadena sin cerrar")


def _to_json(literal: str) -> str:
    """Quita comentarios y comas finales, y pone comillas a las claves."""
    out: list[str] = []
    index = 0
    while index < len(literal):
        char = literal[index]
        if char == '"':
            end = _skip_string(literal, index)
            out.append(literal[index:end])
            index = end
        elif literal.startswith("//", index):
            newline = literal.find("\n", index)
            index = len(literal) if newline == -1 else newline
        elif char in CLOSERS:
            _drop_trailing_comma(out)
            out.append(char)
            index += 1
        elif char.isalpha() or char == "_":
            word = re.match(r"\w+", literal[index:])
            assert word is not None  # la condición anterior garantiza al menos un carácter
            text = word.group(0)
            index += len(text)
            is_key = re.match(r"\s*:", literal[index:]) is not None
            out.append(f'"{text}"' if is_key else text)
        else:
            out.append(char)
            index += 1
    return "".join(out)


def _drop_trailing_comma(out: list[str]) -> None:
    """Elimina una coma pendiente justo antes de cerrar un objeto o lista."""
    while out and out[-1].isspace():
        out.pop()
    if out and out[-1] == ",":
        out.pop()
