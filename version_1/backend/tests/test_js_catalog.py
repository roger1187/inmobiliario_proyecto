from textwrap import dedent

import pytest

from scripts.js_catalog import JsCatalogError, parse_js_constants


def test_parses_unquoted_keys_comments_and_trailing_commas() -> None:
    source = dedent(
        """
    // comentario inicial
    const A = {
      id: "x", // comentario al final
      list: [1, 2.5, true, null,],
      nested: { k: "v", },
    };
    """
    )
    assert parse_js_constants(source) == {
        "A": {"id": "x", "list": [1, 2.5, True, None], "nested": {"k": "v"}}
    }


def test_double_slash_inside_a_string_is_not_a_comment() -> None:
    source = 'const A = { url: "https://example.com/a?b=1" };'
    assert parse_js_constants(source) == {"A": {"url": "https://example.com/a?b=1"}}


def test_a_colon_and_a_comma_inside_a_string_are_preserved() -> None:
    source = 'const A = { text: "a, b: c", other: ["x,]"] };'
    assert parse_js_constants(source) == {"A": {"text": "a, b: c", "other": ["x,]"]}}


def test_reads_every_constant_in_the_file() -> None:
    assert parse_js_constants("const A = [1];\nconst B = {c: 2};") == {"A": [1], "B": {"c": 2}}


def test_unclosed_literal_is_reported() -> None:
    with pytest.raises(JsCatalogError, match="sin cerrar"):
        parse_js_constants("const A = { a: 1 ")
