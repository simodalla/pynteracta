# SPDX-License-Identifier: Apache-2.0
"""Patch di un post: la base riletta dal server per le modifiche e il workflow.

Modulo interno, condiviso dalla CLI (``posts edit``, ``posts copy``, ``posts workflow``) e dal
server MCP (``edit_post``, ``execute_workflow_operation``, ``edit_workflow_screen``): i campi non
indicati si rimandano come letti, con i riferimenti tradotti in id (RF-021b, RF-021d).
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from pynteracta.models.facade.communities import PostDefinition
from pynteracta.models.facade.posts_write import PostForCopy, PostForEdit, WorkflowScreen

DELTA_FORMAT = 1
"""``descriptionFormat`` / ``commentFormat``: Quill delta, il formato in cui il server restituisce
la descrizione."""
PLAIN_TEXT_FORMAT = 2
"""``descriptionFormat`` / ``commentFormat``: testo semplice."""


def merge_custom_data(
    base: dict[str, Any], json_part: dict[str, Any], flags: dict[str, Any]
) -> dict[str, Any]:
    """``customData`` unito campo per campo: flag > ``--json`` > letto (03-C33)."""
    return {**(base.get("customData") or {}), **(json_part.get("customData") or {}), **flags}


def to_write_value(value: Any) -> Any:
    """Un valore letto nella forma che il server accetta in scrittura (03-C37, RF-021d).

    Le letture restituiscono i riferimenti a voci di catalogo, utenti e gruppi come oggetti
    completi; le scritture li accettano solo come id. Una lista di oggetti tutti con ``id``
    diventa la lista degli id, un oggetto con ``id`` diventa l'id; ogni altro valore (scalari,
    liste vuote, delta) resta com'è.
    """
    if isinstance(value, dict) and "id" in value:
        return value["id"]
    if (
        isinstance(value, list)
        and value
        and all(isinstance(item, dict) and "id" in item for item in value)
    ):
        return [item["id"] for item in value]
    return value


def to_write_values(values: dict[str, Any] | None) -> dict[str, Any]:
    """Applica :func:`to_write_value` a ogni campo di ``customData`` o ``screenData`` letti."""
    return {key: to_write_value(value) for key, value in (values or {}).items()}


def _content_base(content: Any) -> dict[str, Any]:
    """Corpo ricavato dai dati editabili letti: le chiavi assenti non si inventano."""
    if content is None:
        return {}
    base: dict[str, Any] = {
        "title": content.title,
        "description": content.descriptionDelta,
        "descriptionFormat": DELTA_FORMAT if content.descriptionDelta is not None else None,
        "customData": to_write_values(content.customData) or None,
        "visibility": content.visibility,
    }
    return {key: value for key, value in base.items() if value is not None}


def edit_base(form: PostForEdit) -> dict[str, Any]:
    """Corpo di ``edit-post`` dai dati letti con ``post-data-for-edit`` (03-C32).

    Titolo, descrizione (il delta letto, con ``descriptionFormat: 1``), campi custom e
    visibilità si rimandano come letti, perché il server potrebbe azzerare ciò che manca.
    Bozza, pubblicazione programmata, watcher e allegati non ci sono: hanno flag propri.
    """
    return _content_base(form.content_data)


def copy_base(form: PostForCopy) -> dict[str, Any]:
    """Corpo di ``copy-post`` dai dati letti con ``post-data-for-copy`` (03-C35)."""
    base = _content_base(form.content_data)
    content = form.content_data
    if content is not None and content.announcement is not None:
        base["announcement"] = content.announcement
    return base


def readonly_fields(definition: PostDefinition) -> dict[int, str | None]:
    """Id ed etichetta dei campi che la community dichiara ``readonly``.

    Interacta rifiuta la scrittura che ne contiene uno, anche se vuoto o invariato
    (``400 READONLY_FIELD``).
    """
    return {
        field.id: field.label
        for field in definition.field_definitions
        if field.readonly and field.id is not None
    }


def drop_readonly(base: dict[str, Any], readonly: Collection[int]) -> dict[str, Any]:
    """La base riletta senza i campi ``readonly``, e senza ``customData`` se resta vuoto."""
    dropped = {str(field_id) for field_id in readonly}
    custom = {
        key: value for key, value in (base.get("customData") or {}).items() if key not in dropped
    }
    rest = {key: value for key, value in base.items() if key != "customData"}
    return {**rest, "customData": custom} if custom else rest


def screen_base(screen: WorkflowScreen) -> dict[str, Any]:
    """Corpo di partenza delle scritture del workflow: i dati di screen letti, con i riferimenti
    tradotti in id (03-C36)."""
    return {"screenData": to_write_values(screen.screen_data)}
