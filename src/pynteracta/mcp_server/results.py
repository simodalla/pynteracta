# SPDX-License-Identifier: Apache-2.0
"""Riduzione dei dati di Interacta ai campi che gli strumenti restituiscono (RF-027b).

Funzioni pure, senza rete e senza log: ricevono façade o DTO della libreria e restituiscono
``dict`` serializzabili con chiavi ``snake_case``. Le persone compaiono con id, nome ed email, le
date-ora in ISO 8601 con l'offset del fuso locale, i link web sono quelli di ``WebUrls``. Ciò
che non è elencato qui non raggiunge il client MCP.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel

from pynteracta.models.facade.auth import CurrentUserResponse
from pynteracta.models.facade.communities import (
    Community,
    FieldType,
    PostDefinition,
    PostFieldDefinition,
    WorkflowScreenFieldDefinition,
    WorkflowState,
    WorkflowTransition,
)
from pynteracta.models.facade.posts import Post, PostCapabilities
from pynteracta.models.facade.posts_write import (
    PostComment,
    PostWriteResult,
    WorkflowOperationResult,
)
from pynteracta.models.facade.tasks import Task, TaskWriteResult
from pynteracta.models.facade.users import display_name
from pynteracta.urls import WebUrls


def plain(value: Any) -> Any:
    """Un modello pydantic (anche ``RootModel``) come dati semplici; il resto com'è."""
    if isinstance(value, BaseModel):
        return value.model_dump(mode="python")
    return value


def as_dict(value: Any) -> dict[str, Any]:
    """Il valore come ``dict``; un valore assente o di altro tipo diventa un ``dict`` vuoto."""
    data = plain(value)
    return data if isinstance(data, dict) else {}


def as_list(value: Any) -> list[Any]:
    """Il valore come lista; un valore assente o di altro tipo diventa una lista vuota."""
    data = plain(value)
    return data if isinstance(data, list) else []


def local_iso(value: Any) -> str | None:
    """Una data-ora in ISO 8601 con l'offset del fuso locale della macchina.

    Accetta l'epoch in millisecondi, una stringa ISO 8601 con offset, o la data con fuso di
    Interacta (``{"zonedDatetime": ...}``). Un valore assente o non interpretabile dà ``None``.
    """
    value = plain(value)
    if isinstance(value, dict):
        value = value.get("zonedDatetime")
    moment: datetime | None = None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        moment = datetime.fromtimestamp(value / 1000, tz=UTC)
    elif isinstance(value, str):
        try:
            moment = datetime.fromisoformat(value)
        except ValueError:
            return None
    if moment is None or moment.tzinfo is None:
        return None
    return moment.astimezone().isoformat(timespec="seconds")


def person(value: Any) -> dict[str, Any] | None:
    """Una persona come id, nome ed email; ``None`` se manca.

    Il nome è nome e cognome: la ``caption`` di Interacta è la riga mostrata sotto il nome
    (spesso l'ufficio) e vale come nome solo se nome e cognome mancano entrambi.
    """
    data = as_dict(value)
    if not data:
        return None
    name = display_name(data.get("firstName"), data.get("lastName"), data.get("caption"))
    return {"id": data.get("id"), "name": name, "email": data.get("contactEmail")}


def identity(me: CurrentUserResponse, *, tenant: str, fields: dict[str, Any]) -> dict[str, Any]:
    """L'identità corrente: l'utente, il tenant e i campi della sorgente del client.

    Su stdio la sorgente dà tipo di identità, nome del profilo e avvisi; in rete dà l'origine
    ``server_login`` al posto del nome del profilo (RF-028f). I campi delle scritture
    (gruppi, allowlist, prova, tetto) vengono dal contesto, uguali nei due trasporti.
    """
    result: dict[str, Any] = {
        "user": person(me.raw.userData),
        "identity_type": fields["identity_type"],
    }
    if "profile_name" in fields:
        result["profile"] = fields["profile_name"]
    if "origin" in fields:
        result["origin"] = fields["origin"]
    result["tenant"] = tenant
    for name in ("write_groups", "write_communities", "dry_run", "max_writes", "writes_remaining"):
        result[name] = fields[name]
    result["warnings"] = list(fields["warnings"])
    return result


