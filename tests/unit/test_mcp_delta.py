# SPDX-License-Identifier: Apache-2.0
"""Conversione tra il Markdown degli strumenti MCP e il delta di Interacta (spec 15)."""

from __future__ import annotations

import json
import time
from typing import Any

import pytest
from api_helpers import load_payload

from pynteracta.mcp_server.delta import delta_to_markdown, markdown_to_delta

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
    assert ops[0:3] == [
        {"insert": "Titolo di primo livello", "attributes": {"bold": True}},
        _NL,
        {"insert": "Titolo di secondo livello", "attributes": {"bold": True}},
    ]
    assert _line({"list": "ordered", "indent": 1}) in ops
    assert ops[-2:] == [{"insert": "Citazione"}, _line({"blockquote": True})]


# --- delta → Markdown (T05) --------------------------------------------------------------

# Casi del sottoinsieme che tornano identici: le forme alternative (`_corsivo_`, `* voce`)
# tornano nella forma canonica (`*corsivo*`, `- voce`).
_CANONICAL = {"corsivo-trattino-basso": "Un *corsivo* qui", "puntato-asterisco": "- uno"}


# criterio: 15-C37
@pytest.mark.parametrize(
    ("case_id", "markdown"),
    [(case_id, markdown) for case_id, markdown, _ in _SUBSET],
    ids=[case_id for case_id, _, _ in _SUBSET],
)
@pytest.mark.parametrize("shape", ["ops", "lista"])
def test_round_trip_of_the_subset(case_id: str, markdown: str, shape: str) -> None:
    ops = _ops(markdown)
    delta = json.dumps({"ops": ops}) if shape == "ops" else json.dumps(ops)
    text, lost = delta_to_markdown(delta)
    assert text == _CANONICAL.get(case_id, markdown)
    assert lost is False


# criterio: 15-C37
def test_round_trip_of_the_whole_sample() -> None:
    markdown = (
        "# Titolo di primo livello\n"
        "## Titolo di secondo livello\n"
        "Paragrafo semplice.\n"
        "Riga uno dell'a capo\n"
        "Riga due dell'a capo\n"
        "Testo con **grassetto**, *corsivo*, [un link](https://example.com/) e "
        "`codice_in_linea()`.\n"
        "- Puntato livello 1\n"
        "  - Puntato livello 2\n"
        "1. Numerato livello 1\n"
        "   1. Numerato livello 2\n"
        "> Citazione"
    )
    text, lost = delta_to_markdown(markdown_to_delta(markdown))
    # I titoli tornano come righe in grassetto (ADR 0007).
    expected = markdown.replace(
        "# Titolo di primo livello\n## Titolo di secondo livello",
        "**Titolo di primo livello**\n**Titolo di secondo livello**",
    )
    assert text == expected
    assert lost is False


_LOSING: list[tuple[str, list[dict[str, Any]], str]] = [
    (
        "sottolineato",
        [{"insert": "sotto", "attributes": {"underline": True}}, _NL],
        "sotto",
    ),
    (
        "colore",
        [{"insert": "rosso", "attributes": {"color": "#ff0000"}}, _NL],
        "rosso",
    ),
    ("titolo-oltre-il-sesto", [{"insert": "Settimo"}, _line({"header": 7}), _NL], "Settimo"),
    ("titolo-stringa", [{"insert": "Titolo"}, _line({"header": "2"}), _NL], "Titolo"),
    ("titolo-negativo", [{"insert": "Titolo"}, _line({"header": -1}), _NL], "Titolo"),
    ("titolo-booleano", [{"insert": "Titolo"}, _line({"header": True}), _NL], "Titolo"),
    (
        "menzione",
        [
            {"insert": "Ciao "},
            {"insert": {"mention": {"denotationChar": "@", "id": "7", "value": "Persona"}}},
            {"insert": "\n"},
        ],
        "Ciao @Persona",
    ),
    (
        "immagine",
        [{"insert": "prima "}, {"insert": {"image": "https://example.com/i.png"}}, _NL],
        "prima ",
    ),
    ("allineamento", [{"insert": "centro"}, _line({"align": "center"})], "centro"),
    ("barrato", [{"insert": "via", "attributes": {"strike": True}}, _NL], "via"),
]


# criterio: 15-C37
# criterio: 17-C07
@pytest.mark.parametrize(
    ("ops", "expected"),
    [(ops, expected) for _, ops, expected in _LOSING],
    ids=[case_id for case_id, _, _ in _LOSING],
)
def test_formatting_outside_the_subset_is_lost(ops: list[dict[str, Any]], expected: str) -> None:
    text, lost = delta_to_markdown(json.dumps({"ops": ops}))
    assert text == expected
    assert lost is True


# criterio: 15-C37
def test_description_of_the_fixture_loses_nothing() -> None:
    delta = load_payload("post_for_edit_response.json")["contentData"]["descriptionDelta"]
    text, lost = delta_to_markdown(delta)
    assert text
    assert lost is False


