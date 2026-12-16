# SPDX-License-Identifier: Apache-2.0
"""Gli esempi della CLI nella documentazione corrispondono alla CLI.

- Ogni riga ``pynteracta …`` dei blocchi ``bash`` di ``README.md`` e ``docs/`` deve usare comandi,
  argomenti e opzioni che esistono.
- Nelle pagine della CLI e nelle ricette un blocco ``bash`` seguito da un blocco ``text`` è un
  esempio con il suo output: i comandi di una pagina si eseguono in ordine contro il tenant finto
  di ``docs_cli_tenant`` e lo standard output deve essere quello scritto nella pagina.
- L'indice dei comandi li elenca tutti.

Quando l'output della CLI cambia, i blocchi si riscrivono con::

    UPDATE_DOCS_CLI=1 uv run pytest tests/unit/test_docs_cli.py
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
from collections.abc import Iterator
from pathlib import Path

import click
import pytest
import respx
import typer
from docs_cli_tenant import BASE_URL, DocsTenant
from google_fakes import MemoryKeychain
from typer.testing import CliRunner

from pynteracta.cli import app

_ROOT = Path(__file__).resolve().parents[2]
_DOCS = _ROOT / "docs"
_CLI_DOCS = _DOCS / "usage" / "cli"
_CLI_PAGES = [*sorted(_CLI_DOCS.glob("*.md")), *sorted(_DOCS.glob("examples/cli-recipes*.md"))]
_BASH = re.compile(r"^```bash\n(.*?)^```$", re.MULTILINE | re.DOTALL)
_EXAMPLE = re.compile(
    r"^```bash\n(?P<command>.*?)^```\n\n```text\n(?P<output>.*?)^```$", re.MULTILINE | re.DOTALL
)
_MIN_COMMANDS = 500
_MIN_EXAMPLES = 30


def _page_id(page: Path) -> str:
    return page.relative_to(_ROOT).as_posix()


# --- I comandi citati esistono ------------------------------------------------------------


def _invocations(block: str) -> Iterator[list[str]]:
    """Argomenti di ogni ``pynteracta …`` di un blocco, anche dentro una pipeline."""
    text = block.replace("\\\n", " ")
    # segnaposto e variabili della shell: conta solo che ci sia un valore
    text = re.sub(r"<[\w.…-]+>", "value", text).replace('"$id"', "1")
    for line in text.splitlines():
        lexer = shlex.shlex(line, posix=True, punctuation_chars="|;<>&")
        lexer.whitespace_split = True
        current: list[str] | None = None
        for token in lexer:
            if set(token) <= set("|;<>&"):
                if current is not None:
                    yield current
                current = None
            elif current is not None:
                current.append(token)
            elif token == "pynteracta":
                current = []
        if current is not None:
            yield current


def _parse(command: click.Command, args: list[str]) -> None:
    """Interpreta gli argomenti come la CLI, senza eseguire il comando."""
    context: click.Context | None = None
    name = "pynteracta"
    while True:
        context = command.make_context(name, args, parent=context)
        if not hasattr(command, "resolve_command"):
            return
        rest = [*context._protected_args, *context.args]
        found, command, args = command.resolve_command(context, rest)
        name = str(found)


def _documented_commands() -> list[tuple[str, list[str]]]:
    pages = [_ROOT / "README.md", *sorted(_DOCS.rglob("*.md"))]
    return [
        (_page_id(page), args)
        for page in pages
        for block in _BASH.findall(page.read_text(encoding="utf-8"))
        for args in _invocations(block)
        if args and args[0] not in ("--help", "--version")
    ]


def test_documented_commands_exist() -> None:
    commands = _documented_commands()
    assert len(commands) > _MIN_COMMANDS, "docs command collection looks broken"
    root = typer.main.get_command(app)  # costoso da costruire: una volta sola
    problems = []
    for page, args in commands:
        try:
            _parse(root, list(args))
        except Exception as exc:
            message = getattr(exc, "format_message", lambda exc=exc: repr(exc))()
            if re.search(r"file '[^']+' does not exist", message):
                continue  # i file degli esempi li mette chi legge
            problems.append(f"{page}: pynteracta {shlex.join(args)}: {message}")
    assert problems == []


# --- L'output mostrato è quello vero ------------------------------------------------------


def _clean(output: str) -> str:
    return "\n".join(line.rstrip() for line in output.rstrip().splitlines())


def _run(command: str, folder: Path) -> str:
    args = shlex.split(command.replace("\\\n", " "))
    if args[0] == "cat":
        return (folder / args[1]).read_text(encoding="utf-8")
    assert args[0] == "pynteracta", command
    result = CliRunner().invoke(app, args[1:])
    assert result.exit_code == 0, f"{command}\n{result.output}"
    return result.stdout


@pytest.mark.parametrize("page", _CLI_PAGES, ids=_page_id)
def test_examples_show_the_real_output(
    page: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, memory_keychain: MemoryKeychain
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("COLUMNS", "100")
    monkeypatch.setenv("PYNTERACTA_TOKEN_CACHE", "memory")
    config = tmp_path / "config.toml"
    monkeypatch.setenv("PYNTERACTA_CONFIG_FILE", str(config))
    if not page.name.startswith("access."):
        # la pagina dell'accesso mostra come si crea il profilo: parte senza
        config.write_text(f'[profiles.default]\nbase_url = "{BASE_URL}"\n', encoding="utf-8")
    shutil.copy(_ROOT / "tests" / "fixtures" / "sa_key.json", tmp_path / "sa.json")
    for name in ("minutes.pdf", "report.pdf", "report-v2.pdf"):
        (tmp_path / name).write_bytes(b"%PDF-1.7")

    text = page.read_text(encoding="utf-8")
    with respx.mock(assert_all_called=False) as router:
        router.route().mock(side_effect=DocsTenant().respond)
        actual = [_clean(_run(match["command"], tmp_path)) for match in _EXAMPLE.finditer(text)]
    if os.environ.get("UPDATE_DOCS_CLI"):
        outputs = iter(actual)
        text = _EXAMPLE.sub(
            lambda m: f"```bash\n{m['command']}```\n\n```text\n{next(outputs)}\n```", text
        )
        page.write_text(text, encoding="utf-8")
    assert [_clean(match["output"]) for match in _EXAMPLE.finditer(text)] == actual


def test_examples_were_collected() -> None:
    count = sum(len(_EXAMPLE.findall(page.read_text(encoding="utf-8"))) for page in _CLI_PAGES)
    assert count > _MIN_EXAMPLES, "docs example collection looks broken"


# --- L'indice elenca tutti i comandi ------------------------------------------------------


def _leaf_commands(command: click.Command, path: tuple[str, ...] = ()) -> Iterator[str]:
    children = getattr(command, "commands", None)
    if children is None:
        yield " ".join(path)
        return
    for name, child in children.items():
        yield from _leaf_commands(child, (*path, name))


@pytest.mark.parametrize("page", ["index.md", "index.it.md"])
def test_index_lists_every_command(page: str) -> None:
    text = (_CLI_DOCS / page).read_text(encoding="utf-8")
    listed = set(re.findall(r"^\| \[`([^`]+)`\]", text, flags=re.MULTILINE))
    commands = set(_leaf_commands(typer.main.get_command(app)))
    assert commands - listed == set()