def _community_url(community_id: Any, web_urls: WebUrls) -> str | None:
    return web_urls.community(community_id) if isinstance(community_id, int) else None


def community_summary(item: Community, web_urls: WebUrls) -> dict[str, Any]:
    """Una community in elenco: id, nome e link web."""
    return {"id": item.id, "name": item.name, "web_url": _community_url(item.id, web_urls)}


def community_detail(item: Community, web_urls: WebUrls) -> dict[str, Any]:
    """Il dettaglio di una community: id, nome, descrizione, conteggi e link web."""
    return {
        "id": item.id,
        "name": item.name,
        "description": item.description,
        "members_count": as_dict(item.raw).get("membersCount"),
        "web_url": _community_url(item.id, web_urls),
    }


def _catalog_id(field: PostFieldDefinition) -> int | None:
    """L'id del catalogo di un campo a catalogo (chiave ``catalog_id`` dei metadati)."""
    value = (field.metadata or {}).get("catalog_id")
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _field_type(field: PostFieldDefinition | WorkflowScreenFieldDefinition) -> str | None:
    """Il nome del tipo di un campo custom o delle schermate, o il numero se non è noto."""
    kind = field.type
    if isinstance(kind, FieldType):
        return kind.name
    return str(field.type_raw) if field.type_raw is not None else None


def post_definition(definition: PostDefinition) -> dict[str, Any]:
    """La definizione dei post di una community: campi custom, stati e campi delle schermate
    del workflow."""
    workflow = definition.workflow
    return {
        "community_id": definition.community_id,
        "fields": [
            {
                "id": field.id,
                "label": field.label,
                "type": _field_type(field),
                "required": field.required,
                "readonly": bool(field.readonly),
                "catalog_id": _catalog_id(field),
            }
            for field in definition.field_definitions
        ],
        "workflow_states": [
            {"id": state.id, "name": state.name}
            for state in (workflow.states if workflow is not None else [])
        ],
        "workflow_screen_fields": [
            {"id": field.id, "label": field.label, "type": _field_type(field)}
            for field in definition.workflow_screen_fields
        ],
    }


def page(items: list[dict[str, Any]], next_page_token: str | None) -> dict[str, Any]:
    """Una pagina di elenco: gli elementi e il cursore della pagina successiva, se c'è."""
    return {"items": items, "next_cursor": next_page_token or None}


def _post_url(post_id: Any, web_urls: WebUrls) -> str | None:
    return web_urls.post(post_id) if isinstance(post_id, int) else None


def workflow_state(value: Any) -> dict[str, Any] | None:
    """Uno stato del workflow: id e nome."""
    state = as_dict(value)
    return {"id": state.get("id"), "name": state.get("name")} if state else None


def state_entry(state: WorkflowState | None) -> dict[str, Any] | None:
    """Lo stato corrente o nuovo del workflow letto da una facciata: id e nome, ``None`` se
    manca; uno stato arrivato vuoto dà id e nome nulli, come prima della spec 21."""
    return workflow_state(state.raw) if state is not None else None


def post_summary(item: Any, web_urls: WebUrls) -> dict[str, Any]:
    """Un post in elenco (ricerca o stream): i campi per sceglierlo, senza il testo."""
    data = as_dict(item)
    return {
        "id": data.get("id"),
        "community_id": data.get("communityId"),
        "title": data.get("title"),
        "author": person(data.get("creatorUser")),
        "created_at": local_iso(data.get("creationTimestamp")),
        "modified_at": local_iso(data.get("lastModifyTimestamp")),
        "workflow_state": workflow_state(data.get("currentWorkflowState")),
        "comments_count": data.get("commentsCount"),
        "tasks_count": data.get("tasksCount"),
        "attachments_count": data.get("attachmentsCount"),
        "web_url": _post_url(data.get("id"), web_urls),
    }


_POST_KEYS = frozenset({"communityId", "customId", "currentWorkflowState"})


def _is_post_reference(value: dict[str, Any]) -> bool:
    """Un post collegato: ha un titolo e almeno uno dei campi propri di un post."""
    return "title" in value and not _POST_KEYS.isdisjoint(value)


