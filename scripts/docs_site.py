# SPDX-License-Identifier: Apache-2.0
"""Sito della documentazione: confronto delle lingue e build con Zensical (spec 22, ADR 0009).

Il sito è bilingue: le pagine inglesi stanno in `docs/pagina.md`, alla radice del sito, quelle
italiane in `docs/pagina.it.md`, sotto `/it/`. `mkdocs.yml` è l'unica fonte della navigazione e
delle impostazioni; i titoli italiani della navigazione e la descrizione italiana stanno in
`extra.i18n.it`.

Comandi:

- `check`: confronta ogni pagina italiana con la sua pagina inglese (titoli e ancore, blocchi
  di codice, link) e controlla i titoli italiani della navigazione, senza costruire il sito;
- `build` (predefinito): `check` più le due build con `zensical build --strict`;
- `serve`: `build`, poi il sito servito su `127.0.0.1`.

Uso: `uv run python scripts/docs_site.py [check|build|serve]`.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import markdown
import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = "docs"
IT_SUFFIX = ".it.md"


# --- Configurazione -----------------------------------------------------------------------


def load_config(root: Path) -> dict[str, Any]:
    """Legge `mkdocs.yml` della radice del progetto."""
    with (root / "mkdocs.yml").open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def italian_settings(config: dict[str, Any]) -> dict[str, Any]:
    """La sezione `extra.i18n.it` di `mkdocs.yml`, vuota se manca."""
    return ((config.get("extra") or {}).get("i18n") or {}).get("it") or {}


def markdown_options(config: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    """Estensioni Markdown di `mkdocs.yml`, nella forma di Python-Markdown."""
    names: list[str] = []
    options: dict[str, Any] = {}
    for entry in config.get("markdown_extensions") or []:
        if isinstance(entry, dict):
            for name, conf in entry.items():
                names.append(name)
                options[name] = conf or {}
        else:
            names.append(entry)
    return names, options


def outline_options(config: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    """Estensioni per il confronto: quelle di `mkdocs.yml`, con due ritocchi sul codice.

    `pymdownx.highlight` scrive il linguaggio come classe `language-<nome>` del blocco
    (`pygments_lang_class`) e non aggiunge le ancore delle righe (`anchor_linenums`), che
    sarebbero link. Titoli, ancore e link delle pagine non cambiano.
    """
    names, options = markdown_options(config)
    if "pymdownx.highlight" not in names:
        names.append("pymdownx.highlight")
    options["pymdownx.highlight"] = {
        **options.get("pymdownx.highlight", {}),
        "pygments_lang_class": True,
        "anchor_linenums": False,
    }
    return names, options


# --- Confronto delle lingue ---------------------------------------------------------------


@dataclass
class PageOutline:
    """Ciò che il confronto delle lingue guarda di una pagina."""

    headings: list[tuple[int, str]] = field(default_factory=list)
    code_blocks: list[str] = field(default_factory=list)
    links: Counter[str] = field(default_factory=Counter)


class _HtmlOutline(HTMLParser):
    """Raccoglie i blocchi di codice e i link dall'HTML prodotto da Python-Markdown."""

    def __init__(self) -> None:
        super().__init__()
        self.code_blocks: list[str] = []
        self.links: Counter[str] = Counter()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        classes = (values.get("class") or "").split()
        if tag == "div" and "highlight" in classes:
            # superfences scrive il linguaggio come classe `language-<nome>` del contenitore
            languages = [c.removeprefix("language-") for c in classes if c.startswith("language-")]
            self.code_blocks.append(languages[0] if languages else "")
        elif tag == "a" and values.get("href") is not None and "headerlink" not in classes:
            # i permalink dei titoli (`toc.permalink`) non sono link della pagina
            self.links[values["href"] or ""] += 1


def _flatten_toc(tokens: list[dict[str, Any]]) -> Iterator[tuple[int, str]]:
    for token in tokens:
        yield int(token["level"]), str(token["id"])
        yield from _flatten_toc(token.get("children") or [])


def page_outline(text: str, config: dict[str, Any]) -> PageOutline:
    """Titoli (livello, ancora), linguaggi dei blocchi di codice e link di una pagina.

    Usa Python-Markdown con le estensioni di `mkdocs.yml`, come Zensical: un `{ #id }` o
    un'ancora calcolata dal titolo valgono come nella build.
    """
    names, options = outline_options(config)
    md = markdown.Markdown(extensions=names, extension_configs=options)
    html = md.convert(text)
    parser = _HtmlOutline()
    parser.feed(html)
    headings = list(_flatten_toc(getattr(md, "toc_tokens", [])))
    return PageOutline(headings=headings, code_blocks=parser.code_blocks, links=parser.links)


