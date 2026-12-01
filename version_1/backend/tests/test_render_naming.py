"""Pruebas de las reglas del nombre de las opciones generadas."""

import pytest

from app.application.render_naming import clean_title, unique_name


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("pared azul", "Pared azul"),
        (
            "Con cama adicional y escritorio pequeño junto a la ventana",
            "Con cama adicional y escritorio",
        ),
        ("Familia con bebé.", "Familia con bebé"),
        ("home office con escritorio grande y…", "Home office con escritorio grande"),
        ("   ", ""),
    ],
)
def test_the_title_has_at_most_five_words_and_a_standard_format(raw: str, expected: str) -> None:
    assert clean_title(raw) == expected


def test_a_free_title_is_kept() -> None:
    assert unique_name("Pared azul", ["Referencial"]) == "Pared azul"


def test_an_identical_title_becomes_option_1_then_option_2() -> None:
    first = unique_name("Pared azul", ["Referencial", "Pared azul"])
    second = unique_name("pared AZUL", ["Referencial", "Pared azul", first])

    assert (first, second) == ("Opción 1", "Opción 2")


def test_an_empty_title_also_falls_back_to_the_next_option_number() -> None:
    assert unique_name("  ", ["Opción 1"]) == "Opción 2"
