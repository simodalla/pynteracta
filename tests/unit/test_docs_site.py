# SPDX-License-Identifier: Apache-2.0
"""Test dello script del sito della documentazione: confronto delle lingue e build (spec 22)."""

from __future__ import annotations

import importlib.util
import sys
import textwrap
from pathlib import Path
from types import ModuleType

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "scripts" / "docs_site.py"
# Pagine con la traduzione italiana nel repository alla spec 22.
_TRANSLATED_PAGES = 17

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
