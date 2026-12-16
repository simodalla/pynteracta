# SPDX-License-Identifier: Apache-2.0
"""Conversione tra il Markdown degli strumenti MCP e il delta (Quill) di Interacta (spec 15).

Il modello scrive descrizioni, commenti e campi ``DELTA_AREA`` in Markdown; Interacta li vuole
come delta. Il sottoinsieme convertito è quello della spec 15: paragrafi e a capo, grassetto,
corsivo, link, elenchi puntati e numerati annidati, titoli, citazione, codice in linea. Tutto il
resto resta testo letterale, senza errori.

Un indirizzo nudo (``http://``, ``https://``, ``www.``) diventa un link (spec 23), in due tempi:
una regola di ``mistune`` lo protegge, così i ``_`` al suo interno non sono corsivo, e il link si
crea poi sulle operazioni del delta, dove gli escape sono risolti e si sa che cosa è codice, link
o testo letterale.

Un link esplicito resta un link solo con uno schema ``http``, ``https`` o ``mailto``, o senza schema
(spec 25): con ogni altro, come ``javascript:``, è testo letterale.

I titoli, di ogni livello, diventano righe in grassetto e non l'attributo ``header``, che
l'editor web di Interacta perde alla prima modifica (ADR 0007); una riga vuota subito dopo un
titolo non diventa una riga vuota del delta, come quella dopo un elenco, che il Markdown non
conserva, tranne davanti al codice rientrato. In lettura ``header`` dal primo al sesto livello
torna come ``#`` … ``######``.

Nel delta una riga è il testo fino a un ``\\n``; gli attributi di riga (titolo, elenco,
citazione) stanno su quel ``\\n``. Un a capo nel Markdown è un ``\\n`` semplice; una riga vuota
tra due blocchi è una riga vuota anche nel delta, così il ritorno al Markdown distingue un
paragrafo nuovo da un a capo.

``mistune`` (extra ``mcp``) si importa solo dentro le funzioni.
"""

from __future__ import annotations

import functools
import html
import itertools
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote

Attributes = dict[str, Any]
Op = dict[str, Any]

_PREFIX = r"(?:[hH][tT][tT][pP][sS]?://|[wW][wW][wW]\.)"
# Una virgola o un punto e virgola attaccati a un altro indirizzo separano due link.
_NOT_SEPARATOR = rf"(?![,;]{_PREFIX})"
# Protezione di un indirizzo nudo nel Markdown: si ferma a ciò che può essere formattazione. I
# ``_`` finali, che possono chiudere un'enfasi, li lascia fuori ``_parse_bare_address``.
_BARE_ADDRESS = rf"{_PREFIX}(?:\\[^\w\s]|{_NOT_SEPARATOR}[^\s<|\\*`\[\]()!])*"
_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")
# Un indirizzo intero nel testo già convertito, coda compresa.
_ADDRESS = re.compile(
    r"(?<![\w@/.\-])(?:https?://(?=[^\W_])|www\.(?=[\w\-]+\.\w))"
    rf"(?:{_NOT_SEPARATOR}[^\s<|])+",
    re.IGNORECASE,
)
_GLUED = re.compile(r"[\w@/.\-]")  # prima di un indirizzo: fa parte di una parola o di un'email
# Comprende le virgolette tipografiche che chiudono, anche alla tedesca, e i puntini di sospensione.
_TRAILING = ".,;:!?\"'\u201d\u2019\u201c\u00bb\u203a\u2026"
_CLOSING = {")": "(", "]": "["}

# Un elenco di ammessi e non di vietati: ciò che non è previsto non diventa un link.
_LINK_SCHEMES = frozenset({"http", "https", "mailto"})
_WWW = re.compile(r"www\.(?=[\w\-]+\.\w)", re.IGNORECASE)

_MAX_HEADER = 6  # in lettura, ``header`` oltre il sesto livello: formattazione persa