# criterio: 15-C37
@pytest.mark.parametrize("delta", ["non è json", '{"ops": "x"}', "42", '{"altro": []}'], ids=str)
def test_unreadable_delta_is_empty_and_lost(delta: str) -> None:
    assert delta_to_markdown(delta) == ("", True)


# criterio: 15-C37
@pytest.mark.parametrize("delta", [None, "", '{"ops": []}', "[]", '[{"insert": "\\n"}]'])
def test_empty_delta_is_empty_text(delta: str | None) -> None:
    assert delta_to_markdown(delta) == ("", False)


# criterio: 15-C37
def test_literal_markdown_characters_are_escaped() -> None:
    ops = [{"insert": "# non titolo, *non corsivo* e [non link]\n- non voce\n"}]
    text, lost = delta_to_markdown(json.dumps({"ops": ops}))
    assert lost is False
    back = json.loads(markdown_to_delta(text))["ops"]
    assert back == ops


# criterio: 15-C37
def test_plain_line_after_a_list_stays_outside_the_list() -> None:
    ops = [{"insert": "voce"}, _line({"list": "bullet"}), {"insert": "dopo\n"}]
    text, _ = delta_to_markdown(json.dumps(ops))
    back = json.loads(markdown_to_delta(text))["ops"]
    assert back[-1]["insert"].endswith("dopo\n")
    assert "attributes" not in back[-1]


# criterio: 15-C37
def test_numbering_restarts_after_a_paragraph() -> None:
    ops = [
        {"insert": "a"},
        _line({"list": "ordered"}),
        {"insert": "b"},
        _line({"list": "ordered"}),
        {"insert": "\npausa\n\n"},
        {"insert": "c"},
        _line({"list": "ordered"}),
    ]
    text, _ = delta_to_markdown(json.dumps(ops))
    assert text == "1. a\n2. b\n\npausa\n\n1. c"


# --- correzioni della revisione del branch -----------------------------------------------


def _plain(text: str) -> str:
    return "".join(str(op["insert"]) for op in _ops(text))


# criterio: 15-C37
@pytest.mark.parametrize(
    ("ops", "plain"),
    [
        (
            [
                {"insert": "x"},
                {"insert": "(nota)", "attributes": {"italic": True}},
                {"insert": "y\n"},
            ],
            "x(nota)y\n",
        ),
        ([{"insert": "prezzo"}, {"insert": "!", "attributes": {"bold": True}}, _NL], "prezzo!\n"),
        ([{"insert": "a"}, {"insert": "_b_", "attributes": {"italic": True}}, _NL], "a_b_\n"),
    ],
    ids=["corsivo-tra-parentesi", "grassetto-punteggiatura", "corsivo-trattini"],
)
def test_emphasis_that_markdown_cannot_hold_is_lost_not_written(
    ops: list[dict[str, Any]], plain: str
) -> None:
    text, lost = delta_to_markdown(json.dumps(ops))
    assert lost is True
    assert _plain(text) == plain


# criterio: 15-C37
def test_emphasis_next_to_letters_is_kept() -> None:
    ops = [{"insert": "x"}, {"insert": "nota", "attributes": {"italic": True}}, {"insert": "y\n"}]
    text, lost = delta_to_markdown(json.dumps(ops))
    assert lost is False
    assert _ops(text) == ops


# criterio: 15-C36
def test_indented_code_stays_literal_with_its_indentation() -> None:
    assert _plain("testo\n\n    codice\n      due") == "testo\n\n    codice\n      due\n"


# criterio: 15-C37
def test_indented_line_never_becomes_a_code_block() -> None:
    ops = [{"insert": "intro\n\n    rientrato *x*\n"}]
    text, _ = delta_to_markdown(json.dumps(ops))
    assert _plain(text) == "intro\n\nrientrato *x*\n"


# criterio: 15-C37
@pytest.mark.parametrize("indent", ["abc", -1, True, 1.5, None])
def test_invalid_indent_is_lost_not_an_error(indent: object) -> None:
    ops = [{"insert": "x"}, _line({"list": "bullet", "indent": indent})]
    text, lost = delta_to_markdown(json.dumps(ops))
    assert text == "- x"
    assert lost is (indent is not None)


# criterio: 15-C37
def test_empty_list_item_survives_the_round_trip() -> None:
    # Due righe dell'elenco di seguito: un solo inserimento "\n\n", come le unisce Quill.
    ops = [
        {"insert": "a"},
        {"insert": "\n\n", "attributes": {"list": "bullet"}},
        {"insert": "b"},
        _line({"list": "bullet"}),
    ]
    text, lost = delta_to_markdown(json.dumps(ops))
    assert lost is False
    assert _ops(text) == ops


