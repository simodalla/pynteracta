# SPDX-License-Identifier: Apache-2.0
"""Lettura degli argomenti degli strumenti: date con fuso, dimensione di pagina, filtri.

I limiti stanno qui e non nello schema degli strumenti, così la violazione torna con la
categoria ``validation`` nel formato del server, prima di qualunque richiesta.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pynteracta.mcp_server.errors import ArgumentError
from pynteracta.models.facade.post_filters import PostFieldFilter

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 50


def parse_zoned(value: str, name: str) -> datetime:
    """Una data-ora ISO 8601 con il fuso orario obbligatorio (RNF-010).

    Raises:
        ArgumentError: valore non ISO 8601, o senza offset (``Z`` o ``+01:00``).
    """
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        msg = f"{name}: not an ISO 8601 date-time (expected e.g. 2026-12-31T18:00:00+01:00)"
        raise ArgumentError(msg) from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        msg = f"{name}: time zone offset required (e.g. 2026-12-31T18:00:00+01:00)"
        raise ArgumentError(msg)
    return parsed


def check_page_size(value: int | None) -> int:
    """La dimensione di pagina: predefinita 20, ammessa da 1 a 50.

    Raises:
        ArgumentError: dimensione fuori dall'intervallo.
    """
    if value is None:
        return DEFAULT_PAGE_SIZE
    if not 1 <= value <= MAX_PAGE_SIZE:
        msg = f"page_size must be between 1 and {MAX_PAGE_SIZE}"
        raise ArgumentError(msg)
    return value


def parse_field_filters(items: list[dict[str, Any]] | None) -> list[PostFieldFilter] | None:
    """I filtri sui campi custom (``{field_id, type_id, parameters}``) come ``PostFieldFilter``.

    La validità rispetto alla definizione dei post della community la controlla la libreria
    (``validate_with``); qui si controlla solo la forma.

    Raises:
        ArgumentError: elemento che non è un oggetto, o senza ``field_id`` e ``type_id`` interi.
    """
    if not items:
        return None
    filters: list[PostFieldFilter] = []
    for index, item in enumerate(items):
        field_id = _int_or_none(item, "field_id")
        type_id = _int_or_none(item, "type_id")
        if field_id is None or type_id is None:
            msg = f"field_filters[{index}]: field_id and type_id must be integers"
            raise ArgumentError(msg)
        parameters = item.get("parameters") or []
        if not isinstance(parameters, list):
            msg = f"field_filters[{index}]: parameters must be a list"
            raise ArgumentError(msg)
        filters.append(PostFieldFilter(column_id=field_id, type_id=type_id, parameters=parameters))
    return filters


def _int_or_none(item: Any, key: str) -> int | None:
    value = item.get(key) if isinstance(item, dict) else None
    return value if isinstance(value, int) and not isinstance(value, bool) else None