def _valid_header(header: object) -> bool:
    """Un ``header`` valido in lettura: un intero da 1 a ``_MAX_HEADER``, non un booleano."""
    return isinstance(header, int) and not isinstance(header, bool) and 1 <= header <= _MAX_HEADER


class _DeltaBuilder:
    """Accumula le operazioni del delta, unendo gli inserimenti con gli stessi attributi.

    Il testo letterale (codice, immagini, HTML) resta in operazioni separate, perché lì un
    indirizzo non diventa un link.
    """

    def __init__(self) -> None:
        self.ops: list[Op] = []
        self._literal: list[bool] = []

    def insert(
        self, text: str, attributes: Attributes | None = None, *, literal: bool = False
    ) -> None:
        if not text:
            return
        attrs = {key: value for key, value in (attributes or {}).items() if value}
        if (
            self.ops
            and self._literal[-1] == literal
            and self.ops[-1].get("attributes", {}) == attrs
        ):
            self.ops[-1]["insert"] += text
            return
        op: Op = {"insert": text}
        if attrs:
            op["attributes"] = attrs
        self.ops.append(op)
        self._literal.append(literal)

    def linked(self) -> list[Op]:
        """Le operazioni con gli indirizzi nudi come link, unite dove gli attributi coincidono."""
        out = _DeltaBuilder()
        previous = ""
        for op, literal in zip(self.ops, self._literal, strict=True):
            text: str = op["insert"]
            attributes: Attributes = op.get("attributes", {})
            if literal or "link" in attributes or "code" in attributes:
                out.insert(text, attributes)
            else:
                _insert_with_links(out, text, attributes, previous)
            previous = text[-1]
        return out.ops

    def newline(self, line_attributes: Attributes | None = None) -> None:
        self.insert("\n", line_attributes)

    def ends_with_newline(self) -> bool:
        return bool(self.ops) and str(self.ops[-1]["insert"]).endswith("\n")


def _trim_address(address: str) -> str:
    """L'indirizzo senza la punteggiatura finale né le parentesi chiuse senza la loro aperta."""
    # Le parentesi si contano una volta sola: una coda lunga non deve costare tempo quadratico.
    unmatched = {
        closing: address.count(closing) - address.count(opening)
        for closing, opening in _CLOSING.items()
    }
    end = len(address)
    while end:
        last = address[end - 1]
        if unmatched.get(last, 0) > 0:
            unmatched[last] -= 1
        elif last not in _TRAILING:
            break
        end -= 1
    return address[:end]


def _insert_with_links(
    out: _DeltaBuilder, text: str, attributes: Attributes, previous: str
) -> None:
    """Inserisce ``text`` con un link per ogni indirizzo nudo.

    ``previous`` è il carattere che precede ``text`` nel delta: un indirizzo attaccato a una
    parola o a un'email non è un link, neanche se la parola ha un'altra formattazione.
    """
    position = 0
    for match in _ADDRESS.finditer(text):
        address = _trim_address(match.group())
        if not _ADDRESS.fullmatch(address) or (match.start() == 0 and _GLUED.match(previous)):
            continue
        out.insert(text[position : match.start()], attributes)
        url = address if "://" in address[:8] else f"https://{address}"
        out.insert(address, {**attributes, "link": url})
        position = match.start() + len(address)
    out.insert(text[position:], attributes)


def _allowed_link(url: str) -> bool:
    """Dice se ``url`` può essere la destinazione di un link: schema ammesso o nessuno schema.

    Lo schema si cerca con la codifica ``%`` e le entità già risolte, e deve essere esatto: uno
    spazio o un carattere di controllo lo rende non ammesso.
    """
    head = re.split(r"[/?#]", html.unescape(unquote(url)), maxsplit=1)[0]
    scheme, colon, _ = head.partition(":")
    return not colon or scheme.lower() in _LINK_SCHEMES


def _link_url(url: str) -> str:
    """La destinazione da scrivere: ``www.`` prende ``https://``, come negli indirizzi nudi."""
    return f"https://{url}" if _WWW.match(url) else url


