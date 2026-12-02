# SPDX-License-Identifier: Apache-2.0
"""Conversione tra il Markdown degli strumenti MCP e il delta (Quill) di Interacta (spec 15).

Il modello scrive descrizioni, commenti e campi ``DELTA_AREA`` in Markdown; Interacta li vuole
come delta. Il sottoinsieme convertito è quello della spec 15: paragrafi e a capo, grassetto,
corsivo, link, elenchi puntati e numerati annidati, titoli di primo e secondo livello,
citazione, codice in linea. Tutto il resto resta testo letterale, senza errori.

Nel delta una riga è il testo fino a un ``\\n``; gli attributi di riga (titolo, elenco,
citazione) stanno su quel ``\\n``. Un a capo nel Markdown è un ``\\n`` semplice; una riga vuota
tra due blocchi è una riga vuota anche nel delta, così il ritorno al Markdown distingue un
paragrafo nuovo da un a capo.

``mistune`` (extra ``mcp``) si importa solo dentro le funzioni.
"""

from __future__ import annotations

import json
from typing import Any

Attributes = dict[str, Any]
Op = dict[str, Any]

_MAX_HEADER = 2  # titoli dal terzo livello in giù: testo letterale


class _DeltaBuilder:
    """Accumula le operazioni del delta, unendo gli inserimenti con gli stessi attributi."""

    def __init__(self) -> None:
        self.ops: list[Op] = []

    def insert(self, text: str, attributes: Attributes | None = None) -> None:
        if not text:
            return
        attrs = {key: value for key, value in (attributes or {}).items() if value}
        last = self.ops[-1] if self.ops else None
        if last is not None and last.get("attributes", {}) == attrs:
            last["insert"] += text
            return
        op: Op = {"insert": text}
        if attrs:
            op["attributes"] = attrs
        self.ops.append(op)

    def newline(self, line_attributes: Attributes | None = None) -> None:
        self.insert("\n", line_attributes)

    def ends_with_newline(self) -> bool:
        return bool(self.ops) and str(self.ops[-1]["insert"]).endswith("\n")


def _plain_text(nodes: list[dict[str, Any]]) -> str:
    """Il testo dei nodi in linea, senza formattazione (per i casi letterali)."""
    parts: list[str] = []
    for node in nodes:
        if "raw" in node:
            parts.append(str(node["raw"]))
        elif node.get("type") in {"softbreak", "linebreak"}:
            parts.append("\n")
        else:
            parts.append(_plain_text(node.get("children", [])))
    return "".join(parts)


def _inline(
    builder: _DeltaBuilder,
    nodes: list[dict[str, Any]],
    attributes: Attributes,
    line_attributes: Attributes | None,
) -> None:
    for node in nodes:
        kind = node.get("type")
        children = node.get("children", [])
        if kind == "text":
            builder.insert(str(node["raw"]), attributes)
        elif kind == "strong":
            _inline(builder, children, {**attributes, "bold": True}, line_attributes)
        elif kind == "emphasis":
            _inline(builder, children, {**attributes, "italic": True}, line_attributes)
        elif kind == "codespan":
            builder.insert(str(node["raw"]), {**attributes, "code": True})
        elif kind == "link":
            url = str(node.get("attrs", {}).get("url", ""))
            _inline(builder, children, {**attributes, "link": url}, line_attributes)
        elif kind in {"softbreak", "linebreak"}:
            builder.newline(line_attributes)
        elif kind == "image":
            alt = _plain_text(children)
            url = node.get("attrs", {}).get("url", "")
            builder.insert(f"![{alt}]({url})", attributes)
        elif "raw" in node:  # HTML in linea e ogni altro nodo con il testo originale
            builder.insert(str(node["raw"]), attributes)
        else:
            _inline(builder, children, attributes, line_attributes)


def _list_attributes(ordered: bool, depth: int) -> Attributes:
    attributes: Attributes = {"list": "ordered" if ordered else "bullet"}
    if depth:
        attributes["indent"] = depth
    return attributes


def _list(builder: _DeltaBuilder, node: dict[str, Any], depth: int) -> None:
    ordered = bool(node.get("attrs", {}).get("ordered"))
    line_attributes = _list_attributes(ordered, depth)
    for item in node.get("children", []):
        for child in item.get("children", []):
            kind = child.get("type")
            if kind == "list":
                _list(builder, child, depth + 1)
            elif kind in {"block_text", "paragraph"}:
                _inline(builder, child.get("children", []), {}, line_attributes)
                builder.newline(line_attributes)
            elif kind != "blank_line":
                _block(builder, child)


def _literal_lines(builder: _DeltaBuilder, text: str) -> None:
    builder.insert(text if text.endswith("\n") else text + "\n")


def _block(builder: _DeltaBuilder, node: dict[str, Any]) -> None:  # noqa: PLR0912
    kind = node.get("type")
    children = node.get("children", [])
    if kind == "paragraph":
        _inline(builder, children, {}, None)
        builder.newline()
    elif kind == "heading":
        level = int(node.get("attrs", {}).get("level", 1))
        if level <= _MAX_HEADER:
            header = {"header": level}
            _inline(builder, children, {}, header)
            builder.newline(header)
        else:
            _literal_lines(builder, "#" * level + " " + _plain_text(children))
    elif kind == "blank_line":
        builder.newline()
    elif kind == "list":
        _list(builder, node, 0)
    elif kind == "block_quote":
        quote = {"blockquote": True}
        for child in children:
            if child.get("type") == "paragraph":
                _inline(builder, child.get("children", []), {}, quote)
                builder.newline(quote)
            elif child.get("type") != "blank_line":
                _block(builder, child)
    elif kind == "block_code":
        info = node.get("attrs", {}).get("info") or ""
        code = str(node.get("raw", ""))
        if code and not code.endswith("\n"):
            code += "\n"
        marker = str(node.get("marker") or "```")
        _literal_lines(builder, f"{marker}{info}\n{code}{marker}")
    elif kind == "thematic_break":
        _literal_lines(builder, "---")
    elif "raw" in node:  # HTML a blocco e ogni altro blocco con il testo originale
        _literal_lines(builder, str(node["raw"]))
    else:
        _inline(builder, children, {}, None)
        if not builder.ends_with_newline():
            builder.newline()


def _strip_blank_lines(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    start, end = 0, len(nodes)
    while start < end and nodes[start].get("type") == "blank_line":
        start += 1
    while end > start and nodes[end - 1].get("type") == "blank_line":
        end -= 1
    return nodes[start:end]


def markdown_to_delta(text: str) -> str:
    """Il Markdown ``text`` come delta di Interacta: stringa JSON ``{"ops": [...]}``.

    Il delta finisce sempre con ``\\n``; un testo vuoto o di soli spazi è il delta di una riga
    vuota.
    """
    import mistune  # noqa: PLC0415 - extra ``mcp``, importato solo quando serve

    parse = mistune.create_markdown(renderer=None)
    nodes: list[dict[str, Any]] = parse(text.strip("\n") if text.strip() else "")  # type: ignore[assignment]
    builder = _DeltaBuilder()
    for node in _strip_blank_lines(nodes):
        _block(builder, node)
    if not builder.ends_with_newline():
        builder.newline()
    return json.dumps({"ops": builder.ops}, ensure_ascii=False)