# criterio: 15-C37
def test_empty_quote_line_survives_the_round_trip() -> None:
    ops = [
        {"insert": "a"},
        {"insert": "\n\n", "attributes": {"blockquote": True}},
        {"insert": "b"},
        _line({"blockquote": True}),
    ]
    text, lost = delta_to_markdown(json.dumps(ops))
    assert lost is False
    assert _ops(text) == ops


# criterio: 15-C37
def test_blank_line_between_list_items_is_lost() -> None:
    ops = [{"insert": "a"}, _line({"list": "ordered"}), _NL, {"insert": "b"}]
    ops.append(_line({"list": "ordered"}))
    _, lost = delta_to_markdown(json.dumps(ops))
    assert lost is True


# --- titoli in grassetto (ADR 0007) ------------------------------------------------------

_BOLD = {"bold": True}

# Markdown → ops attese → Markdown riletto.
_HEADINGS: list[tuple[str, str, list[dict[str, Any]], str]] = [
    ("titolo-1", "# Titolo", [{"insert": "Titolo", "attributes": _BOLD}, _NL], "**Titolo**"),
    ("titolo-2", "## Titolo", [{"insert": "Titolo", "attributes": _BOLD}, _NL], "**Titolo**"),
    ("titolo-3", "### Titolo", [{"insert": "Titolo", "attributes": _BOLD}, _NL], "**Titolo**"),
    ("titolo-6", "###### Titolo", [{"insert": "Titolo", "attributes": _BOLD}, _NL], "**Titolo**"),
    (
        "titolo-con-formattazione",
        "## Un *corsivo* e `codice`",
        [
            {"insert": "Un ", "attributes": _BOLD},
            {"insert": "corsivo", "attributes": {"bold": True, "italic": True}},
            {"insert": " e ", "attributes": _BOLD},
            {"insert": "codice", "attributes": {"bold": True, "code": True}},
            _NL,
        ],
        "**Un *corsivo* e `codice`**",
    ),
    (
        "titolo-e-paragrafo",
        "# Titolo\nTesto.",
        [{"insert": "Titolo", "attributes": _BOLD}, {"insert": "\nTesto.\n"}],
        "**Titolo**\nTesto.",
    ),
]


# criterio: 15-C36
# criterio: 17-C05
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [(markdown, ops) for _, markdown, ops, _ in _HEADINGS],
    ids=[case_id for case_id, _, _, _ in _HEADINGS],
)
def test_headings_become_bold_lines(markdown: str, expected: list[dict[str, Any]]) -> None:
    ops = _ops(markdown)
    assert ops == expected
    assert all("header" not in (op.get("attributes") or {}) for op in ops)


# criterio: 15-C37
# criterio: 17-C06
@pytest.mark.parametrize(
    ("markdown", "back"),
    [(markdown, back) for _, markdown, _, back in _HEADINGS],
    ids=[case_id for case_id, _, _, _ in _HEADINGS],
)
def test_headings_come_back_as_bold_lines_and_stay_stable(markdown: str, back: str) -> None:
    delta = markdown_to_delta(markdown)
    text, lost = delta_to_markdown(delta)
    assert text == back
    assert lost is False
    assert markdown_to_delta(text) == delta


# criterio: 15-C36
# criterio: 17-C08
def test_blank_line_after_a_heading_adds_no_empty_line() -> None:
    # Il testo del post 24334: righe vuote dopo i titoli e dopo gli elenchi, resa uguale.
    markdown = (
        "## Cosa è stato fatto\n\n- uno\n- due\n\n## Da fare\n\n- tre\n\n## Riferimenti\n\nTesto."
    )
    assert _ops(markdown) == [
        {"insert": "Cosa è stato fatto", "attributes": _BOLD},
        {"insert": "\nuno"},
        _line({"list": "bullet"}),
        {"insert": "due"},
        _line({"list": "bullet"}),
        {"insert": "Da fare", "attributes": _BOLD},
        {"insert": "\ntre"},
        _line({"list": "bullet"}),
        {"insert": "Riferimenti", "attributes": _BOLD},
        {"insert": "\nTesto.\n"},
    ]


# criterio: 17-C08
def test_blank_line_between_two_headings_adds_no_empty_line() -> None:
    assert _ops("# Uno\n\n## Due") == [
        {"insert": "Uno", "attributes": _BOLD},
        _NL,
        {"insert": "Due", "attributes": _BOLD},
        _NL,
    ]


# criterio: 15-C36
# criterio: 17-C08
def test_blank_lines_between_paragraphs_stay() -> None:
    assert _ops("**Grassetto**\n\nTesto.") == [
        {"insert": "Grassetto", "attributes": _BOLD},
        {"insert": "\n\nTesto.\n"},
    ]