def _literal_link(text: str, url: str, title: str | None = None) -> tuple[str, str]:
    """Ciò che sta prima e dopo ``text`` in un link non ammesso, scritto come testo letterale."""
    if title:
        return "[", f']({url} "{title}")'
    if unquote(text) == unquote(url):
        return "<", ">"
    return "[", f"]({url})"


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
    *,
    literal: bool = False,
) -> None:
    """Converte i nodi in linea; ``literal`` vale dentro un link non ammesso, scritto come testo."""
    for node in nodes:
        kind = node.get("type")
        children = node.get("children", [])
        if kind in {"text", "bare_address"}:
            builder.insert(str(node["raw"]), attributes, literal=literal)
        elif kind == "strong":
            _inline(
                builder, children, {**attributes, "bold": True}, line_attributes, literal=literal
            )
        elif kind == "emphasis":
            _inline(
                builder, children, {**attributes, "italic": True}, line_attributes, literal=literal
            )
        elif kind == "codespan":
            builder.insert(str(node["raw"]), {**attributes, "code": True}, literal=literal)
        elif kind == "link":
            target = node.get("attrs", {})
            url = str(target.get("url", ""))
            if _allowed_link(url):
                linked = {**attributes, "link": _link_url(url)}
                _inline(builder, children, linked, line_attributes, literal=literal)
                continue
            before, after = _literal_link(_plain_text(children), url, target.get("title"))
            builder.insert(before, attributes, literal=True)
            _inline(builder, children, attributes, line_attributes, literal=True)
            builder.insert(after, attributes, literal=True)
        elif kind in {"softbreak", "linebreak"}:
            builder.newline(line_attributes)
        elif kind == "image":
            alt = _plain_text(children)
            url = node.get("attrs", {}).get("url", "")
            builder.insert(f"![{alt}]({url})", attributes, literal=True)
        elif "raw" in node:  # HTML in linea e ogni altro nodo con il testo originale
            builder.insert(str(node["raw"]), attributes, literal=True)
        else:
            _inline(builder, children, attributes, line_attributes, literal=literal)


def _heading(
    builder: _DeltaBuilder, node: dict[str, Any], line_attributes: Attributes | None
) -> None:
    """Un titolo come riga in grassetto, con gli attributi della riga che lo contiene (ADR 0007)."""
    _inline(builder, node.get("children", []), {"bold": True}, line_attributes)
    builder.newline(line_attributes)


def _list_attributes(ordered: bool, depth: int) -> Attributes:
    attributes: Attributes = {"list": "ordered" if ordered else "bullet"}
    if depth:
        attributes["indent"] = depth
    return attributes


def _list(builder: _DeltaBuilder, node: dict[str, Any], depth: int) -> None:
    ordered = bool(node.get("attrs", {}).get("ordered"))
    line_attributes = _list_attributes(ordered, depth)
    for item in node.get("children", []):
        if not item.get("children"):  # voce vuota: una riga vuota dell'elenco
            builder.newline(line_attributes)
        for child in item.get("children", []):
            kind = child.get("type")
            if kind == "list":
                _list(builder, child, depth + 1)
            elif kind in {"block_text", "paragraph"}:
                _inline(builder, child.get("children", []), {}, line_attributes)
                builder.newline(line_attributes)
            elif kind == "heading":  # il titolo resta una voce dell'elenco
                _heading(builder, child, line_attributes)
            elif kind != "blank_line":
                _block(builder, child)


def _literal_lines(builder: _DeltaBuilder, text: str) -> None:
    builder.insert(text if text.endswith("\n") else text + "\n", literal=True)


