# SPDX-License-Identifier: Apache-2.0
"""Strumenti di scrittura dei task, registrati solo con il gruppo ``tasks`` (RF-027c, RF-031).

Ogni strumento valida gli argomenti prima di qualunque richiesta, poi invia la scrittura una
sola volta: un conflitto (``409``) torna come tale, senza rilettura; un timeout, un errore di
rete o un ``5xx`` sulla richiesta di scrittura tornano come esito sconosciuto (RNF-009). Con
l'allowlist di community il server rilegge il post del task prima di scrivere; in prova
restituisce la richiesta senza inviarla (spec 15).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

import pydantic
from fastmcp import FastMCP
from pydantic import Field

from pynteracta._task_patch import drop_delta_if_plain, task_edit_base
from pynteracta.api._utils import build_write_body, zoned_datetime_input
from pynteracta.mcp_server import results
from pynteracta.mcp_server.errors import ArgumentError, WritePhase
from pynteracta.mcp_server.inputs import parse_zoned
from pynteracta.mcp_server.writes import WriteGroup
from pynteracta.models.generated.external_v2 import EditTaskRequestDTO

if TYPE_CHECKING:
    from pynteracta.client import InteractaClient
    from pynteracta.mcp_server.server import ServerContext

# ``destructiveHint`` va dichiarato anche quando è falso: per il protocollo, se manca vale vero.
WRITE: dict[str, Any] = {"readOnlyHint": False, "destructiveHint": False}
DESTRUCTIVE: dict[str, Any] = {"readOnlyHint": False, "destructiveHint": True}

# Percorsi delle scritture, relativi all'API: servono a riconoscere l'errore nato dalla
# richiesta di scrittura (esito sconosciuto) da quello nato prima (rinnovo del token).
_CREATE_PATH = "communication/tasks/manage/create-task/{post_id}"
_EDIT_PATH = "communication/tasks/manage/edit-task/{task_id}/{occ_token}"
_DELETE_PATH = "communication/tasks/manage/delete-task/{task_id}"

# Fonti degli id di persone e gruppi: solo ciò che il modello ha letto (ADR 0005).
PEOPLE = (
    "Take user and group ids from what you have read (post author, comment authors, history "
    "users, assignees and watchers of tasks read with `get_task`, the current identity) or "
    "ask the person: this server cannot search or list users or groups."
)
# Il tetto vale per le scritture di tutti i gruppi, task compresi (ADR 0008).
LIMIT = (
    "Each write sent counts against the session limit (`writes_remaining` in "
    "`get_current_identity`)."
)
_OUTCOME = (
    "If the result is `unknown_outcome`, do not call again before checking the state of the task."
)
_CREATE_TASK = (
    "Create a task on a post. Title, due date and one assignee (a user or a group) are "
    "required; description, priority and watchers are optional. Only the fields you pass are "
    f"sent. Returns the task id, its `occ_token`, title and the web link of the post. {PEOPLE} "
    f"{LIMIT} Ask the person to confirm before creating. {_OUTCOME}"
)
_EDIT_TASK = (
    "Edit a task. Pass the `occ_token` read with `get_task` and only the fields to change: "
    "the others are kept as they are. If the task changed after you read it the result is a "
    "`conflict`: read it again with `get_task` and decide again. Returns the task id, the "
    f"next `occ_token`, title and the web link of the post. {PEOPLE} {LIMIT} Ask the person "
    f"to confirm before editing. {_OUTCOME}"
)
_DELETE_TASK = (
    f"Delete a task permanently. Returns the id of the deleted task. {LIMIT} Ask the person "
    f"to confirm before deleting. {_OUTCOME}"
)

_DUE = "ISO 8601 date-time with a time zone offset, e.g. 2026-12-31T18:00:00+01:00."
TaskId = Annotated[int, Field(description="Id of the task.")]
AssigneeUser = Annotated[
    int | None, Field(description="Id of the user the task is assigned to (or use a group).")
]
AssigneeGroup = Annotated[
    int | None, Field(description="Id of the group the task is assigned to (or use a user).")
]
Description = Annotated[str | None, Field(description="Plain-text description.")]
Priority = Annotated[int | None, Field(description="Priority, an integer defined by the tenant.")]


def _title(value: str | None) -> str | None:
    """Un titolo, se indicato, non può essere vuoto."""
    if value is not None and not value.strip():
        msg = "title must not be empty"
        raise ArgumentError(msg)
    return value


def _expiration(value: str | None) -> dict[str, str] | None:
    """La scadenza come coppia ``{datetime, timezone}`` delle scritture; fuso obbligatorio."""
    if value is None:
        return None
    return zoned_datetime_input(parse_zoned(value, "expiration"))


def check_post_community(
    ctx: ServerContext, client: InteractaClient, post_id: int | None, write: WritePhase
) -> None:
    """Con l'allowlist data, rilegge il post e rifiuta una community che non vi è.

    Senza post (``None``) la community non si conosce: con l'allowlist la scrittura si rifiuta.
    Post e community entrano negli id della traccia.
    """
    write.note(post_id=post_id)
    if not ctx.policy.communities:
        return
    community_id = client.posts.get(post_id).community_id if post_id is not None else None
    ctx.check_community(community_id if community_id is not None else 0, write)


def register_write_tools(mcp: FastMCP[Any], ctx: ServerContext) -> None:
    """Registra gli strumenti di scrittura dei task sul server."""

    @mcp.tool(description=_CREATE_TASK, annotations=WRITE)
    def create_task(  # noqa: PLR0913, PLR0917
        post_id: Annotated[int, Field(description="Id of the post the task belongs to.")],
        title: Annotated[str, Field(description="Title of the task.")],
        expiration: Annotated[str, Field(description=f"Due date. {_DUE}")],
        assignee_user_id: AssigneeUser = None,
        assignee_group_id: AssigneeGroup = None,
        description: Description = None,
        priority: Priority = None,
        watcher_user_ids: Annotated[
            list[int] | None, Field(description="Ids of the users who watch the task.")
        ] = None,
    ) -> dict[str, Any]:
        write = WritePhase(tool="create_task", group=WriteGroup.TASKS)
        with ctx.session(write) as client:
            if (assignee_user_id is None) == (assignee_group_id is None):
                msg = "assignee: pass exactly one of assignee_user_id and assignee_group_id"
                raise ArgumentError(msg)
            fields: dict[str, Any] = {
                "title": _title(title),
                "description_plain_text": description,
                "expiration": parse_zoned(expiration, "expiration"),
                "priority": priority,
                "assignee_user_id": assignee_user_id,
                "assignee_group_id": assignee_group_id,
                "watcher_user_ids": watcher_user_ids or None,
            }
            ctx.require_budget(WriteGroup.TASKS)
            check_post_community(ctx, client, post_id, write)
            # Lo stesso corpo che ``tasks.create`` costruisce, per la prova.
            body = build_write_body(
                **{**fields, "expiration": zoned_datetime_input(fields["expiration"])}
            )
            return ctx.send_write(
                write,
                WriteGroup.TASKS,
                "POST",
                _CREATE_PATH.format(post_id=post_id),
                body,
                send=lambda: client.tasks.create(post_id, **fields),
                result=lambda created: results.task_write(
                    created, client.web_urls, post_id=post_id
                ),
            )

    @mcp.tool(description=_EDIT_TASK, annotations=WRITE)
    def edit_task(  # noqa: PLR0913, PLR0917
        task_id: TaskId,
        occ_token: Annotated[
            int, Field(description="Concurrency token of the task, as read with `get_task`.")
        ],
        title: Annotated[str | None, Field(description="New title.")] = None,
        description: Description = None,
        expiration: Annotated[str | None, Field(description=f"New due date. {_DUE}")] = None,
        priority: Priority = None,
        assignee_user_id: AssigneeUser = None,
        assignee_group_id: AssigneeGroup = None,
        add_watcher_user_ids: Annotated[
            list[int] | None, Field(description="Ids of the users to add as watchers.")
        ] = None,
        remove_watcher_user_ids: Annotated[
            list[int] | None, Field(description="Ids of the users to remove from the watchers.")
        ] = None,
    ) -> dict[str, Any]:
        write = WritePhase(tool="edit_task", group=WriteGroup.TASKS)
        write.note(task_id=task_id)
        with ctx.session(write) as client:
            if assignee_user_id is not None and assignee_group_id is not None:
                msg = "assignee: pass at most one of assignee_user_id and assignee_group_id"
                raise ArgumentError(msg)
            changes = build_write_body(
                title=_title(title),
                description_plain_text=description,
                expiration=_expiration(expiration),
                priority=priority,
                assignee_user_id=assignee_user_id,
                assignee_group_id=assignee_group_id,
                add_watcher_user_ids=add_watcher_user_ids or None,
                remove_watcher_user_ids=remove_watcher_user_ids or None,
            )
            if not changes:
                msg = "pass at least one field to change"
                raise ArgumentError(msg)
            ctx.require_budget(WriteGroup.TASKS)
            # Il server sostituisce il task intero: ciò che non cambia si rimanda come riletto.
            read = client.tasks.get(task_id)
            check_post_community(ctx, client, read.post_id, write)
            base = task_edit_base(read)
            if "assigneeUserId" in changes or "assigneeGroupId" in changes:
                # Un task ha un solo assegnatario: quello nuovo sostituisce quello riletto.
                base.pop("assigneeUserId", None)
                base.pop("assigneeGroupId", None)
            body = drop_delta_if_plain({**base, **changes})
            request = _edit_request(body)
            # La modifica usa il token del modello, non quello della rilettura: se il task è
            # cambiato dopo la lettura del modello, il server risponde 409.
            return ctx.send_write(
                write,
                WriteGroup.TASKS,
                "PUT",
                _EDIT_PATH.format(task_id=task_id, occ_token=occ_token),
                request.model_dump(mode="json", exclude_none=True),
                send=lambda: client.tasks.edit_raw(task_id, occ_token, request),
                result=lambda edited: results.task_write(edited, client.web_urls),
            )

    @mcp.tool(description=_DELETE_TASK, annotations=DESTRUCTIVE)
    def delete_task(task_id: TaskId) -> dict[str, Any]:
        write = WritePhase(tool="delete_task", group=WriteGroup.TASKS)
        write.note(task_id=task_id)
        with ctx.session(write) as client:
            ctx.require_budget(WriteGroup.TASKS)
            if ctx.policy.communities:
                check_post_community(ctx, client, client.tasks.get(task_id).post_id, write)
            return ctx.send_write(
                write,
                WriteGroup.TASKS,
                "DELETE",
                _DELETE_PATH.format(task_id=task_id),
                None,
                send=lambda: client.tasks.delete(task_id),
                result=lambda post_id: {"deleted_task_id": task_id, "post_id": post_id},
            )


def _edit_request(body: dict[str, Any]) -> EditTaskRequestDTO:
    """Il corpo della modifica validato contro il DTO; se non è valido è un argomento errato."""
    try:
        return EditTaskRequestDTO.model_validate(body)
    except pydantic.ValidationError as error:
        fields = ", ".join(".".join(str(part) for part in item["loc"]) for item in error.errors())
        msg = f"invalid task data: {fields}"
        raise ArgumentError(msg) from None
