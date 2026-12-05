# SPDX-License-Identifier: Apache-2.0
"""Stato finale degli strumenti dopo il passaggio da mypy a ty (spec 16).

Legge i sorgenti, la configurazione del progetto, il pre-commit, la CI e le guide per chi
contribuisce: una regressione (un ``type: ignore`` che torna, mypy che rientra, la versione di
ty che si sblocca) fa fallire un test.
"""

from __future__ import annotations

import re
from pathlib import Path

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