def _block(builder: _DeltaBuilder, node: dict[str, Any]) -> None:  # noqa: PLR0912
    kind = node.get("type")
    children = node.get("children", [])
    if kind == "paragraph":
        _inline(builder, children, {}, None)
        builder.newline()
    elif kind == "heading":  # riga in grassetto, a ogni livello (ADR 0007)
        _heading(builder, node, None)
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
            elif child.get("type") == "blank_line":  # riga vuota della citazione
                builder.newline(quote)
            elif child.get("type") == "heading":  # il titolo resta nella citazione
                _heading(builder, child, quote)
            else:
                _block(builder, child)
    elif kind == "block_code" and node.get("style") == "indent":
        # Codice rientrato: le righe restano com'erano scritte, rientro compreso.
        lines = str(node.get("raw", "")).rstrip("\n").split("\n")
        _literal_lines(builder, "\n".join(f"    {line}" if line else line for line in lines))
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


def _blank_after_heading(blocks: list[dict[str, Any]], index: int) -> bool:
    """Dice se il blocco è una riga vuota subito dopo un titolo, da non scrivere.

    Resta davanti al codice rientrato, che senza la riga vuota si leggerebbe come il seguito
    della riga in grassetto.
    """
    if blocks[index].get("type") != "blank_line" or index == 0:
        return False
    if blocks[index - 1].get("type") != "heading":
        return False
    following = blocks[index + 1] if index + 1 < len(blocks) else {}
    return not (following.get("type") == "block_code" and following.get("style") == "indent")


def _parse_bare_address(_inline: Any, match: re.Match[str], state: Any) -> int:
    """Regola di ``mistune``: un indirizzo nudo è testo, con gli escape risolti.

    I ``_`` finali restano a ``mistune``, anche se li segue la punteggiatura (``_https://a.it_.``):
    se non chiudono un'enfasi tornano testo, e il link li comprende.
    """
    address = match.group()
    body = len(address.rstrip(f"_{_TRAILING}"))
    underscore = address.find("_", body)
    if underscore >= 0:
        address = address[:underscore]
    state.append_token({"type": "bare_address", "raw": _ESCAPE.sub(r"\1", address)})
    return match.start() + len(address)


@functools.cache
def _parser() -> Callable[[str], Any]:
    import mistune  # noqa: PLC0415 - extra ``mcp``, importato solo quando serve

    markdown = mistune.create_markdown(renderer=None)
    markdown.inline.register("bare_address", _BARE_ADDRESS, _parse_bare_address, before="emphasis")
    parse: Callable[[str], Any] = markdown
    return parse


def _build(text: str) -> _DeltaBuilder:
    """Le operazioni del Markdown ``text``, con gli indirizzi nudi ancora come testo."""
    nodes: list[dict[str, Any]] = _parser()(text.strip("\n") if text.strip() else "")
    builder = _DeltaBuilder()
    blocks = _strip_blank_lines(nodes)
    for index, node in enumerate(blocks):
        if not _blank_after_heading(blocks, index):
            _block(builder, node)
    if not builder.ends_with_newline():
        builder.newline()
    return builder


def markdown_to_delta(text: str) -> str:
    """Il Markdown ``text`` come delta di Interacta: stringa JSON ``{"ops": [...]}``.

    Il delta finisce sempre con ``\\n``; un testo vuoto o di soli spazi è il delta di una riga
    vuota.
    """
    return json.dumps({"ops": _build(text).linked()}, ensure_ascii=False)


# --- delta → Markdown ------------------------------------------------------------------------

_INLINE_KEYS = frozenset({"bold", "italic", "link", "code"})
_LINE_KEYS = frozenset({"header", "list", "indent", "blockquote"})
_LIST_KINDS = frozenset({"bullet", "ordered"})
_ESCAPED = frozenset("\\`*_[]<&")
_LINE_START = re.compile(r"^(\s*)(?:([#>+=-])|(\d+)([.)]))")
_BULLET_WIDTH = 2  # "- "

Run = tuple[str, Attributes]


@dataclass
class _Line:
    runs: list[Run] = field(default_factory=list)
    attributes: Attributes = field(default_factory=dict)

    @property
    def is_empty(self) -> bool:
        return not self.attributes and not any(text for text, _ in self.runs)