# criterio: 15-C37
# criterio: 17-C07
@pytest.mark.parametrize(("level", "marker"), [(1, "#"), (2, "##")])
def test_header_read_from_interacta_is_still_a_heading(level: int, marker: str) -> None:
    ops = [{"insert": "Titolo"}, _line({"header": level}), {"insert": "Testo.\n"}]
    text, lost = delta_to_markdown(json.dumps(ops))
    assert text == f"{marker} Titolo\nTesto."
    assert lost is False


# --- correzioni della revisione del codice (ADR 0007) ------------------------------------


# criterio: 15-C36
# criterio: 17-C09
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        (
            "- # Urgente",
            [{"insert": "Urgente", "attributes": _BOLD}, _line({"list": "bullet"})],
        ),
        (
            "- uno\n  - ## Due",
            [
                {"insert": "uno"},
                _line({"list": "bullet"}),
                {"insert": "Due", "attributes": _BOLD},
                _line({"list": "bullet", "indent": 1}),
            ],
        ),
        (
            "> # Titolo",
            [{"insert": "Titolo", "attributes": _BOLD}, _line({"blockquote": True})],
        ),
    ],
    ids=["in-voce", "in-voce-annidata", "in-citazione"],
)
def test_heading_inside_a_list_or_quote_keeps_its_line(
    markdown: str, expected: list[dict[str, Any]]
) -> None:
    assert _ops(markdown) == expected
    text, lost = delta_to_markdown(json.dumps(expected))
    assert lost is False
    assert _ops(text) == expected


# criterio: 15-C36
# criterio: 17-C08
def test_blank_line_after_a_heading_stays_before_indented_code() -> None:
    assert _ops("## Titolo\n\n    codice") == [
        {"insert": "Titolo", "attributes": _BOLD},
        {"insert": "\n\n    codice\n"},
    ]


# criterio: 15-C37
# criterio: 17-C10
def test_stripped_indentation_is_lost_formatting() -> None:
    ops = [{"insert": "intro\n\n    rientrato\n"}]
    text, lost = delta_to_markdown(json.dumps(ops))
    assert text == "intro\n\nrientrato"
    assert lost is True


# criterio: 17-C07
def test_header_zero_is_an_absent_attribute() -> None:
    """Un attributo falsy è un attributo tolto (convenzione di Quill): nessuna perdita."""
    ops = [{"insert": "Titolo"}, _line({"header": 0}), _NL]
    assert delta_to_markdown(json.dumps(ops)) == ("Titolo", False)


# criterio: 15-C37
# criterio: 17-C07
@pytest.mark.parametrize("level", [3, 4, 6])
def test_header_of_any_level_reads_as_a_heading(level: int) -> None:
    ops = [{"insert": "Titolo"}, _line({"header": level}), {"insert": "Testo.\n"}]
    text, lost = delta_to_markdown(json.dumps(ops))
    assert text == f"{'#' * level} Titolo\nTesto."
    assert lost is False


# --- indirizzi nudi (spec 23) ------------------------------------------------------------------

_URL = "https://esempio.it/a"


# Dove un indirizzo non è nudo il delta resta quello di prima della spec 23.
# criterio: 23-C04
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        (
            f"Vedi `{_URL}` qui",
            [
                {"insert": "Vedi "},
                {"insert": _URL, "attributes": {"code": True}},
                {"insert": " qui\n"},
            ],
        ),
        (f"```\n{_URL}\n```", [{"insert": f"```\n{_URL}\n```\n"}]),
        (f"```{_URL}\nx\n```", [{"insert": f"```{_URL}\nx\n```\n"}]),
        (f"testo\n\n    {_URL}", [{"insert": f"testo\n\n    {_URL}\n"}]),
        (f"![foto]({_URL}.png)", [{"insert": f"![foto]({_URL}.png)\n"}]),
        (f"![{_URL}](b.png)", [{"insert": f"![{_URL}](b.png)\n"}]),
        (f'Un <a href="{_URL}">x</a>', [{"insert": f'Un <a href="{_URL}">x</a>\n'}]),
        (f"<div>\n{_URL}\n</div>", [{"insert": f"<div>\n{_URL}\n</div>\n"}]),
        ("nome@esempio.it", [{"insert": "nome@esempio.it\n"}]),
        ("nome@www.esempio.it", [{"insert": "nome@www.esempio.it\n"}]),
        (f"[testo]({_URL})", [{"insert": "testo", "attributes": {"link": _URL}}, _NL]),
        (
            f"[{_URL}](https://b.example.com)",
            [{"insert": _URL, "attributes": {"link": "https://b.example.com"}}, _NL],
        ),
        (
            "[www.esempio.it](https://b.example.com)",
            [{"insert": "www.esempio.it", "attributes": {"link": "https://b.example.com"}}, _NL],
        ),
        (f"<{_URL}>", [{"insert": _URL, "attributes": {"link": _URL}}, _NL]),
    ],
    ids=[
        "codice-in-linea",
        "blocco-di-codice",
        "intestazione-del-blocco",
        "codice-rientrato",
        "immagine",
        "testo-dell-immagine",
        "html-in-linea",
        "html-a-blocco",
        "email",
        "email-www",
        "link",
        "link-con-indirizzo-nel-testo",
        "link-con-www-nel-testo",
        "link-tra-angolari",
    ],
)
def test_address_that_is_not_bare_keeps_its_delta(
    markdown: str, expected: list[dict[str, Any]]
) -> None:
    assert _ops(markdown) == expected


