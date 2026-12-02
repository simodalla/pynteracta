# SPDX-License-Identifier: Apache-2.0
"""Conversione tra il Markdown degli strumenti MCP e il delta di Interacta (spec 15)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from pynteracta.mcp_server.delta import markdown_to_delta

_NL: dict[str, Any] = {"insert": "\n"}


def _line(attributes: dict[str, Any]) -> dict[str, Any]:
    return {"insert": "\n", "attributes": attributes}


def _ops(text: str) -> list[dict[str, Any]]:
    delta = markdown_to_delta(text)
    parsed = json.loads(delta)
    assert list(parsed) == ["ops"]
    return parsed["ops"]  # type: ignore[no-any-return]


# Il sottoinsieme della spec: Markdown → ops attese.
_SUBSET: list[tuple[str, str, list[dict[str, Any]]]] = [
    ("paragrafo", "Paragrafo semplice.", [{"insert": "Paragrafo semplice.\n"}]),
    ("a-capo", "Riga uno\nRiga due", [{"insert": "Riga uno\nRiga due\n"}]),
    ("due-paragrafi", "Primo.\n\nSecondo.", [{"insert": "Primo.\n\nSecondo.\n"}]),
    (
        "grassetto",
        "Un **grassetto** qui",
        [
            {"insert": "Un "},
            {"insert": "grassetto", "attributes": {"bold": True}},
            {"insert": " qui\n"},
        ],
    ),
    (
        "corsivo-asterisco",
        "Un *corsivo* qui",
        [
            {"insert": "Un "},
            {"insert": "corsivo", "attributes": {"italic": True}},
            {"insert": " qui\n"},
        ],
    ),
    (
        "corsivo-trattino-basso",
        "Un _corsivo_ qui",
        [
            {"insert": "Un "},
            {"insert": "corsivo", "attributes": {"italic": True}},
            {"insert": " qui\n"},
        ],
    ),
    (
        "grassetto-e-corsivo",
        "***entrambi***",
        [{"insert": "entrambi", "attributes": {"bold": True, "italic": True}}, _NL],
    ),
    (
        "link",
        "Vedi [il sito](https://example.com/a).",
        [
            {"insert": "Vedi "},
            {"insert": "il sito", "attributes": {"link": "https://example.com/a"}},
            {"insert": ".\n"},
        ],
    ),
    (
        "link-in-grassetto",
        "**[il sito](https://example.com/a)**",
        [
            {
                "insert": "il sito",
                "attributes": {"bold": True, "link": "https://example.com/a"},
            },
            _NL,
        ],
    ),
    (
        "codice-in-linea",
        "Usa `codice()` qui",
        [
            {"insert": "Usa "},
            {"insert": "codice()", "attributes": {"code": True}},
            {"insert": " qui\n"},
        ],
    ),
    (
        "puntato-due-livelli",
        "- uno\n  - due\n- tre",
        [
            {"insert": "uno"},
            _line({"list": "bullet"}),
            {"insert": "due"},
            _line({"list": "bullet", "indent": 1}),
            {"insert": "tre"},
            _line({"list": "bullet"}),
        ],
    ),
    (
        "puntato-asterisco",
        "* uno",
        [{"insert": "uno"}, _line({"list": "bullet"})],
    ),
    (
        "numerato-due-livelli",
        "1. uno\n   1. due\n2. tre",
        [
            {"insert": "uno"},
            _line({"list": "ordered"}),
            {"insert": "due"},
            _line({"list": "ordered", "indent": 1}),
            {"insert": "tre"},
            _line({"list": "ordered"}),
        ],
    ),
    (
        "puntato-dentro-numerato",
        "1. uno\n   - due",
        [
            {"insert": "uno"},
            _line({"list": "ordered"}),
            {"insert": "due"},
            _line({"list": "bullet", "indent": 1}),
        ],
    ),
    (
        "voce-con-grassetto",
        "- una **voce**",
        [
            {"insert": "una "},
            {"insert": "voce", "attributes": {"bold": True}},
            _line({"list": "bullet"}),
        ],
    ),
    ("titolo-1", "# Titolo", [{"insert": "Titolo"}, _line({"header": 1})]),
    ("titolo-2", "## Titolo", [{"insert": "Titolo"}, _line({"header": 2})]),
    (
        "titolo-e-paragrafo",
        "# Titolo\n\nTesto.",
        [{"insert": "Titolo"}, _line({"header": 1}), {"insert": "\nTesto.\n"}],
    ),
    ("citazione", "> Citazione", [{"insert": "Citazione"}, _line({"blockquote": True})]),
    (
        "citazione-due-righe",
        "> uno\n> due",
        [
            {"insert": "uno"},
            _line({"blockquote": True}),
            {"insert": "due"},
            _line({"blockquote": True}),
        ],
    ),
]


# criterio: 15-C36
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [(markdown, expected) for _, markdown, expected in _SUBSET],
    ids=[case_id for case_id, _, _ in _SUBSET],
)
def test_subset_becomes_the_expected_delta(markdown: str, expected: list[dict[str, Any]]) -> None:
    assert _ops(markdown) == expected


# Ciò che il sottoinsieme non converte resta testo letterale, senza errori.
_LITERAL: list[tuple[str, str, str]] = [
    ("titolo-3", "### Titolo", "### Titolo\n"),
    ("titolo-4", "#### Titolo", "#### Titolo\n"),
    ("blocco-di-codice", "```\nx = 1\n```", "```\nx = 1\n```\n"),
    ("blocco-di-codice-con-lingua", "```python\nx = 1\n```", "```python\nx = 1\n```\n"),
    ("tabella", "| a | b |\n|---|---|\n| 1 | 2 |", "| a | b |\n|---|---|\n| 1 | 2 |\n"),
    ("immagine", "![logo](https://example.com/l.png)", "![logo](https://example.com/l.png)\n"),
    ("barrato", "~~via~~", "~~via~~\n"),
    ("html-in-linea", "un <b>tag</b>", "un <b>tag</b>\n"),
    ("html-a-blocco", "<div>blocco</div>", "<div>blocco</div>\n"),
    ("grassetto-non-chiuso", "**grassetto", "**grassetto\n"),
    ("corsivo-non-chiuso", "_corsivo", "_corsivo\n"),
    ("linea-orizzontale", "---", "---\n"),
]


# criterio: 15-C36
@pytest.mark.parametrize(
    ("markdown", "expected_text"),
    [(markdown, text) for _, markdown, text in _LITERAL],
    ids=[case_id for case_id, _, _ in _LITERAL],
)
def test_unsupported_markdown_stays_literal(markdown: str, expected_text: str) -> None:
    ops = _ops(markdown)
    assert all("attributes" not in op for op in ops)
    assert "".join(op["insert"] for op in ops) == expected_text


# criterio: 15-C36
@pytest.mark.parametrize("text", ["", "   ", "\n\n"], ids=["vuoto", "spazi", "righe-vuote"])
def test_empty_text_is_a_single_newline(text: str) -> None:
    assert _ops(text) == [_NL]


# criterio: 15-C36
def test_result_is_a_json_string_ending_with_a_newline() -> None:
    delta = markdown_to_delta("Testo **finale**\n\n\n")
    ops = json.loads(delta)["ops"]
    assert ops[-1]["insert"].endswith("\n")
    assert ops[-1] == _NL
    assert "".join(op["insert"] for op in ops) == "Testo finale\n"


# criterio: 15-C36
def test_non_ascii_text_is_kept() -> None:
    assert _ops("Perché è così") == [{"insert": "Perché è così\n"}]


# criterio: 15-C36
def test_whole_sample_of_the_field_checks() -> None:
    markdown = (
        "# Titolo di primo livello\n"
        "## Titolo di secondo livello\n"
        "Paragrafo semplice.\n\n"
        "Testo con **grassetto**, *corsivo*, [un link](https://example.com/) e `codice()`.\n\n"
        "- Puntato livello 1\n"
        "  - Puntato livello 2\n\n"
        "1. Numerato livello 1\n"
        "   1. Numerato livello 2\n\n"
        "> Citazione"
    )
    ops = _ops(markdown)
    assert ops[0:4] == [
        {"insert": "Titolo di primo livello"},
        _line({"header": 1}),
        {"insert": "Titolo di secondo livello"},
        _line({"header": 2}),
    ]
    assert _line({"list": "ordered", "indent": 1}) in ops
    assert ops[-2:] == [{"insert": "Citazione"}, _line({"blockquote": True})]