class _Reader:
    """Legge le operazioni del delta riga per riga e annota la formattazione persa."""

    def __init__(self) -> None:
        self.lines: list[_Line] = []
        self.current = _Line()
        self.lost = False

    def _attributes(self, op: Op) -> Attributes:
        raw = op.get("attributes")
        if raw is None:
            return {}
        if not isinstance(raw, dict):
            self.lost = True
            return {}
        return {key: value for key, value in raw.items() if value}

    def _embed(self, value: Any) -> str:
        """Il testo di un inserimento non testuale: la menzione resta come ``@nome``."""
        self.lost = True
        mention = value.get("mention") if isinstance(value, dict) else None
        if isinstance(mention, dict) and mention.get("value"):
            return f"{mention.get('denotationChar') or '@'}{mention['value']}"
        return ""

    def feed(self, op: Any) -> None:
        if not isinstance(op, dict) or "insert" not in op:
            self.lost = True
            return
        attributes = self._attributes(op)
        value = op["insert"]
        if not isinstance(value, str):
            self.current.runs.append((self._embed(value), self._inline(attributes)))
            return
        inline = self._inline(attributes)
        chunks = value.split("\n")
        for index, chunk in enumerate(chunks):
            if chunk:
                self.current.runs.append((chunk, inline))
            if index < len(chunks) - 1:
                self.current.attributes = self._line(attributes)
                self.lines.append(self.current)
                self.current = _Line()

    def _inline(self, attributes: Attributes) -> Attributes:
        if set(attributes) - _INLINE_KEYS - _LINE_KEYS:
            self.lost = True
        if "link" in attributes and not _allowed_link(str(attributes["link"])):
            self.lost = True  # riscritto, sarà testo letterale (spec 25)
        return {
            key: str(value) if key == "link" else True
            for key, value in attributes.items()
            if key in _INLINE_KEYS
        }

    def _line(self, attributes: Attributes) -> Attributes:
        line = {key: value for key, value in attributes.items() if key in _LINE_KEYS}
        if "header" in line and not _valid_header(line["header"]):
            self.lost = True
            del line["header"]
        if "list" in line and line["list"] not in _LIST_KINDS:
            self.lost = True
            del line["list"]
        indent = line.get("indent")
        if indent is not None and (
            "list" not in line
            or isinstance(indent, bool)
            or not isinstance(indent, int)
            or indent < 0
        ):
            self.lost = True
            del line["indent"]
        return line

    def finish(self) -> list[_Line]:
        if self.current.runs:
            self.lines.append(self.current)
            self.current = _Line()
        return self.lines


def _escape(text: str) -> str:
    return "".join(f"\\{char}" if char in _ESCAPED else char for char in text)


def _code_span(text: str) -> str:
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    padding = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{padding}{text}{padding}{fence}"


def _link_target(url: str) -> str:
    if any(char in url for char in " ()<>"):
        return "<" + url.replace("<", "%3C").replace(">", "%3E") + ">"
    return url


def _wrap(inner: str, marker: str) -> str:
    """``inner`` tra i delimitatori, con gli spazi ai bordi lasciati fuori."""
    stripped = inner.strip()
    if not stripped:
        return inner
    start = inner[: len(inner) - len(inner.lstrip())]
    end = inner[len(inner.rstrip()) :]
    return f"{start}{marker}{stripped}{marker}{end}"


def _group(runs: list[Run], key: str) -> list[tuple[Any, list[Run]]]:
    groups: list[tuple[Any, list[Run]]] = []
    for run in runs:
        value = run[1].get(key)
        if groups and groups[-1][0] == value:
            groups[-1][1].append(run)
        else:
            groups.append((value, [run]))
    return groups