def _link(text: str, url: str | None = None, **attributes: bool) -> dict[str, Any]:
    return {"insert": text, "attributes": {**attributes, "link": url or text}}


# criterio: 23-C01
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        (_URL, [_link(_URL), _NL]),
        ("http://esempio.it", [_link("http://esempio.it"), _NL]),
        (f"Vedi {_URL} qui", [{"insert": "Vedi "}, _link(_URL), {"insert": " qui\n"}]),
        (
            f"{_URL} e http://b.example.com",
            [_link(_URL), {"insert": " e "}, _link("http://b.example.com"), _NL],
        ),
        (f"uno\n{_URL}\ndue", [{"insert": "uno\n"}, _link(_URL), {"insert": "\ndue\n"}]),
        (f"**{_URL}**", [_link(_URL, bold=True), _NL]),
        (
            f"**vedi {_URL} qui**",
            [
                {"insert": "vedi ", "attributes": _BOLD},
                _link(_URL, bold=True),
                {"insert": " qui", "attributes": _BOLD},
                _NL,
            ],
        ),
        (f"*{_URL}*", [_link(_URL, italic=True), _NL]),
        (f"_{_URL}_", [_link(_URL, italic=True), _NL]),
        (f"## {_URL}", [_link(_URL, bold=True), _NL]),
        (f"- {_URL}", [_link(_URL), _line({"list": "bullet"})]),
        (f"> {_URL}", [_link(_URL), _line({"blockquote": True})]),
        ("HTTPS://Esempio.it", [_link("HTTPS://Esempio.it"), _NL]),
        ("https://esempio.it/__init__.py", [_link("https://esempio.it/__init__.py"), _NL]),
        ("https://esempio.it/_a_/b_c_d", [_link("https://esempio.it/_a_/b_c_d"), _NL]),
        ("https://esempio.it/?a=1&b=2#c", [_link("https://esempio.it/?a=1&b=2#c"), _NL]),
        ("https://esempio.it/a\\_b\\*c", [_link("https://esempio.it/a_b*c"), _NL]),
        (
            "https://esempio.it/a*b*c",
            [
                _link("https://esempio.it/a"),
                {"insert": "b", "attributes": {"italic": True}},
                {"insert": "c\n"},
            ],
        ),
    ],
    ids=[
        "solo",
        "http",
        "in-mezzo",
        "due-nella-riga",
        "riga-a-se",
        "grassetto",
        "in-un-tratto-grassetto",
        "corsivo-asterisco",
        "corsivo-trattino-basso",
        "titolo",
        "elenco",
        "citazione",
        "maiuscole",
        "doppio-trattino-basso",
        "trattini-bassi",
        "query",
        "escape",
        "coppia-di-asterischi",
    ],
)
def test_bare_address_becomes_a_link(markdown: str, expected: list[dict[str, Any]]) -> None:
    assert _ops(markdown) == expected


# criterio: 23-C02
def test_www_address_links_to_https() -> None:
    assert _ops("Vedi www.esempio.it/a qui") == [
        {"insert": "Vedi "},
        _link("www.esempio.it/a", "https://www.esempio.it/a"),
        {"insert": " qui\n"},
    ]


# criterio: 23-C02
# criterio: 23-C04
@pytest.mark.parametrize(
    "text",
    [
        "www.esempio",
        "www.esempio.",
        "www.",
        "https://",
        "http://.",
        "ftp://esempio.it",
        "xhttps://esempio.it",
        "a@https://esempio.it",
    ],
)
def test_incomplete_address_stays_text(text: str) -> None:
    assert _ops(text) == [{"insert": f"{text}\n"}]


# criterio: 23-C04
def test_address_glued_to_a_word_stays_text_across_formatting() -> None:
    assert _ops("**nome**www.esempio.it") == [
        {"insert": "nome", "attributes": _BOLD},
        {"insert": "www.esempio.it\n"},
    ]