def _post_reference(value: dict[str, Any]) -> dict[str, Any]:
    """Un post collegato come id, titolo, id leggibile, stato del workflow ed eliminazione."""
    post: dict[str, Any] = {"id": value.get("id"), "title": value.get("title")}
    if value.get("customId"):
        post["custom_id"] = value["customId"]
    state = as_dict(value.get("currentWorkflowState"))
    if state:
        post["state"] = {"id": state.get("id"), "name": state.get("name")}
    if value.get("deleted") is True:
        post["deleted"] = True
    return post


def _custom_value(value: Any) -> Any:
    """Il valore di un campo custom, ridotto: persone, voci con etichetta, post, niente link."""
    if isinstance(value, list):
        return [_custom_value(item) for item in value]
    if isinstance(value, dict):
        if "contactEmail" in value or "caption" in value:
            return person(value)
        if "label" in value:
            return {"id": value.get("id"), "label": value.get("label")}
        if _is_post_reference(value):
            return _post_reference(value)
        return {
            key: _custom_value(item) for key, item in value.items() if "link" not in key.lower()
        }
    return value


def custom_fields(custom_data: Any, definition: PostDefinition | None) -> list[dict[str, Any]]:
    """I valori dei campi custom di un post, ciascuno con l'etichetta del campo."""
    labels = {
        field.id: field.label for field in (definition.field_definitions if definition else [])
    }
    fields: list[dict[str, Any]] = []
    for key, value in as_dict(custom_data).items():
        field_id: Any = int(key) if str(key).isdigit() else key
        fields.append(
            {"field_id": field_id, "label": labels.get(field_id), "value": _custom_value(value)}
        )
    return fields


def post_detail(post: Post, definition: PostDefinition | None, web_urls: WebUrls) -> dict[str, Any]:
    """Il dettaglio di un post, con i campi custom etichettati e gli hashtag."""
    data = as_dict(post.raw)
    return {
        "id": post.id,
        "title": post.title,
        "description": post.description_plain_text,
        "community_id": post.community_id,
        "author": person(data.get("creatorUser")),
        "created_at": local_iso(post.creation_timestamp),
        "modified_at": local_iso(post.last_modify_timestamp),
        "draft": post.draft,
        "workflow_state": workflow_state(data.get("currentWorkflowState")),
        "custom_fields": custom_fields(data.get("customData"), definition),
        "hashtags": [{"id": tag.id, "name": tag.name} for tag in post.hashtags],
        "tasks_count": data.get("tasksCount"),
        "attachments_count": data.get("attachmentsCount"),
        "web_url": _post_url(post.id, web_urls),
    }


def _raw(item: Any) -> dict[str, Any]:
    """I dati di una façade (il suo ``.raw``) o di un DTO, come ``dict``."""
    return as_dict(getattr(item, "raw", item))


def history_event(item: Any) -> dict[str, Any]:
    """Un evento della storia di un post; per gli eventi sui task, id e titolo dei task."""
    data = _raw(item)
    return {
        "id": data.get("id"),
        "type": data.get("typeDescription"),
        "type_id": data.get("typeId"),
        "date": local_iso(data.get("timestamp")),
        "author": person(data.get("authorUser")),
        "target_user": person(data.get("targetUser")),
        "tasks": [
            {"id": task.get("id"), "title": task.get("title")}
            for task in data.get("tasks") or []
            if isinstance(task, dict)
        ],
    }


def comment(item: Any) -> dict[str, Any]:
    """Un commento: id, autore, data e testo semplice."""
    data = _raw(item)
    return {
        "id": data.get("id"),
        "author": person(data.get("creatorUser")),
        "date": local_iso(data.get("creationTimestamp")),
        "text": data.get("commentPlainText"),
    }


def attachment(item: Any) -> dict[str, Any]:
    """Un allegato, solo metadati: nessun link di contenuto, di download o di anteprima."""
    data = _raw(item)
    return {
        "id": data.get("id"),
        "name": data.get("name"),
        "mime_type": data.get("contentMimeType"),
        "size": data.get("size"),
        "date": local_iso(data.get("creationTimestamp")),
        "author": person(data.get("creatorUser")),
        "task_id": data.get("taskId"),
    }