def _render_runs(runs: list[Run], keys: tuple[str, ...] = ("bold", "italic", "link")) -> str:
    """Il testo in linea, annidato dal grassetto (esterno) al link (interno)."""
    if not keys:
        return "".join(
            _code_span(text) if attributes.get("code") else _escape(text)
            for text, attributes in runs
        )
    key, rest = keys[0], keys[1:]
    parts: list[str] = []
    for value, group in _group(runs, key):
        inner = _render_runs(group, rest)
        if not value:
            parts.append(inner)
        elif key == "bold":
            parts.append(_wrap(inner, "**"))
        elif key == "italic":
            parts.append(_wrap(inner, "*"))
        else:
            parts.append(f"[{inner}]({_link_target(str(value))})")
    return "".join(parts)


def _flat(ops: list[Op]) -> list[tuple[str, tuple[tuple[str, Any], ...]]]:
    """Le ops come caratteri con i loro attributi, senza spazi e a capo ai bordi."""
    chars = [
        (char, tuple(sorted((op.get("attributes") or {}).items())))
        for op in ops
        for char in str(op["insert"])
    ]
    while chars and chars[-1][0].isspace():
        chars.pop()
    while chars and chars[0][0].isspace():
        chars.pop(0)
    return chars


def _reads_back(markdown: str, runs: list[Run]) -> bool:
    """Dice se ``markdown``, riletto come paragrafo, dà di nuovo ``runs``.

    Gli indirizzi nudi si confrontano come testo: che alla riscrittura diventino link non è
    formattazione persa (spec 23). I link si confrontano come la scrittura li produce (spec 25).
    """
    return _flat(_build(markdown).ops) == _flat(_as_written(runs))


def _as_written(runs: list[Run]) -> list[Op]:
    """Le operazioni che la scrittura produce per ``runs``, con i link non ammessi come testo."""
    builder = _DeltaBuilder()
    emphasis = ("bold", "italic")
    for (url, *_), group in itertools.groupby(
        runs, key=lambda run: tuple(run[1].get(key) for key in ("link", *emphasis))
    ):
        items = list(group)
        if url and not _allowed_link(url):
            outer = {key: items[0][1].get(key) for key in emphasis}
            before, after = _literal_link("".join(text for text, _ in items), url)
            builder.insert(before, outer)
            for text, attributes in items:
                builder.insert(text, {**attributes, "link": None})
            builder.insert(after, outer)
            continue
        for text, attributes in items:
            builder.insert(text, {**attributes, "link": _link_url(url)} if url else attributes)
    return builder.ops


def _lstrip(runs: list[Run]) -> list[Run]:
    """Senza gli spazi a inizio riga: nel Markdown un rientro diventerebbe codice."""
    stripped = list(runs)
    while stripped:
        text, attributes = stripped[0]
        if text.lstrip():
            stripped[0] = (text.lstrip(), attributes)
            break
        stripped.pop(0)
    return stripped


def _edge_punctuation(text: str) -> bool:
    return any(not char.isalnum() and not char.isspace() for char in (text[:1], text[-1:]))


def _without_emphasis(runs: list[Run], *, edges_only: bool) -> list[Run]:
    return [
        (text, {k: v for k, v in attributes.items() if k not in {"bold", "italic"}})
        if not edges_only or _edge_punctuation(text)
        else (text, attributes)
        for text, attributes in runs
    ]


def _render_content(runs: list[Run]) -> tuple[str, bool]:
    """Il contenuto di una riga e se si è persa formattazione.

    Ogni riga è riletta: dove il Markdown non regge il grassetto o il corsivo (per esempio
    accanto alla punteggiatura, dentro una parola) si toglie l'enfasi invece di scrivere
    asterischi nel testo.
    """
    stripped = _lstrip(runs)
    indented = stripped != runs and any(text for text, _ in stripped)
    runs = stripped
    markdown = _escape_line_start(_render_runs(runs))
    if _reads_back(markdown, runs):
        return markdown, indented
    for edges_only in (True, False):
        plain = _without_emphasis(runs, edges_only=edges_only)
        candidate = _escape_line_start(_render_runs(plain))
        if _reads_back(candidate, plain):
            return candidate, True
    return markdown, True