# criterio: 23-C03
@pytest.mark.parametrize(
    ("markdown", "address", "tail"),
    [
        *[(f"{_URL}{mark}", _URL, mark) for mark in ".,;:!?\"'"],
        (f"{_URL}...", _URL, "..."),
        (f"{_URL})", _URL, ")"),
        (f"{_URL}).", _URL, ")."),
        (f"{_URL}]", _URL, "]"),
        (f"{_URL}_(b)", f"{_URL}_(b)", ""),
        (f"{_URL}_(b).", f"{_URL}_(b)", "."),
        (f"{_URL}_(b))", f"{_URL}_(b)", ")"),
        (f"{_URL}?x=[1]", f"{_URL}?x=[1]", ""),
        (f"{_URL}.html", f"{_URL}.html", ""),
        ("https://esempio.it.", "https://esempio.it", "."),
    ],
)
def test_trailing_punctuation_stays_out_of_the_link(markdown: str, address: str, tail: str) -> None:
    assert _ops(markdown) == [_link(address), {"insert": f"{tail}\n"}]


# criterio: 23-C03
def test_address_in_parentheses_leaves_them_out() -> None:
    assert _ops(f"(vedi {_URL})") == [
        {"insert": "(vedi "},
        _link(_URL),
        {"insert": ")\n"},
    ]


# criterio: 23-C03
@pytest.mark.parametrize(
    "tail", ["\u201d", "\u2019", "»", "\u203a", "“", "…", "”.", "»).", "\u2019,"]
)
def test_typographic_punctuation_stays_out_of_the_link(tail: str) -> None:
    assert _ops(f"{_URL}{tail} qui") == [_link(_URL), {"insert": f"{tail} qui\n"}]


# criterio: 23-C01
@pytest.mark.parametrize("tail", [".", ", poi", ";", ":", "!", "?", "...", "”", ")."])
@pytest.mark.parametrize(("marker", "name"), [("_", "italic"), ("__", "bold")])
def test_underscore_emphasis_closes_before_punctuation(marker: str, name: str, tail: str) -> None:
    """Un ``_`` finale seguito da punteggiatura chiude l'enfasi, non fa parte dell'indirizzo."""
    assert _ops(f"{marker}vedi {_URL}{marker}{tail}") == [
        {"insert": "vedi ", "attributes": {name: True}},
        _link(_URL, **{name: True}),
        {"insert": f"{tail}\n"},
    ]


# criterio: 23-C01
@pytest.mark.parametrize("address", [f"{_URL}_", f"{_URL}_.html", f"{_URL}_,b", f"{_URL}__"])
def test_underscore_without_emphasis_stays_in_the_link(address: str) -> None:
    assert _ops(f"{address}. Poi") == [_link(address), {"insert": ". Poi\n"}]


# criterio: 23-C01
@pytest.mark.parametrize("second", ["http://b.example.com", "HTTPS://b.example.com", "www.b.it"])
@pytest.mark.parametrize("separator", [",", ";", "|"])
def test_adjacent_addresses_are_two_links(separator: str, second: str) -> None:
    target = second if "://" in second else f"https://{second}"
    assert _ops(f"{_URL}{separator}{second}") == [
        _link(_URL),
        {"insert": separator},
        {"insert": second, "attributes": {"link": target}},
        _NL,
    ]


# criterio: 23-C03
def test_table_bar_ends_the_link() -> None:
    assert _ops(f"|{_URL}|nome|") == [{"insert": "|"}, _link(_URL), {"insert": "|nome|\n"}]


# criterio: 23-C03
@pytest.mark.parametrize("address", [f"{_URL},b;c", f"{_URL}?u=https://b.it"])
def test_separators_inside_one_address_stay_in_the_link(address: str) -> None:
    assert _ops(address) == [_link(address), _NL]


# criterio: 23-C03
@pytest.mark.parametrize("mark", [")", "]", ".", "_"])
def test_long_tail_is_trimmed_in_linear_time(mark: str) -> None:
    """Con un tempo quadratico 300.000 parentesi richiedono una quindicina di secondi."""
    start = time.perf_counter()
    _ops(f"{_URL}{mark * 300_000}")
    assert time.perf_counter() - start < 5  # noqa: PLR2004


# criterio: 23-C05
@pytest.mark.parametrize(
    "address",
    [
        _URL,
        "www.esempio.it/a",
        "https://esempio.it/__init__.py",
        "https://esempio.it/_a_/b_c",
        "https://esempio.it/a*b*c",
        "https://esempio.it/?a=1&b=2",
        "https://esempio.it/?a=1&copy=2",
        "https://esempio.it/?x=[1]",
        "https://esempio.it/a\\b",
        "https://esempio.it/`a`",
        "https://esempio.it/a_(b)",
        "https://esempio.it/a_",
    ],
)
@pytest.mark.parametrize("attributes", [{}, _BOLD, {"italic": True}], ids=["", "b", "i"])
def test_plain_address_reads_without_loss_and_rewrites_as_a_link(
    address: str, attributes: dict[str, Any]
) -> None:
    """Un indirizzo scritto come testo prima della spec 23 si legge senza perdite e, riscritto,
    è un link con testo e destinazione esatti."""
    op: dict[str, Any] = {"insert": address}
    if attributes:
        op["attributes"] = attributes
    ops = [{"insert": "Vedi "}, op, {"insert": " qui\n"}]
    text, lost = delta_to_markdown(json.dumps({"ops": ops}))
    assert lost is False
    url = address if address.startswith("http") else f"https://{address}"
    assert _ops(text) == [
        {"insert": "Vedi "},
        _link(address, url, **attributes),
        {"insert": " qui\n"},
    ]


