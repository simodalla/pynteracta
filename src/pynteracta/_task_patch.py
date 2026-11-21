# SPDX-License-Identifier: Apache-2.0
"""Patch di un task: la base riletta dal server e lo scarto del delta.

Modulo interno, condiviso dalla CLI (``tasks edit``) e dal server MCP (``edit_task``): la
modifica di un task è una sostituzione (RF-022), quindi i campi non indicati si rimandano come
letti (RF-025b).
"""

from __future__ import annotations

from typing import Any

from pynteracta.models.facade.tasks import Task


def _root(value: Any) -> Any:
    return getattr(value, "root", value)


def task_edit_base(task: Task) -> dict[str, Any]:
    """Corpo di ``edit-task`` ricavato dal task letto (02-C17).

    Il server sostituisce il task intero e azzera ciò che manca (spec 02, T11): i campi che
    il chiamante non indica si rimandano come letti. Le chiavi assenti nel task non si inventano.
    I watcher e gli allegati hanno coppie add/remove e non servono qui.
    """
    expiration = _root(task.expiration)
    assignee_user = _root(task.assignee_user)
    assignee_group = _root(task.assignee_group)
    sub_tasks = [
        {"id": sub.id, "description": sub.description, "state": sub.state} for sub in task.sub_tasks
    ]
    base: dict[str, Any] = {
        "title": task.title,
        "descriptionDelta": task.raw.descriptionDelta,
        "expiration": (
            {"datetime": expiration["localDatetime"], "timezone": expiration["timezone"]}
            if isinstance(expiration, dict) and expiration.get("localDatetime")
            else None
        ),
        "priority": task.priority,
        "assigneeUserId": assignee_user.get("id") if isinstance(assignee_user, dict) else None,
        "assigneeGroupId": assignee_group.get("id") if isinstance(assignee_group, dict) else None,
        "subTasks": sub_tasks or None,
    }
    return {key: value for key, value in base.items() if value is not None}


def drop_delta_if_plain(merged: dict[str, Any]) -> dict[str, Any]:
    """Un testo semplice sostituisce la descrizione: il delta letto non si rimanda (02-C18)."""
    if "descriptionPlainText" in merged:
        merged.pop("descriptionDelta", None)
    return merged
