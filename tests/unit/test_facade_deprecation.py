# SPDX-License-Identifier: Apache-2.0
"""Avvisi di deprecazione delle facciate e filtro di pytest (spec 21)."""

from __future__ import annotations

import re
import warnings

import pytest

from pynteracta.models.facade._deprecation import warn_deprecated

_MESSAGE = (
    "pynteracta: Old.name is deprecated, use Old.new_name; it will be removed in a future release"
)


class _Old:
    """Facciata di prova con una proprietà deprecata."""

    @property
    def name(self) -> int:
        warn_deprecated("Old.name", "Old.new_name")
        return 1


class TestWarnDeprecated:
    # criterio: 21-C04
    def test_message_category_and_caller(self) -> None:
        with pytest.warns(DeprecationWarning, match=re.escape(_MESSAGE)) as record:
            value = _Old().name
        assert value == 1
        assert len(record) == 1
        assert str(record[0].message) == _MESSAGE
        assert record[0].category is DeprecationWarning
        assert record[0].filename == __file__

    # criterio: 21-C08
    def test_configured_filter_turns_it_into_an_error(self) -> None:
        with pytest.raises(DeprecationWarning, match=re.escape("use Old.new_name")):
            _ = _Old().name

    # criterio: 21-C08
    @pytest.mark.parametrize(
        ("message", "action"),
        [
            ("pynteracta: Old.name is deprecated", "error"),
            ("other library is deprecated", None),
        ],
    )
    def test_filter_applies_only_to_pynteracta(self, message: str, action: str | None) -> None:
        assert _active_action(message, DeprecationWarning) == action


def _active_action(message: str, category: type[Warning]) -> str | None:
    """L'azione del primo filtro attivo che corrisponde a messaggio e categoria, se ``error``.

    Simula la scelta di :mod:`warnings` (il primo filtro che corrisponde vince) senza emettere
    l'avviso; restituisce ``None`` per ogni azione diversa da ``error``.
    """
    for action, regex, filter_category, _module, _lineno in warnings.filters:
        if (regex is None or regex.match(message)) and issubclass(category, filter_category):
            return action if action == "error" else None
    return None