# criterio: 23-C05
def test_plain_address_next_to_bold_text_reads_without_loss() -> None:
    ops = [
        {"insert": f"{_URL}/"},
        {"insert": "nome", "attributes": _BOLD},
        {"insert": " qui\n"},
    ]
    text, lost = delta_to_markdown(json.dumps({"ops": ops}))
    assert lost is False
    assert _ops(text) == [_link(f"{_URL}/"), *ops[1:]]


# criterio: 23-C05
@pytest.mark.parametrize("address", [_URL, "https://esempio.it/_a_?b=1&c=2"])
def test_link_with_its_address_as_text_survives_the_round_trip(address: str) -> None:
    ops = [_link(address), _NL]
    text, lost = delta_to_markdown(json.dumps({"ops": ops}))
    assert lost is False
    assert _ops(text) == ops


# --- schemi dei link (spec 25) -----------------------------------------------------------------


def _linked_text(ops: list[dict[str, Any]]) -> list[str]:
    return [op["insert"] for op in ops if "link" in op.get("attributes", {})]


def _text(ops: list[dict[str, Any]]) -> str:
    return "".join(op["insert"] for op in ops)


# criterio: 25-C01
@pytest.mark.parametrize(
    ("markdown", "text", "url"),
    [
        ("[x](http://esempio.it/a)", "x", "http://esempio.it/a"),
        ("[x](HTTPS://Esempio.it)", "x", "HTTPS://Esempio.it"),
        ("[x](mailto:nome@esempio.it)", "x", "mailto:nome@esempio.it"),
        ("[x](MailTo:nome@esempio.it)", "x", "MailTo:nome@esempio.it"),
        ("[x](https://esempio.it/a:b?c=d:e)", "x", "https://esempio.it/a:b?c=d:e"),
        ("<http://esempio.it>", "http://esempio.it", "http://esempio.it"),
        ("<nome@esempio.it>", "nome@esempio.it", "mailto:nome@esempio.it"),
        ("<mailto:nome@esempio.it>", "mailto:nome@esempio.it", "mailto:nome@esempio.it"),
        ("[x][r]\n\n[r]: https://esempio.it/a", "x", "https://esempio.it/a"),
    ],
)
def test_allowed_scheme_becomes_a_link(markdown: str, text: str, url: str) -> None:
    assert _ops(markdown) == [_link(text, url), _NL]


_FORBIDDEN = [
    "javascript:alert(1)",
    "data:text/html,hi",
    "vbscript:a",
    "file:///etc/hosts",
    "ftp://esempio.it/a",
    "tel:+39051000000",
]


# criterio: 25-C02
@pytest.mark.parametrize("url", _FORBIDDEN)
def test_other_schemes_stay_literal_text(url: str) -> None:
    assert _ops(f"[testo]({url})") == [{"insert": f"[testo]({url})\n"}]
    assert _ops(f"<{url}>") == [{"insert": f"<{url}>\n"}]
    assert _ops(f"[testo][r]\n\n[r]: {url}") == [{"insert": f"[testo]({url})\n"}]


# criterio: 25-C03
@pytest.mark.parametrize(
    "url",
    [
        "JaVaScRiPt:a",
        "javascript&colon;a",
        "&#106;avascript:a",
        "&amp;#106;avascript:a",
        "javascript&amp;colon;a",
        "%6Aavascript:a",
        "javascript%3Aa",
        "java&#9;script:a",
        "java&#10;script:a",
        "&#1;javascript:a",
        "<java script:a>",
        "<java\tscript:a>",
        "<\x01javascript:a>",
        "\u00a0javascript:a",
        "\u200bjavascript:a",
        "\\javascript:a",
        "http\u017f:a",
        "xhttps:a",
    ],
)
def test_disguised_scheme_is_not_a_link(url: str) -> None:
    ops = _ops(f"[testo]({url})")
    assert _linked_text(ops) == []
    assert _text(ops).startswith("[testo](")


_JS = "javascript:a"