def _describe_heading(heading: tuple[int, str] | None) -> str:
    if heading is None:
        return "none"
    level, anchor = heading
    return f"h{level} #{anchor}"


def compare_pages(name: str, english: PageOutline, italian: PageOutline) -> list[str]:
    """Problemi della pagina italiana `name` rispetto alla pagina inglese."""
    issues: list[str] = []
    if english.headings != italian.headings:
        size = max(len(english.headings), len(italian.headings))
        for index in range(size):
            en = english.headings[index] if index < len(english.headings) else None
            it = italian.headings[index] if index < len(italian.headings) else None
            if en != it:
                issues.append(
                    f"{name}: heading {index + 1} differs from the English page: "
                    f"expected {_describe_heading(en)}, found {_describe_heading(it)}"
                )
                break
    if english.code_blocks != italian.code_blocks:
        issues.append(
            f"{name}: code blocks differ from the English page: "
            f"expected {_languages(english.code_blocks)}, found {_languages(italian.code_blocks)}"
        )
    for href in sorted(english.links.keys() | italian.links.keys()):
        en_count, it_count = english.links[href], italian.links[href]
        if en_count != it_count:
            issues.append(
                f"{name}: link {href!r} appears {it_count} time(s), {en_count} in the English page"
            )
    return issues


def _languages(blocks: list[str]) -> str:
    return "[" + ", ".join(block or "(none)" for block in blocks) + "]"


def _relative(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def translation_pairs(root: Path) -> Iterator[tuple[Path, Path]]:
    """Coppie (pagina inglese, pagina italiana) che esistono tutte e due."""
    for italian in sorted((root / DOCS_DIR).rglob(f"*{IT_SUFFIX}")):
        english = italian.with_name(italian.name.removesuffix(IT_SUFFIX) + ".md")
        if english.exists():
            yield english, italian


def find_orphans(root: Path) -> list[str]:
    """File `.it.md` senza la pagina inglese corrispondente."""
    issues: list[str] = []
    for italian in sorted((root / DOCS_DIR).rglob(f"*{IT_SUFFIX}")):
        english = italian.with_name(italian.name.removesuffix(IT_SUFFIX) + ".md")
        if not english.exists():
            issues.append(
                f"{_relative(root, italian)}: orphan translation, "
                f"{_relative(root, english)} does not exist"
            )
    return issues


def nav_titles(nav: list[Any]) -> Iterator[str]:
    """Titoli della navigazione, sezioni comprese, in ordine."""
    for entry in nav:
        if not isinstance(entry, dict):
            continue
        for title, value in entry.items():
            yield str(title)
            if isinstance(value, list):
                yield from nav_titles(value)


def check_nav_titles(config: dict[str, Any]) -> list[str]:
    """Voci della navigazione senza il titolo italiano in `extra.i18n.it.nav`."""
    translated = italian_settings(config).get("nav") or {}
    return [
        f"mkdocs.yml: missing Italian nav title for {title!r} (extra.i18n.it.nav)"
        for title in nav_titles(config.get("nav") or [])
        if title not in translated
    ]


def check(root: Path) -> list[str]:
    """Confronto delle lingue: problemi trovati, lista vuota se tutto va bene."""
    config = load_config(root)
    issues = find_orphans(root) + check_nav_titles(config)
    for english, italian in translation_pairs(root):
        issues += compare_pages(
            _relative(root, italian),
            page_outline(english.read_text(encoding="utf-8"), config),
            page_outline(italian.read_text(encoding="utf-8"), config),
        )
    return issues


# --- Riga di comando ----------------------------------------------------------------------


def _report(issues: list[str]) -> None:
    for issue in issues:
        print(issue, file=sys.stderr)


def _cmd_check(root: Path) -> int:
    issues = check(root)
    _report(issues)
    print(f"docs site: {len(issues)} language issue(s)", file=sys.stderr)
    return 1 if issues else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", nargs="?", default="check", choices=["check"])
    parser.add_argument("--root", type=Path, default=ROOT, help="project root (default: repo)")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    return _cmd_check(root)


if __name__ == "__main__":
    sys.exit(main())