def catalog_entry(item: Any) -> dict[str, Any]:
    """Una voce di catalogo: id, etichetta e id esterno."""
    data = _raw(item)
    return {
        "id": data.get("id"),
        "label": data.get("label"),
        "external_id": data.get("externalId"),
    }


def comment_write(
    created: PostComment, *, post_id: int, client_uid: str, web_urls: WebUrls
) -> dict[str, Any]:
    """L'esito di ``add_comment``: id del commento e del post, ``client_uid`` e link al post."""
    return {
        "comment_id": created.id,
        "post_id": post_id,
        "client_uid": client_uid,
        "post_web_url": _post_url(post_id, web_urls),
    }


def post_create(
    created: PostWriteResult, *, title: str, draft: bool, client_uid: str, web_urls: WebUrls
) -> dict[str, Any]:
    """L'esito di ``create_post``: id, token per la modifica, titolo, bozza, link e
    ``client_uid``."""
    post = as_dict(created.post)
    post_id = created.post_id
    return {
        "post_id": post_id,
        "occ_token": created.next_occ_token,
        "title": post.get("title") or title,
        "draft": post.get("draft") if post.get("draft") is not None else draft,
        "web_url": _post_url(post_id, web_urls),
        "client_uid": client_uid,
    }


def _transition_state(state: WorkflowState | None) -> dict[str, Any] | None:
    # Lo stato di arrivo di una transizione: None se manca o se Interacta l'ha mandato vuoto,
    # come quando si leggeva dal dizionario grezzo (prima della spec 21).
    if state is None or not state.raw.model_dump(exclude_unset=True):
        return None
    return workflow_state(state.raw)


def _operation(transition: WorkflowTransition) -> dict[str, Any]:
    return {
        "id": transition.id,
        "name": transition.name,
        "to_state": _transition_state(transition.to_state),
        "has_screen": transition.has_screen,
    }


def post_capabilities(post_id: int, capabilities: PostCapabilities) -> dict[str, Any]:
    """Che cosa l'identità corrente può fare su un post, con le transizioni permesse; quelle
    che non sono oggetti sono saltate (spec 21)."""
    operations = [_operation(item) for item in capabilities.workflow_transitions]
    return {
        "post_id": post_id,
        "can_modify": capabilities.can_modify,
        "can_add_comment": capabilities.can_add_comment,
        "can_edit_workflow_screen_data": capabilities.can_edit_workflow_screen_data,
        "workflow_operations": operations,
    }


def workflow_operation(post_id: int, done: WorkflowOperationResult) -> dict[str, Any]:
    """L'esito di una transizione: il nuovo stato e le transizioni ora permesse."""
    return {
        "post_id": post_id,
        "state": state_entry(done.new_state),
        "workflow_operations": [_operation(item) for item in done.new_transitions],
        "can_edit_workflow_screen_data": done.new_can_edit_workflow_screen_data,
    }


def _group(value: Any) -> dict[str, Any] | None:
    data = as_dict(value)
    return {"id": data.get("id"), "name": data.get("name")} if data else None


def task_write(
    result: TaskWriteResult, web_urls: WebUrls, *, post_id: int | None = None
) -> dict[str, Any]:
    """L'esito di ``create_task`` o ``edit_task``: id, token successivo, titolo e link al post."""
    written = as_dict(result.task)
    return {
        "task_id": result.task_id,
        "occ_token": result.next_occ_token,
        "title": written.get("title"),
        "post_web_url": _post_url(written.get("postId") or post_id, web_urls),
    }


def task(item: Task, web_urls: WebUrls) -> dict[str, Any]:
    """Il dettaglio di un task, con il link al suo post e il token di concorrenza."""
    return {
        "id": item.id,
        "title": item.title,
        "description": item.description_plain_text,
        "state": item.state,
        "expiration": local_iso(item.expiration),
        "priority": item.priority,
        "assignee_user": person(item.assignee_user),
        "assignee_group": _group(item.assignee_group),
        "watchers": [
            user for user in (person(value) for value in item.watcher_users or []) if user
        ],
        "post_id": item.post_id,
        "post_web_url": _post_url(item.post_id, web_urls),
        "occ_token": item.occ_token,
    }