# criterio: 25-C04
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        (
            f"[uno **due** *tre* `q`]({_JS})",
            [
                {"insert": "[uno "},
                {"insert": "due", "attributes": _BOLD},
                {"insert": " "},
                {"insert": "tre", "attributes": {"italic": True}},
                {"insert": " "},
                {"insert": "q", "attributes": {"code": True}},
                {"insert": f"]({_JS})\n"},
            ],
        ),
        (
            f"**[x]({_JS})**",
            [{"insert": f"[x]({_JS})", "attributes": _BOLD}, _NL],
        ),
        (f'[x]({_JS} "titolo")', [{"insert": f'[x]({_JS} "titolo")\n'}]),
        (f"[https://a.it]({_JS})", [{"insert": f"[https://a.it]({_JS})\n"}]),
        (f"[**www.a.it**]({_JS})", None),
        (
            "[x](javascript:b('https://a.it'))",
            [{"insert": "[x](javascript:b(%27https://a.it%27))\n"}],
        ),
        (f"[![foto](b.png)]({_JS})", [{"insert": f"[![foto](b.png)]({_JS})\n"}]),
        (f"[uno\ndue]({_JS})", [{"insert": f"[uno\ndue]({_JS})\n"}]),
        (
            f"[x]({_JS}) [y]({_URL}) {_URL}",
            [
                {"insert": f"[x]({_JS}) "},
                _link("y", _URL),
                {"insert": " "},
                _link(_URL),
                _NL,
            ],
        ),
        (f"# [x]({_JS})", [{"insert": f"[x]({_JS})", "attributes": _BOLD}, _NL]),
        (f"- [x]({_JS})", [{"insert": f"[x]({_JS})"}, _line({"list": "bullet"})]),
        (f"> [x]({_JS})", [{"insert": f"[x]({_JS})"}, _line({"blockquote": True})]),
    ],
)
def test_literal_link_keeps_its_formatting_and_links_nothing(
    markdown: str, expected: list[dict[str, Any]] | None
) -> None:
    ops = _ops(markdown)
    if expected is None:
        assert _linked_text(ops) == []
    else:
        assert ops == expected


# criterio: 25-C05
@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("/post/1", "/post/1"),
        ("//esempio.it/a", "//esempio.it/a"),
        ("#sezione", "#sezione"),
        ("?q=a:b", "?q=a:b"),
        ("esempio.it/a:b", "esempio.it/a:b"),
        ("www.esempio", "www.esempio"),
        ("www.esempio.it/a", "https://www.esempio.it/a"),
        ("WWW.esempio.it", "https://WWW.esempio.it"),
    ],
)
def test_address_without_a_scheme_stays_a_link(url: str, expected: str) -> None:
    assert _ops(f"[x]({url})") == [_link("x", expected), _NL]


# criterio: 25-C05
def test_port_without_a_scheme_is_not_a_link() -> None:
    assert _ops("[x](esempio.it:8080/a)") == [{"insert": "[x](esempio.it:8080/a)\n"}]


# criterio: 25-C05
def test_empty_address_is_plain_text() -> None:
    assert _ops("[x]()") == [{"insert": "x\n"}]


# criterio: 25-C06
@pytest.mark.parametrize("attributes", [{}, _BOLD, {"italic": True}], ids=["", "b", "i"])
@pytest.mark.parametrize("url", [*_FORBIDDEN, "JavaScript:a", "esempio.it:8080/a"])
def test_saved_link_with_another_scheme_is_read_as_lost(
    url: str, attributes: dict[str, Any]
) -> None:
    ops = [{"insert": "Vedi "}, _link("testo", url, **attributes), {"insert": " qui\n"}]
    text, lost = delta_to_markdown(json.dumps({"ops": ops}))
    assert lost is True
    assert url in text
    rewritten = _ops(text)
    assert _linked_text(rewritten) == []
    assert _text(rewritten) == f"Vedi [testo]({url}) qui\n"
    # Il testo letterale, riletto, è stabile e non perde più niente.
    again, lost = delta_to_markdown(json.dumps({"ops": rewritten}))
    assert lost is False
    assert _ops(again) == rewritten


# criterio: 25-C06
def test_saved_link_whose_text_is_the_address_is_read_as_lost() -> None:
    text, lost = delta_to_markdown({"ops": [_link(_JS), _NL]})
    assert lost is True
    assert _ops(text) == [{"insert": f"<{_JS}>\n"}]


# criterio: 25-C06
def test_emphasis_next_to_a_forbidden_link_leaves_no_asterisks() -> None:
    """Un'enfasi che il Markdown non regge si toglie anche nella riga di un link non ammesso."""
    ops = [
        {"insert": "a"},
        {"insert": "(b)", "attributes": _BOLD},
        {"insert": "c "},
        _link("x", _JS),
        _NL,
    ]
    text, lost = delta_to_markdown({"ops": ops})
    assert lost is True
    assert "*" not in text
    assert _text(_ops(text)) == f"a(b)c [x]({_JS})\n"


# criterio: 25-C07
def test_saved_link_to_www_is_read_without_loss_and_rewritten_with_https() -> None:
    text, lost = delta_to_markdown({"ops": [_link("x", "www.esempio.it"), _NL]})
    assert (text, lost) == ("[x](www.esempio.it)", False)
    assert _ops(text) == [_link("x", "https://www.esempio.it"), _NL]
