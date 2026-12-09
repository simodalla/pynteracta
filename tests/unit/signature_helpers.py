# SPDX-License-Identifier: Apache-2.0
"""Descrizione testuale di firme e tipi, per i test che fissano un'interfaccia (spec 19).

Non usa ``str(inspect.signature(...))``: il modo in cui le annotazioni compaiono in quella
stringa cambia tra le versioni di Python. Qui ogni parametro diventa una riga costruita a mano
dalle annotazioni così come sono scritte nel sorgente (``from __future__ import annotations``).
"""

from __future__ import annotations

import dataclasses
import inspect
from collections.abc import Callable
from typing import Any

_KINDS = {
    inspect.Parameter.POSITIONAL_ONLY: "positional-only",
    inspect.Parameter.POSITIONAL_OR_KEYWORD: "positional-or-keyword",
    inspect.Parameter.VAR_POSITIONAL: "var-positional",
    inspect.Parameter.KEYWORD_ONLY: "keyword-only",
    inspect.Parameter.VAR_KEYWORD: "var-keyword",
}


def _annotation(value: Any) -> str:
    if value is inspect.Signature.empty:
        return "<none>"
    return value if isinstance(value, str) else getattr(value, "__name__", repr(value))


def describe_callable(func: Callable[..., Any]) -> list[str]:
    """Una riga per parametro (tipo, nome, annotazione, valore predefinito) e una per il ritorno."""
    signature = inspect.signature(func)
    lines = []
    for param in signature.parameters.values():
        line = f"{_KINDS[param.kind]} {param.name}: {_annotation(param.annotation)}"
        if param.default is not inspect.Parameter.empty:
            line += f" = {param.default!r}"
        lines.append(line)
    lines.append(f"-> {_annotation(signature.return_annotation)}")
    return lines


def describe_fields(cls: type) -> list[str]:
    """Una riga per campo di una dataclass: nome, annotazione, se ha un predefinito e ``repr``."""
    lines = []
    for field in dataclasses.fields(cls):
        has_default = (
            field.default is not dataclasses.MISSING
            or field.default_factory is not dataclasses.MISSING
        )
        line = f"{field.name}: {_annotation(field.type)}"
        if has_default:
            line += " (default)"
        if not field.repr:
            line += " (no repr)"
        lines.append(line)
    return lines
