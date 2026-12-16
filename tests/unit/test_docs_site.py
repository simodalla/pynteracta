# SPDX-License-Identifier: Apache-2.0
"""Test dello script del sito della documentazione: lingue e build (spec 22 e 24)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import re
import shutil
import sys
import textwrap
import threading
import tomllib
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from html.parser import HTMLParser
from http import HTTPStatus
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "scripts" / "docs_site.py"
# Pagine con la traduzione italiana nel repository alla spec 22.
_TRANSLATED_PAGES = 30

# Estensioni Markdown dei mini-siti: le stesse famiglie di `mkdocs.yml` che toccano titoli,
# blocchi di codice e link.
_MINI_CONFIG = """\
site_name: mini
site_url: https://example.org/mini/
site_description: Mini site.
nav:
{nav}
markdown_extensions:
  - admonition
  - attr_list
  - pymdownx.highlight:
      anchor_linenums: true
  - pymdownx.superfences
  - pymdownx.inlinehilite
  - pymdownx.tabbed:
      alternate_style: true
  - toc:
      permalink: true
extra:
  i18n:
    it:
      site_description: Mini sito.
      nav:
{it_nav}
"""


def _load_script(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("docs_site_under_test", _SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # registrato solo per la durata del test: monkeypatch lo toglie alla fine
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    return _load_script(monkeypatch)


def make_site(
    root: Path,
    pages: dict[str, str],
    nav: dict[str, str] | None = None,
    it_nav: dict[str, str] | None = None,
) -> Path:
    """Scrive un mini-sito: pagine sotto `docs/` e un `mkdocs.yml` con il nav e i titoli IT."""
    docs = root / "docs"
    for name, text in pages.items():
        path = docs / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8")
    if nav is None:
        nav = {
            name.removesuffix(".md").title(): name for name in pages if not name.endswith(".it.md")
        }
    if it_nav is None:
        it_nav = {title: title for title in nav}
    nav_yaml = "\n".join(f"  - {title}: {path}" for title, path in nav.items())
    it_yaml = "\n".join(f"        {title}: {value}" for title, value in it_nav.items())
    (root / "mkdocs.yml").write_text(
        _MINI_CONFIG.format(nav=nav_yaml, it_nav=it_yaml), encoding="utf-8"
    )
    return root


_EN_PAGE = """\
    # Guide

    Intro with [a link](other.md) and [an external one](https://example.org/x).

    ## First section

    ```bash
    uv sync  # install
    ```

    ## Second section

    See [first](#first-section) and [the other page](other.md#top).

    ```python
    print("hi")
    ```
    """

_IT_PAGE = """\
    # Guida { #guide }

    Introduzione con [un link](other.md) e [uno esterno](https://example.org/x).

    ## Prima sezione { #first-section }

    ```bash
    uv sync  # installa
    ```

    ## Seconda sezione { #second-section }

    Vedi [la prima](#first-section) e [l'altra pagina](other.md#top).

    ```python
    print("ciao")
    ```
    """

_OTHER_PAGE = """\
    # Top

    Other page.
    """


def _pair(root: Path, it_text: str) -> Path:
    return make_site(
        root,
        {"guide.md": _EN_PAGE, "guide.it.md": it_text, "other.md": _OTHER_PAGE},
    )


# criterio: 22-C08
def test_check_passes_on_matching_pages(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _pair(tmp_path, _IT_PAGE)
    assert script.main(["check", "--root", str(root)]) == 0
    assert "docs/guide.it.md" not in capsys.readouterr().err


# criterio: 22-C08
@pytest.mark.parametrize(
    ("it_text", "expected"),
    [
        pytest.param(
            _IT_PAGE.replace("    ## Seconda sezione { #second-section }\n", ""),
            "second-section",
            id="missing",
        ),
        pytest.param(
            _IT_PAGE.replace("## Seconda sezione", "### Seconda sezione"),
            "second-section",
            id="level",
        ),
        pytest.param(
            _IT_PAGE.replace("{ #second-section }", "{ #seconda-sezione }"),
            "second-section",
            id="anchor",
        ),
        pytest.param(
            _IT_PAGE.replace("# Guida { #guide }", "# Guida"),
            "guide",
            id="title-anchor",
        ),
        pytest.param(
            _IT_PAGE.replace("## Prima sezione { #first-section }", "## Tmp { #tmp }")
            .replace(
                "## Seconda sezione { #second-section }", "## Prima sezione { #first-section }"
            )
            .replace("## Tmp { #tmp }", "## Seconda sezione { #second-section }"),
            "first-section",
            id="order",
        ),
    ],
)
def test_check_fails_on_diverging_headings(
    script: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    it_text: str,
    expected: str,
) -> None:
    root = _pair(tmp_path, it_text)
    assert script.main(["check", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "docs/guide.it.md" in err
    assert "heading" in err
    assert f"#{expected}" in err


# criterio: 22-C09
@pytest.mark.parametrize(
    "it_text",
    [
        pytest.param(
            _IT_PAGE.replace('```python\n    print("ciao")\n    ```\n', ""),
            id="missing-block",
        ),
        pytest.param(_IT_PAGE.replace("```python", "```text"), id="language"),
        pytest.param(
            _IT_PAGE.replace("```bash", "```tmp")
            .replace("```python", "```bash")
            .replace("```tmp", "```python"),
            id="order",
        ),
    ],
)
def test_check_fails_on_diverging_code_blocks(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], it_text: str
) -> None:
    root = _pair(tmp_path, it_text)
    assert script.main(["check", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "docs/guide.it.md" in err
    assert "code block" in err


# criterio: 22-C09
def test_check_accepts_translated_code_comments(script: ModuleType, tmp_path: Path) -> None:
    # `_IT_PAGE` ha già i commenti tradotti: lo rendo esplicito con un blocco in più su tutte
    # e due le pagine, che differisce solo nel commento
    en = _EN_PAGE + "\n    ```toml\n    a = 1  # value\n    ```\n"
    it = _IT_PAGE + "\n    ```toml\n    a = 1  # valore\n    ```\n"
    root = make_site(tmp_path, {"guide.md": en, "guide.it.md": it, "other.md": _OTHER_PAGE})
    assert script.main(["check", "--root", str(root)]) == 0


# criterio: 22-C10
@pytest.mark.parametrize(
    ("it_text", "href"),
    [
        pytest.param(
            _IT_PAGE.replace("https://example.org/x", "https://example.org/it/x"),
            "https://example.org/x",
            id="external",
        ),
        pytest.param(
            _IT_PAGE.replace("[un link](other.md)", "un link"),
            "other.md",
            id="count",
        ),
        pytest.param(
            _IT_PAGE.replace("other.md#top", "other.md#bottom"),
            "other.md#top",
            id="internal",
        ),
    ],
)
def test_check_fails_on_diverging_links(
    script: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    it_text: str,
    href: str,
) -> None:
    root = _pair(tmp_path, it_text)
    assert script.main(["check", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "docs/guide.it.md" in err
    assert href in err


# criterio: 22-C10
def test_check_accepts_links_in_another_order(script: ModuleType, tmp_path: Path) -> None:
    it = _IT_PAGE.replace(
        "Vedi [la prima](#first-section) e [l'altra pagina](other.md#top).",
        "Vedi [l'altra pagina](other.md#top) e [la prima](#first-section).",
    )
    root = _pair(tmp_path, it)
    assert script.main(["check", "--root", str(root)]) == 0


# criterio: 22-C11
def test_check_fails_on_orphan_translation(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = make_site(
        tmp_path,
        {"other.md": _OTHER_PAGE, "gone.it.md": "# Sparita\n"},
    )
    assert script.main(["check", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "docs/gone.it.md" in err
    assert "orphan" in err


# criterio: 22-C11
def test_check_accepts_untranslated_page(script: ModuleType, tmp_path: Path) -> None:
    root = make_site(tmp_path, {"other.md": _OTHER_PAGE, "sub/api.md": "# API\n\nText.\n"})
    assert script.main(["check", "--root", str(root)]) == 0


# criterio: 22-C12
def test_check_fails_on_missing_italian_nav_title(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = make_site(
        tmp_path,
        {"other.md": _OTHER_PAGE, "guide.md": _EN_PAGE},
        nav={"Other page": "other.md", "Guide": "guide.md"},
        it_nav={"Other page": "Altra pagina"},
    )
    assert script.main(["check", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "Guide" in err
    assert "Other page" not in err


# criterio: 22-C12
def test_check_accepts_italian_nav_title_equal_to_english(
    script: ModuleType, tmp_path: Path
) -> None:
    root = make_site(
        tmp_path,
        {"other.md": _OTHER_PAGE},
        nav={"Client": "other.md"},
        it_nav={"Client": "Client"},
    )
    assert script.main(["check", "--root", str(root)]) == 0


# criterio: 22-C12
def test_nav_titles_include_sections(script: ModuleType) -> None:
    config = {
        "nav": [
            {"Home": "index.md"},
            "loose.md",
            {"Guides": [{"One": "guides/one.md"}, {"Two": "guides/two.md"}]},
        ],
        "extra": {"i18n": {"it": {"nav": {"Home": "Home", "One": "Uno", "Two": "Due"}}}},
    }
    issues = script.check_nav_titles(config)
    assert len(issues) == 1
    assert "Guides" in issues[0]


# criterio: 22-C03
# criterio: 22-C17
def test_repository_translations_match_english_pages(script: ModuleType) -> None:
    config = script.load_config(_ROOT)
    pairs = list(script.translation_pairs(_ROOT))
    assert len(pairs) == _TRANSLATED_PAGES
    issues = [
        issue
        for english, italian in pairs
        for issue in script.compare_pages(
            italian.relative_to(_ROOT).as_posix(),
            script.page_outline(english.read_text(encoding="utf-8"), config),
            script.page_outline(italian.read_text(encoding="utf-8"), config),
        )
    ]
    assert issues == []


# --- Build con Zensical -------------------------------------------------------------------

_FIXTURES = _ROOT / "tests" / "fixtures" / "docs_site"
# Percorso di `site_url` in `mkdocs.yml`.
_SITE_PATH = "/pynteracta/"
_SITE_URL = "https://simodalla.github.io/pynteracta/"
# Riga d'errore di Zensical 0.1.6 così come esce, con i codici di colore (prototipo del
# 2026-12-15): il percorso è relativo alla cartella delle pagine.
_ZENSICAL_ERROR_LINE = (
    "    \x1b[38;5;246m╭\x1b[0m\x1b[38;5;246m─\x1b[0m\x1b[38;5;246m[\x1b[0m urls.md:58:10 "
    "\x1b[38;5;246m]\x1b[0m"
)


class _NavTitles(HTMLParser):
    """Titoli del menu principale di una pagina, senza l'indice della pagina corrente."""

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[tuple[str, list[str]]] = []
        self.titles: list[str] = []
        self.current: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = (dict(attrs).get("class") or "").split()
        self.stack.append((tag, classes))
        if tag == "span" and "md-ellipsis" in classes:
            self.current = []

    def handle_endtag(self, tag: str) -> None:
        while self.stack:
            name, _ = self.stack.pop()
            if name == tag:
                break
        if tag == "span" and self.current is not None:
            navs = [classes for name, classes in self.stack if name == "nav"]
            primary = any("md-nav--primary" in classes for classes in navs)
            secondary = any("md-nav--secondary" in classes for classes in navs)
            if primary and not secondary:
                self.titles.append(" ".join("".join(self.current).split()))
            self.current = None

    def handle_data(self, data: str) -> None:
        if self.current is not None:
            self.current.append(data)


def nav_titles_of(page: Path) -> list[str]:
    """Titoli del menu, con le voci ripetute di fila contate una volta (la pagina attiva)."""
    parser = _NavTitles()
    parser.feed(page.read_text(encoding="utf-8"))
    titles: list[str] = []
    for title in parser.titles:
        if not titles or titles[-1] != title:
            titles.append(title)
    return titles


def open_sections(page: Path) -> list[str]:
    """Titoli delle sezioni del menu aperte quando la pagina si carica."""
    html = page.read_text(encoding="utf-8")
    toggles = re.findall(
        r'<input class="(md-nav__toggle[^"]*)"[^>]*id="(__nav_[\d_]+)"([^>]*)>', html
    )
    assert toggles, page
    titles = []
    for classes, toggle, state in toggles:
        # `indeterminate`: sezione tenuta aperta da `navigation.expand`
        if "checked" in state or "indeterminate" in classes:
            title = re.search(
                rf'<label class="md-nav__title" for="{toggle}">.*?</span>([^<]+)</label>',
                html,
                flags=re.DOTALL,
            )
            assert title is not None, (page, toggle)
            titles.append(title[1].strip())
    return titles


def heading_ids(page: Path) -> list[str]:
    return re.findall(r"<h[1-6][^>]*\bid=\"([^\"]+)\"", page.read_text(encoding="utf-8"))


def html_pages(site: Path) -> list[str]:
    return sorted(path.relative_to(site).as_posix() for path in site.rglob("*.html"))


# Pagine spostate dalla spec 24: ogni vecchio indirizzo porta al nuovo, nelle due lingue.
_MOVED_PAGES = {
    "quickstart/": "getting-started/quickstart/",
    "configuration/": "getting-started/configuration/",
    "authentication/": "getting-started/authentication/",
    "cli/": "usage/cli/",
    "urls/": "usage/urls/",
    "logging/": "usage/logging/",
    "development-workflow/": "development/development-workflow/",
    "testing/": "development/testing/",
}
_REDIRECTS = {
    prefix + old: prefix + new for prefix in ("", "it/") for old, new in _MOVED_PAGES.items()
}


def is_redirect(page: Path) -> bool:
    return '<meta http-equiv="refresh"' in page.read_text(encoding="utf-8")


def redirect_target(site: Path, page: str) -> str:
    """Pagina, relativa a `site/`, a cui porta il redirect all'indirizzo `page`."""
    html = (site / page / "index.html").read_text(encoding="utf-8")
    links = re.findall(r'<meta http-equiv="refresh" content="0; url=([^"]+)">', html)
    assert len(links) == 1, (page, links)
    return (site / page / links[0]).resolve().relative_to(site.resolve()).as_posix() + "/"


def published_urls() -> list[str]:
    """Pagine pubblicate da sempre, relative a `site/`: l'elenco cresce e non perde mai righe."""
    return (_FIXTURES / "published_urls.txt").read_text(encoding="utf-8").split()


def missing_urls(site: Path, urls: list[str]) -> list[str]:
    """Indirizzi pubblicati che il sito costruito non ha più, né come pagina né come redirect."""
    return [url for url in urls if not (site / url).is_file()]


@dataclass
class BuiltSite:
    root: Path
    exit_code: int
    output: str

    @property
    def site(self) -> Path:
        return self.root / "site"


@pytest.fixture(scope="session")
def built_repo_site(tmp_path_factory: pytest.TempPathFactory) -> Iterator[BuiltSite]:
    """Copia del sito del repository, costruita una volta per sessione con `build`."""
    root = tmp_path_factory.mktemp("repo_site")
    for name in ("docs", "overrides", "src"):
        if (_ROOT / name).exists():
            shutil.copytree(_ROOT / name, root / name)
    shutil.copy(_ROOT / "mkdocs.yml", root / "mkdocs.yml")
    with pytest.MonkeyPatch.context() as patch:
        module = _load_script(patch)
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            exit_code = module.main(["build", "--root", str(root)])
        yield BuiltSite(root=root, exit_code=exit_code, output=stderr.getvalue())


# criterio: 22-C17
# criterio: 24-C11
def test_repository_site_builds(built_repo_site: BuiltSite) -> None:
    assert built_repo_site.exit_code == 0, built_repo_site.output


# criterio: 22-C01
# criterio: 24-C02
def test_site_has_exactly_the_published_pages(built_repo_site: BuiltSite) -> None:
    site = built_repo_site.site
    pages = html_pages(site)
    assert pages == sorted([*published_urls(), "it/404.html"])
    redirects = [page for page in pages if is_redirect(site / page)]
    assert redirects == sorted(f"{old}index.html" for old in _REDIRECTS)


# criterio: 24-C03
def test_published_urls_still_exist(built_repo_site: BuiltSite) -> None:
    missing = missing_urls(built_repo_site.site, published_urls())
    assert missing == [], "published pages without a redirect"


# criterio: 24-C03
def test_missing_published_url_is_named(tmp_path: Path) -> None:
    (tmp_path / "cli").mkdir()
    (tmp_path / "cli" / "index.html").write_text("<html></html>", encoding="utf-8")
    assert missing_urls(tmp_path, ["cli/index.html", "it/cli/index.html"]) == ["it/cli/index.html"]


# criterio: 24-C04
@pytest.mark.parametrize(("old", "new"), _REDIRECTS.items())
def test_redirect_reaches_the_moved_page(built_repo_site: BuiltSite, old: str, new: str) -> None:
    site = built_repo_site.site
    assert redirect_target(site, old) == new
    assert not is_redirect(site / new / "index.html")
    # con JavaScript il redirect porta con sé l'ancora richiesta
    html = (site / old / "index.html").read_text(encoding="utf-8")
    script = re.findall(r"<script>(.*?)</script>", html, flags=re.DOTALL)
    assert len(script) == 1
    assert "window.location.hash" in script[0]
    links = re.findall(r'"((?:\.\./)+[^"]*)"', script[0])
    assert links
    for link in links:
        target = (site / old / link).resolve().relative_to(site.resolve()).as_posix() + "/"
        assert target == new


# criterio: 24-C06
@pytest.mark.parametrize("prefix", ["", "it/"])
def test_sitemap_and_search_have_only_the_new_addresses(
    built_repo_site: BuiltSite, prefix: str
) -> None:
    root = built_repo_site.site / prefix
    sitemap = re.findall(r"<loc>([^<]+)</loc>", (root / "sitemap.xml").read_text(encoding="utf-8"))
    search = json.loads((root / "search.json").read_text(encoding="utf-8"))
    locations = {item["location"].split("#")[0] for item in search["items"]}
    for old, new in _MOVED_PAGES.items():
        assert _SITE_URL + prefix + new in sitemap
        assert _SITE_URL + prefix + old not in sitemap
        assert new in locations
        assert old not in locations


# criterio: 22-C01
def test_english_site_has_no_italian_source_pages(built_repo_site: BuiltSite) -> None:
    site = built_repo_site.site
    assert not [path for path in site.rglob("*") if ".it/" in path.as_posix() + "/"]
    sitemap = re.findall(r"<loc>([^<]+)</loc>", (site / "sitemap.xml").read_text(encoding="utf-8"))
    assert sitemap
    assert not [url for url in sitemap if ".it/" in url]
    search = json.loads((site / "search.json").read_text(encoding="utf-8"))
    locations = [item["location"] for item in search["items"]]
    assert locations
    assert not [location for location in locations if ".it/" in location]


# criterio: 22-C02
def test_italian_pages_are_italian(built_repo_site: BuiltSite) -> None:
    site = built_repo_site.site
    config = yaml.safe_load((_ROOT / "mkdocs.yml").read_text(encoding="utf-8"))
    description = config["extra"]["i18n"]["it"]["site_description"]
    # le pagine di redirect non hanno testo: Zensical le scrive uguali nelle due lingue
    pages = [page for page in sorted((site / "it").rglob("*.html")) if not is_redirect(page)]
    assert pages
    for page in pages:
        html = page.read_text(encoding="utf-8")
        assert '<html lang="it"' in html, page
        assert f'<meta name="description" content="{description}">' in html, page


# criterio: 22-C02
# criterio: 24-C07
@pytest.mark.parametrize(
    ("page", "fixture"), [("index.html", "nav_en.txt"), ("it/index.html", "nav_it.txt")]
)
def test_menu_has_the_sections_in_order(
    built_repo_site: BuiltSite, page: str, fixture: str
) -> None:
    expected = (_FIXTURES / fixture).read_text(encoding="utf-8").splitlines()
    assert nav_titles_of(built_repo_site.site / page) == expected


# criterio: 24-C08
@pytest.mark.parametrize(
    ("page", "section", "italian_section"),
    [
        ("getting-started/quickstart/", "Getting started", "Per iniziare"),
        ("usage/urls/", "Usage", "Uso"),
        ("guides/mcp-server/", "Guides", "Guide"),
        ("examples/list-users/", "Examples", "Esempi"),
        ("api/users/", "API Reference", "Riferimento API"),
        ("development/testing/", "Development", "Sviluppo"),
        ("", None, None),
    ],
)
def test_only_the_current_section_is_open(
    built_repo_site: BuiltSite, page: str, section: str | None, italian_section: str | None
) -> None:
    site = built_repo_site.site
    expected = [section] if section else []
    italian = [italian_section] if italian_section else []
    assert open_sections(site / page / "index.html") == expected
    assert open_sections(site / "it" / page / "index.html") == italian


@pytest.mark.parametrize("page", ["usage/cli/", "usage/cli/posts/"])
def test_cli_pages_open_their_subsection(built_repo_site: BuiltSite, page: str) -> None:
    site = built_repo_site.site
    assert open_sections(site / page / "index.html") == ["Usage", "CLI"]
    assert open_sections(site / "it" / page / "index.html") == ["Uso", "CLI"]


@pytest.mark.parametrize("prefix", ["", "it/"])
def test_anchors_of_the_single_cli_page_still_exist(
    built_repo_site: BuiltSite, prefix: str
) -> None:
    """La pagina unica della CLI è divisa, ma un link a una sua ancora trova ancora il comando.

    L'indice dei comandi, rimasto a `usage/cli/`, porta le ancore di allora (ADR 0010).
    """
    anchors = (_FIXTURES / "cli_page_anchors.txt").read_text(encoding="utf-8").split()
    html = (built_repo_site.site / prefix / "usage" / "cli" / "index.html").read_text(
        encoding="utf-8"
    )
    ids = re.findall(r'\bid="([^"]+)"', html)
    assert [anchor for anchor in anchors if ids.count(anchor) != 1] == []


# criterio: 22-C02
def test_italian_text_and_english_fallback(built_repo_site: BuiltSite) -> None:
    site = built_repo_site.site
    cli = site / "it" / "usage" / "cli" / "index.html"
    assert "Opzioni globali" in cli.read_text(encoding="utf-8")
    # pagina senza traduzione: in `/it/` con il testo inglese
    assert "Users API" in (site / "it" / "api" / "users" / "index.html").read_text(encoding="utf-8")


# criterio: 22-C03
def test_italian_heading_ids_match_english(built_repo_site: BuiltSite) -> None:
    site = built_repo_site.site
    for english in sorted(site.rglob("index.html")):
        relative = english.relative_to(site)
        if relative.parts[0] == "it":
            continue
        italian = site / "it" / relative
        assert heading_ids(italian) == heading_ids(english), relative.as_posix()


# criterio: 22-C04
def test_italian_api_references_stay_italian(built_repo_site: BuiltSite) -> None:
    site = built_repo_site.site
    api_links = 0
    for page in sorted((site / "it").rglob("*.html")):
        html = page.read_text(encoding="utf-8")
        for tag, href in re.findall(r'(<a\b[^>]*?href="([^"#]*api/[^"#]*)[^>]*>)', html):
            # il selettore di lingua porta apposta all'altra lingua (22-C05)
            if "://" in href or "hreflang=" in tag:
                continue
            if href.startswith("/"):
                # link assoluti (pagina 404): relativi al percorso di `site_url`
                target = Path(href.removeprefix(_SITE_PATH))
            else:
                target = (page.parent / href).resolve().relative_to(site.resolve())
            assert target.parts[0] == "it", (page, href)
            api_links += 1
    assert api_links > 0
    for page in site.rglob("*.html"):
        assert "<autoref" not in page.read_text(encoding="utf-8"), page


_EN_BROKEN = """\
    # Guide

    A [missing page](nowhere.md) and [a missing anchor](other.md#nothing-here).
    """

_IT_BROKEN = """\
    # Guida { #guide }

    Riga due.

    Un [link](other.md#solo-in-italiano).
    """

_MINI_BUILD_CONFIG = """\
theme:
  name: material
  variant: modern
exclude_docs: |
  *.it.md
"""


def make_build_site(root: Path, pages: dict[str, str]) -> Path:
    make_site(root, pages)
    config = root / "mkdocs.yml"
    config.write_text(config.read_text(encoding="utf-8") + _MINI_BUILD_CONFIG, encoding="utf-8")
    return root


# criterio: 22-C06
def test_build_fails_on_broken_english_link(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = make_build_site(tmp_path, {"guide.md": _EN_BROKEN, "other.md": _OTHER_PAGE})
    assert script.main(["build", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "guide.md:3" in err
    assert "English build failed" in err


# criterio: 24-C05
@pytest.mark.parametrize(("target", "exit_code"), [("other.md", 0), ("nowhere.md", 1)])
def test_build_fails_on_redirect_to_missing_page(
    script: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    target: str,
    exit_code: int,
) -> None:
    root = make_build_site(tmp_path, {"guide.md": "# Guide\n\nText.\n", "other.md": _OTHER_PAGE})
    config = root / "mkdocs.yml"
    config.write_text(
        config.read_text(encoding="utf-8")
        + f"plugins:\n  - redirects:\n      redirect_maps:\n        old.md: {target}\n",
        encoding="utf-8",
    )
    assert script.main(["build", "--root", str(root)]) == exit_code
    err = capsys.readouterr().err
    assert ("English build failed" in err) is bool(exit_code)
    assert (root / "site" / "old" / "index.html").is_file() is not bool(exit_code)


# criterio: 22-C07
def test_build_reports_italian_source_path(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    en = """\
    # Guide

    Line two.

    A [link](other.md#top).
    """
    root = make_build_site(
        tmp_path, {"guide.md": en, "guide.it.md": _IT_BROKEN, "other.md": _OTHER_PAGE}
    )
    assert script.main(["build", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "docs/guide.it.md:5" in err
    assert "English build ok" in err
    assert "Italian build failed" in err


# criterio: 22-C07
def test_rewrite_paths_points_to_source(script: ModuleType) -> None:
    mapping = {"urls.md": "docs/urls.it.md", "api/users.md": "docs/api/users.md"}
    line = script.rewrite_paths(_ZENSICAL_ERROR_LINE, mapping)
    assert " docs/urls.it.md:58:10 " in line
    assert line.startswith("    \x1b[38;5;246m╭")
    untouched = "Build finished in 2.95s"
    assert script.rewrite_paths(untouched, mapping) == untouched


# criterio: 22-C11
def test_untranslated_page_is_english_under_it(script: ModuleType, tmp_path: Path) -> None:
    root = make_build_site(
        tmp_path,
        {
            "guide.md": _EN_PAGE,
            "guide.it.md": _IT_PAGE,
            "other.md": "# Top\n\nOnly in English.\n",
        },
    )
    assert script.main(["build", "--root", str(root)]) == 0
    assert "Only in English." in (root / "site" / "it" / "other" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "Introduzione con" in (root / "site" / "it" / "guide" / "index.html").read_text(
        encoding="utf-8"
    )


# criterio: 22-C14
# criterio: 24-C01
def test_dependencies_and_site_config() -> None:
    pyproject = tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dev = pyproject["dependency-groups"]["dev"]
    names = [re.split(r"[\s<>=~!\[]", requirement, maxsplit=1)[0] for requirement in dev]
    assert "mkdocs-material" not in names
    assert "mkdocs-static-i18n" not in names
    assert "zensical~=0.1.6" in dev
    config = yaml.safe_load((_ROOT / "mkdocs.yml").read_text(encoding="utf-8"))
    plugins = [next(iter(p)) if isinstance(p, dict) else p for p in config["plugins"]]
    assert "i18n" not in plugins
    assert config["theme"]["variant"] == "modern"
    # un solo menu laterale, con le sezioni richiudibili (ADR 0010)
    navigation = {"navigation.tabs", "navigation.sections", "navigation.expand"}
    assert navigation.isdisjoint(config["theme"]["features"])


def selector_target(site: Path, page: str, lang: str) -> str:
    """Pagina, relativa a `site/`, a cui porta il link del selettore per la lingua `lang`."""
    html = (site / page / "index.html").read_text(encoding="utf-8")
    links = re.findall(rf'<a href="([^"]*)" hreflang="{lang}" class="md-select__link"', html)
    assert len(links) == 1, (page, lang, links)
    target = (site / page / links[0]).resolve().relative_to(site.resolve()).as_posix()
    return "" if target == "." else target + "/"


def head_alternate(site: Path, page: str, lang: str) -> str:
    html = (site / page / "index.html").read_text(encoding="utf-8")
    links = re.findall(rf'<link rel="alternate" href="([^"]*)" hreflang="{lang}">', html)
    assert len(links) == 1, (page, lang, links)
    return links[0]


# criterio: 22-C05
# criterio: 24-C09
@pytest.mark.parametrize(
    ("page", "other_lang", "twin"),
    [
        ("usage/cli/", "it", "it/usage/cli/"),
        ("it/usage/cli/", "en", "usage/cli/"),
        ("getting-started/quickstart/", "it", "it/getting-started/quickstart/"),
        ("it/development/testing/", "en", "development/testing/"),
        ("", "it", "it/"),
        ("it/", "en", ""),
        ("api/users/", "it", "it/api/users/"),
    ],
)
def test_language_selector_and_hreflang_point_to_twin_page(
    built_repo_site: BuiltSite, page: str, other_lang: str, twin: str
) -> None:
    site = built_repo_site.site
    own_lang = "it" if page.startswith("it/") else "en"
    assert selector_target(site, page, other_lang) == twin
    assert selector_target(site, page, own_lang) == page
    assert not is_redirect(site / twin / "index.html")
    assert head_alternate(site, page, other_lang) == _SITE_URL + twin
    assert head_alternate(site, page, own_lang) == _SITE_URL + page


# criterio: 24-C10
def test_readme_links_reach_the_published_site(built_repo_site: BuiltSite) -> None:
    site = built_repo_site.site
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    on_github = r"https://github\.com/simodalla/pynteracta/(?:blob|tree)/[^/\s)]+/docs/[^\s)]*"
    assert re.findall(on_github, readme) == []
    assert re.findall(r"\]\((?:\./)?docs/[^)]*\)", readme) == []
    links = re.findall(rf"{re.escape(_SITE_URL)}([^)\s#>\"]*)(?:#([^)\s>\"]+))?", readme)
    assert [page for page, _ in links if page], "no link to a documentation page"
    for page, anchor in links:
        target = site / page / "index.html"
        assert target.is_file(), f"README links to a missing page: {page}"
        assert not is_redirect(target), f"README links to a redirect: {page}"
        if anchor:
            html = target.read_text(encoding="utf-8")
            assert f'id="{anchor}"' in html, f"README links to a missing anchor: {page}#{anchor}"


# criterio: 22-C16
def test_serve_builds_and_serves_both_languages(script: ModuleType, tmp_path: Path) -> None:
    root = make_build_site(
        tmp_path,
        {"index.md": "# Home\n\nWelcome.\n", "index.it.md": "# Home { #home }\n\nBenvenuti.\n"},
    )
    servers: list[Any] = []
    ready = threading.Event()

    def on_ready(server: Any) -> None:
        servers.append(server)
        ready.set()

    results: list[int] = []
    worker = threading.Thread(
        target=lambda: results.append(script.serve(root, port=0, on_ready=on_ready))
    )
    worker.start()
    try:
        assert ready.wait(timeout=120)
        host, port = servers[0].server_address[:2]
        assert host == "127.0.0.1"
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(f"{base}/", timeout=10) as response:
            assert response.status == HTTPStatus.OK
            assert "Welcome." in response.read().decode("utf-8")
        with urllib.request.urlopen(f"{base}/it/", timeout=10) as response:
            assert response.status == HTTPStatus.OK
            assert "Benvenuti." in response.read().decode("utf-8")
    finally:
        if servers:
            servers[0].shutdown()
        worker.join(timeout=30)
    assert not worker.is_alive()
    assert results == [0]


_BUILD_COMMAND = "uv run python scripts/docs_site.py build"


def _workflow_steps(name: str, job: str) -> list[dict[str, Any]]:
    workflow = yaml.safe_load((_ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8"))
    return workflow["jobs"][job]["steps"]


# criterio: 22-C15
@pytest.mark.parametrize(("workflow", "job"), [("ci.yml", "docs"), ("docs.yml", "build")])
def test_workflows_build_the_site_with_the_single_command(workflow: str, job: str) -> None:
    steps = _workflow_steps(workflow, job)
    runs = [str(step.get("run", "")) for step in steps]
    assert _BUILD_COMMAND in runs
    assert not [run for run in runs if "mkdocs build" in run]
    uploads = [
        step
        for step in steps
        if "upload-pages-artifact" in str(step.get("uses", ""))
        or "upload-artifact" in str(step.get("uses", ""))
    ]
    assert [step["with"]["path"] for step in uploads if "site" in str(step["with"])] == ["site/"]


def test_site_is_deployed_by_a_separate_job() -> None:
    # GitHub può elencare l'artifact con qualche secondo di ritardo: con il deploy in un job a
    # parte lo si rilancia da solo, senza caricare un secondo artifact `github-pages`.
    workflow = yaml.safe_load(
        (_ROOT / ".github" / "workflows" / "docs.yml").read_text(encoding="utf-8")
    )
    deploy = workflow["jobs"]["deploy"]
    assert deploy["needs"] == "build"
    assert deploy["environment"]["name"] == "github-pages"
    assert [str(step.get("uses", "")).split("@")[0] for step in deploy["steps"]] == [
        "actions/deploy-pages"
    ]
    build_uses = [str(step.get("uses", "")) for step in workflow["jobs"]["build"]["steps"]]
    assert not [uses for uses in build_uses if "deploy-pages" in uses]


# criterio: 22-C13
def test_pre_commit_runs_the_language_check() -> None:
    config = yaml.safe_load((_ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    hooks = [
        hook
        for repo in config["repos"]
        if repo["repo"] == "local"
        for hook in repo["hooks"]
        if hook["id"] == "docs-languages"
    ]
    assert len(hooks) == 1
    hook = hooks[0]
    assert hook["entry"] == "uv run python scripts/docs_site.py check"
    assert hook["language"] == "system"
    assert hook["pass_filenames"] is False
    files = re.compile(hook["files"])
    assert files.search("docs/cli.it.md")
    assert files.search("docs/guides/mcp-server.md")
    assert files.search("mkdocs.yml")
    assert not files.search("src/pynteracta/client.py")