def _escape_line_start(text: str) -> str:
    """Un inizio di riga che il Markdown leggerebbe come blocco resta testo letterale."""
    match = _LINE_START.match(text)
    if match is None:
        return text
    if match.group(2):
        return f"{match.group(1)}\\{text[match.end(1) :]}"
    return f"{text[: match.end(3)]}\\{text[match.end(3) :]}"


class _ListState:
    """Numerazione e rientri degli elenchi, livello per livello."""

    def __init__(self) -> None:
        self.levels: list[tuple[str, int, int]] = []  # (tipo, numero, larghezza del marcatore)

    def reset(self) -> None:
        self.levels = []

    def marker(self, kind: str, depth: int) -> str:
        del self.levels[depth + 1 :]
        while len(self.levels) < depth:
            self.levels.append(("bullet", 0, _BULLET_WIDTH))
        indent = " " * sum(width for _, _, width in self.levels[:depth])
        previous = self.levels[depth] if len(self.levels) > depth else None
        number = previous[1] + 1 if previous and previous[0] == kind else 1
        marker = f"{number}. " if kind == "ordered" else "- "
        entry = (kind, number, len(marker))
        if len(self.levels) > depth:
            self.levels[depth] = entry
        else:
            self.levels.append(entry)
        return indent + marker


def _render_lines(lines: list[_Line]) -> tuple[str, bool]:
    out: list[str] = []
    lost = False
    lists = _ListState()
    previous_block = False  # riga precedente in un elenco o in una citazione
    for index, line in enumerate(lines):
        content, line_lost = _render_content(line.runs)
        lost = lost or line_lost
        attributes = line.attributes
        if "list" in attributes:
            depth = int(attributes.get("indent") or 0)
            prefix = lists.marker(str(attributes["list"]), depth)
            out.append(prefix + content)
            previous_block = True
            continue
        lists.reset()
        if "header" in attributes:
            out.append("#" * int(attributes["header"]) + " " + content)
            previous_block = False
        elif attributes.get("blockquote"):
            out.append("> " + content)
            previous_block = True
        else:
            if previous_block and not line.is_empty:
                out.append("")  # senza riga vuota il testo continuerebbe l'elenco
            elif line.is_empty and _between_list_items(lines, index):
                lost = True  # il Markdown non tiene una riga vuota tra due voci
            out.append(content)
            previous_block = False
    return "\n".join(out).strip("\n"), lost


def _between_list_items(lines: list[_Line], index: int) -> bool:
    before = lines[index - 1] if index > 0 else None
    after = lines[index + 1] if index + 1 < len(lines) else None
    return (
        before is not None
        and after is not None
        and "list" in before.attributes
        and "list" in after.attributes
    )


def _parse_ops(delta: Any) -> list[Any] | None:
    if isinstance(delta, str):
        try:
            delta = json.loads(delta)
        except ValueError:
            return None
    if isinstance(delta, dict):
        delta = delta.get("ops")
    return delta if isinstance(delta, list) else None


def delta_to_markdown(delta: Any) -> tuple[str, bool]:
    """Il delta di Interacta come Markdown del sottoinsieme, e se si è persa formattazione.

    Accetta ``{"ops": [...]}`` o la lista nuda, come stringa JSON o già letti. Ciò che il
    sottoinsieme non rappresenta (sottolineato, colori, titoli dal terzo livello, menzioni,
    immagini, ...) si perde e il secondo valore è ``True``; un delta illeggibile dà testo vuoto.
    Un link con uno schema non ammesso torna intero, ma conta come formattazione persa.
    """
    if delta is None or delta == "":
        return "", False
    ops = _parse_ops(delta)
    if ops is None:
        return "", True
    reader = _Reader()
    for op in ops:
        reader.feed(op)
    text, lost = _render_lines(reader.finish())
    return text, reader.lost or lost
