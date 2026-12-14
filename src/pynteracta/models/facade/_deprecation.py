# SPDX-License-Identifier: Apache-2.0
"""Avvisi di deprecazione delle facciate (spec 21)."""

from __future__ import annotations

import warnings


def warn_deprecated(old: str, new: str) -> None:
    """Emette il ``DeprecationWarning`` di un nome pubblico sostituito da *new*.

    Va chiamata solo dal corpo di una proprietà o di un metodo pubblico: lo ``stacklevel`` fisso
    attribuisce l'avviso alla riga di chi legge quel nome. Il messaggio comincia con
    ``pynteracta: ``, il prefisso su cui la configurazione di pytest trasforma l'avviso in errore.

    Args:
        old: Il nome deprecato, con la classe (per esempio
            ``PostCapabilities.workflow_permitted_operations``).
        new: Il nome da usare al suo posto, con la classe.
    """
    warnings.warn(
        f"pynteracta: {old} is deprecated, use {new}; it will be removed in a future release",
        DeprecationWarning,
        stacklevel=3,
    )
