# SPDX-License-Identifier: Apache-2.0
"""Stato finale degli strumenti dopo il passaggio da mypy a ty (spec 16).

Legge i sorgenti, la configurazione del progetto, il pre-commit, la CI e le guide per chi
contribuisce: una regressione (un ``type: ignore`` che torna, mypy che rientra, la versione di
ty che si sblocca) fa fallire un test.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

import pytest
from ruamel.yaml import YAML

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC = REPO_ROOT / "src" / "pynteracta"
GENERATED = SRC / "models" / "generated"

# ``# ty: ignore[regola]`` o ``# ty: ignore[regola, altra-regola]``, con almeno una regola.
_TY_IGNORE = re.compile(r"# ty: ignore\[[a-z][a-z-]*(, [a-z][a-z-]*)*\]")


def _checked_sources() -> list[Path]:
    """I ``.py`` di ``src/`` che il verificatore controlla: i modelli generati restano fuori."""
    return sorted(path for path in SRC.rglob("*.py") if GENERATED not in path.parents)


# criterio: 16-C09
def test_no_type_ignore_comment_in_checked_sources() -> None:
    offending = [
        f"{path.relative_to(REPO_ROOT)}:{number}"
        for path in _checked_sources()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if "type: ignore" in line
    ]

    assert offending == []


# criterio: 16-C09
def test_every_ty_ignore_names_at_least_one_rule() -> None:
    offending = []
    for path in _checked_sources():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if "ty: ignore" not in line:
                continue
            occurrences = line.count("ty: ignore")
            if len(_TY_IGNORE.findall(line)) != occurrences:
                offending.append(f"{path.relative_to(REPO_ROOT)}:{number}")

    assert offending == []


PRE_COMMIT = REPO_ROOT / ".pre-commit-config.yaml"
WORKFLOWS = sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml"))
SUPPORTED_PYTHONS = {"3.12", "3.13", "3.14", "3.15"}


def _load_yaml(path: Path) -> Any:
    return YAML(typ="safe").load(path.read_text(encoding="utf-8"))


def _named_mypy(node: object) -> bool:
    """Vero se in ``node`` c'è una tabella con ``name = "mypy"`` (pacchetto o dipendenza)."""
    if isinstance(node, dict):
        if node.get("name") == "mypy":
            return True
        return any(_named_mypy(value) for value in node.values())
    if isinstance(node, list):
        return any(_named_mypy(item) for item in node)
    return False


# criterio: 16-C10
@pytest.mark.parametrize(
    "path",
    [REPO_ROOT / "pyproject.toml", PRE_COMMIT, *WORKFLOWS],
    ids=lambda path: str(path.relative_to(REPO_ROOT)),
)
def test_mypy_is_not_mentioned_in_tooling_files(path: Path) -> None:
    assert "mypy" not in path.read_text(encoding="utf-8").lower()


# criterio: 16-C10
def test_mypy_package_is_not_in_the_lock() -> None:
    lock = tomllib.loads((REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))

    assert not _named_mypy(lock)


# criterio: 16-C11
def test_dev_group_pins_ty_minor() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dev = pyproject["dependency-groups"]["dev"]

    assert [dep for dep in dev if dep.startswith("ty")] == ["ty~=1.2.0"]


# criterio: 16-C11
def test_pre_commit_runs_official_ty_hook_on_the_same_minor() -> None:
    repos = _load_yaml(PRE_COMMIT)["repos"]
    ty_repos = [r for r in repos if r["repo"] == "https://github.com/astral-sh/ty-pre-commit"]

    assert len(ty_repos) == 1
    assert str(ty_repos[0]["rev"]).startswith("v1.2.")
    assert [hook["id"] for hook in ty_repos[0]["hooks"]] == ["ty"]


# criterio: 16-C11
def test_ci_runs_ty_on_every_supported_python() -> None:
    jobs = [
        job for workflow in WORKFLOWS for job in (_load_yaml(workflow).get("jobs") or {}).values()
    ]

    def runs_ty(job: dict[str, Any]) -> bool:
        commands = [str(step.get("run", "")) for step in job.get("steps", [])]
        return any("ty check" in cmd and "--python-version" in cmd for cmd in commands)

    def matrix_versions(job: dict[str, Any]) -> set[str]:
        matrix = (job.get("strategy") or {}).get("matrix") or {}
        return {str(version) for version in matrix.get("python-version", [])}

    assert any(runs_ty(job) and matrix_versions(job) >= SUPPORTED_PYTHONS for job in jobs)


CONTRIBUTOR_DOCS = [
    REPO_ROOT / "CLAUDE.md",
    REPO_ROOT / "CONTRIBUTING.md",
    REPO_ROOT / "WORKFLOW.md",
    *sorted((REPO_ROOT / "docs").rglob("*.md")),
]


# criterio: 16-C13
@pytest.mark.parametrize(
    "path", CONTRIBUTOR_DOCS, ids=lambda path: str(path.relative_to(REPO_ROOT))
)
def test_contributor_docs_do_not_name_the_mypy_check(path: Path) -> None:
    text = path.read_text(encoding="utf-8")

    assert "mypy src" not in text
    assert "mypy --strict" not in text


def _package_name(requirement: str) -> str:
    """Il nome del pacchetto di un requisito, senza vincoli di versione, extra né marker."""
    return re.split(r"[<>=!~\[; ]", requirement, maxsplit=1)[0].lower()


# criterio: 19-C29
def test_dependency_names_unchanged() -> None:
    """La spec 19 non aggiunge dipendenze: stessi pacchetti di base e negli extra.

    Si confrontano i nomi, non i vincoli: un aggiornamento di versione non tocca questo test,
    una dipendenza nuova sì, e chi la aggiunge lo aggiorna di proposito.
    """
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert sorted(_package_name(dep) for dep in project["dependencies"]) == [
        "cryptography",
        "httpx",
        "platformdirs",
        "pydantic",
        "pydantic-settings",
        "pyjwt",
        "rich",
        "structlog",
        "tomlkit",
        "typer",
    ]
    extras = {
        name: sorted(_package_name(dep) for dep in deps)
        for name, deps in project["optional-dependencies"].items()
    }
    assert extras == {
        "yaml": ["ruamel.yaml"],
        "parquet": ["pyarrow"],
        "export": ["pyarrow", "ruamel.yaml"],
        "google": ["keyring"],
        "mcp": ["fastmcp", "filelock", "keyring", "mistune"],
    }
