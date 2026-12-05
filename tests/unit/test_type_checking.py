# SPDX-License-Identifier: Apache-2.0
"""Rigore del verificatore dei tipi con la configurazione del progetto (spec 16).

Ogni test crea in ``tmp_path`` un progetto minimo con le tabelle ``[tool.ty]`` e ``[tool.ruff]``
copiate dal ``pyproject.toml`` del repository, scrive un file campione al percorso che il
criterio richiede ed esegue il binario di ty installato nel gruppo dev. Così una modifica
futura della configurazione che allenta il rigore fa fallire un test.

Se ty non è installato i test falliscono invece di essere saltati: il rigore va dimostrato.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
import tomlkit

REPO_ROOT = Path(__file__).resolve().parents[2]

# Una riga di segnalazione nel formato ``concise`` di ty:
# ``src/pynteracta/sample.py:3:5: error[unsound-return] ...``
_DIAGNOSTIC = re.compile(r"^\S+:\d+:\d+: (?P<level>error|warning|info)\[(?P<rule>[\w-]+)\]")


@dataclass(frozen=True)
class Diagnostic:
    level: str
    rule: str


@dataclass(frozen=True)
class CheckResult:
    returncode: int
    output: str
    diagnostics: list[Diagnostic]

    @property
    def rules(self) -> set[str]:
        return {d.rule for d in self.diagnostics}


def _tool_tables() -> tomlkit.TOMLDocument:
    """Le tabelle ``[tool.ty]`` e ``[tool.ruff]`` del ``pyproject.toml`` del repository."""
    real = tomlkit.parse((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    tool = real.get("tool", {})
    doc = tomlkit.document()
    project = tomlkit.table()
    project["name"] = "campione"
    project["version"] = "0.0.0"
    project["requires-python"] = ">=3.12"
    doc["project"] = project
    copied = tomlkit.table(is_super_table=True)
    for name in ("ty", "ruff"):
        if name in tool:
            copied[name] = tool[name]
    doc["tool"] = copied
    return doc


def make_project(root: Path, files: dict[str, str]) -> Path:
    """Crea un progetto con la configurazione del repository e i file campione dati."""
    (root / "pyproject.toml").write_text(tomlkit.dumps(_tool_tables()), encoding="utf-8")
    for package in ("src/pynteracta", "src/pynteracta/models/generated", "tests"):
        (root / package).mkdir(parents=True, exist_ok=True)
    for relative, source in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    return root


def run_ty(cwd: Path, *extra: str) -> CheckResult:
    """Esegue ``ty check`` con il binario del pacchetto installato (versione bloccata)."""
    # Import qui e non in cima: senza ty i test falliscono uno per uno, non saltano.
    from ty.__main__ import find_ty_bin  # noqa: PLC0415

    completed = subprocess.run(  # argomenti fissi, nessuna shell
        [find_ty_bin(), "check", "--output-format", "concise", "--no-progress", *extra],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    output = completed.stdout + completed.stderr
    diagnostics = [
        Diagnostic(level=m["level"], rule=m["rule"])
        for line in output.splitlines()
        if (m := _DIAGNOSTIC.match(line))
    ]
    return CheckResult(completed.returncode, output, diagnostics)


# Una riga di segnalazione nel formato ``concise`` di ruff:
# ``src/pynteracta/sample.py:1:5: ANN201 Missing return type ...``
_RUFF_DIAGNOSTIC = re.compile(r"^\S+:\d+:\d+: (?P<rule>[A-Z]+\d+)\b")


def run_ruff(cwd: Path) -> CheckResult:
    """Esegue ``ruff check`` con il binario del pacchetto installato nel gruppo dev."""
    from ruff.__main__ import find_ruff_bin  # noqa: PLC0415

    completed = subprocess.run(  # argomenti fissi, nessuna shell
        [find_ruff_bin(), "check", "--no-cache", "--output-format", "concise", "."],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    output = completed.stdout + completed.stderr
    diagnostics = [
        Diagnostic(level="error", rule=m["rule"])
        for line in output.splitlines()
        if (m := _RUFF_DIAGNOSTIC.match(line))
    ]
    return CheckResult(completed.returncode, output, diagnostics)


# criterio: 16-C01
@pytest.mark.parametrize("python_version", [None, "3.12", "3.13", "3.14", "3.15"])
def test_repository_is_clean(python_version: str | None) -> None:
    extra = ("--python-version", python_version) if python_version else ()

    result = run_ty(REPO_ROOT, *extra)

    assert result.returncode == 0, result.output
    assert result.diagnostics == [], result.output


SAMPLE = "src/pynteracta/sample.py"
GENERATED_SAMPLE = "src/pynteracta/models/generated/sample.py"


# criterio: 16-C02
def test_bare_generic_fails_with_missing_type_argument(tmp_path: Path) -> None:
    project = make_project(tmp_path, {SAMPLE: "def f(x: dict) -> None:\n    del x\n"})

    result = run_ty(project)

    assert result.returncode != 0, result.output
    assert "missing-type-argument" in result.rules, result.output


# criterio: 16-C03
def test_any_return_from_precise_function_fails_with_unsound_return(tmp_path: Path) -> None:
    source = "from typing import Any\n\n\ndef g(x: Any) -> int:\n    return x\n"
    project = make_project(tmp_path, {SAMPLE: source})

    result = run_ty(project)

    assert result.returncode != 0, result.output
    assert "unsound-return" in result.rules, result.output


# criterio: 16-C04
def test_decorator_returning_any_fails(tmp_path: Path) -> None:
    source = (
        "from collections.abc import Callable\n"
        "from typing import Any\n\n\n"
        "def deco(f: Callable[[], int]) -> Any:\n"
        "    return f\n\n\n"
        "@deco\n"
        "def h() -> int:\n"
        "    return 1\n"
    )
    project = make_project(tmp_path, {SAMPLE: source})

    result = run_ty(project)

    assert result.returncode != 0, result.output
    assert "dynamic-function-decorator-return" in result.rules, result.output


# criterio: 16-C05
def test_single_warning_fails_the_check(tmp_path: Path) -> None:
    source = 'from typing import cast\n\nx = cast(int, int("1"))\n'
    project = make_project(tmp_path, {SAMPLE: source})

    result = run_ty(project)

    assert result.returncode != 0, result.output
    assert result.diagnostics == [Diagnostic(level="warning", rule="redundant-cast")], result.output


# criterio: 16-C06
@pytest.mark.parametrize(
    ("comment", "rule"),
    [
        ("# ty: ignore[invalid-assignment]", "unused-ignore-comment"),
        ("# type: ignore", "unused-type-ignore-comment"),
    ],
)
def test_unused_suppression_comment_fails(tmp_path: Path, comment: str, rule: str) -> None:
    project = make_project(tmp_path, {SAMPLE: f"x: int = 1  {comment}\n"})

    result = run_ty(project)

    assert result.returncode != 0, result.output
    assert rule in result.rules, result.output


# criterio: 16-C08
def test_type_error_in_generated_models_is_ignored(tmp_path: Path) -> None:
    project = make_project(tmp_path, {GENERATED_SAMPLE: 'x: int = "a"\n'})

    result = run_ty(project)

    assert result.returncode == 0, result.output
    assert result.diagnostics == [], result.output


# criterio: 16-C08
def test_unresolved_pyarrow_import_is_allowed(tmp_path: Path) -> None:
    project = make_project(tmp_path, {SAMPLE: "import pyarrow.not_a_module\n"})

    result = run_ty(project)

    assert result.returncode == 0, result.output
    assert result.diagnostics == [], result.output


# criterio: 16-C08
def test_same_type_error_outside_generated_models_fails(tmp_path: Path) -> None:
    project = make_project(tmp_path, {SAMPLE: 'x: int = "a"\n'})

    result = run_ty(project)

    assert result.returncode != 0, result.output
    assert "invalid-assignment" in result.rules, result.output


UNANNOTATED = "def f(x):\n    return x\n"


# criterio: 16-C07
def test_unannotated_function_under_src_fails_with_ann(tmp_path: Path) -> None:
    project = make_project(tmp_path, {SAMPLE: UNANNOTATED})

    result = run_ruff(project)

    assert result.returncode != 0, result.output
    assert any(rule.startswith("ANN") for rule in result.rules), result.output


# criterio: 16-C07
def test_explicit_any_under_src_passes(tmp_path: Path) -> None:
    source = "from typing import Any\n\n\ndef f(x: Any) -> Any:\n    return x\n"
    project = make_project(tmp_path, {SAMPLE: source})

    result = run_ruff(project)

    assert result.returncode == 0, result.output


# criterio: 16-C07
def test_unannotated_function_under_tests_passes(tmp_path: Path) -> None:
    project = make_project(tmp_path, {"tests/sample.py": UNANNOTATED})

    result = run_ruff(project)

    assert result.returncode == 0, result.output
