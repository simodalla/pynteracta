# SPDX-License-Identifier: Apache-2.0
"""Strumenti dei gruppi ``comments``, ``posts`` e ``workflow`` (spec 15, RF-031).

Ogni strumento di scrittura segue lo stesso schema: argomenti, tetto della sessione, rilettura
della community per l'allowlist, riletture della patch, validazione dei campi, poi una sola
richiesta di scrittura da :meth:`ServerContext.send_write` (che in prova restituisce la richiesta
senza inviarla). Un errore nato dalla richiesta di scrittura già partita è un esito sconosciuto,
mai ripetuto (RNF-009); uno nato prima ha la sua categoria normale.
"""

from __future__ import annotations

import json
import uuid
from typing import TYPE_CHECKING, Annotated, Any

from fastmcp import FastMCP
from pydantic import Field

from pynteracta._post_patch import (
    DELTA_FORMAT,
    drop_readonly,
    edit_base,
    readonly_fields,
    screen_base,
)
from pynteracta.api._utils import build_write_body
from pynteracta.exceptions import NotFoundError
from pynteracta.mcp_server import results
from pynteracta.mcp_server.delta import delta_to_markdown, markdown_to_delta
from pynteracta.mcp_server.errors import ArgumentError, WritePhase
from pynteracta.mcp_server.fields import (
    CatalogCheck,
    FieldSpec,
    read_input_value,
    require_fields,
    specs_from_definition,
    specs_from_screen,
    validate_values,
)
from pynteracta.mcp_server.tools_read import READ_ONLY, THIRD_PARTY_NOTICE
from pynteracta.mcp_server.tools_write import LIMIT, PEOPLE, WRITE
from pynteracta.mcp_server.writes import WriteGroup
from pynteracta.models.facade.communities import FieldType
from pynteracta.models.generated.external_v2 import (
    CreateCustomPostRequest,
    CreatePostCommentRequestDTO,
    EditCustomPostRequestDTO,
    EditPostWorkflowScreenDataRequestDTO,
    ExecutePostWorkflowOperationRequestDTO,
)

if TYPE_CHECKING:
    from pynteracta.client import InteractaClient
    from pynteracta.mcp_server.server import ServerContext
    from pynteracta.models.facade.posts_write import WorkflowScreen

# Percorsi delle scritture, relativi all'API (riconoscono l'errore nato dalla scrittura).
COMMENT_PATH = "communication/posts/manage/create-comment/{post_id}"
CREATE_PATH = "communication/posts/manage/create-post/{community_id}"
EDIT_PATH = "communication/posts/manage/edit-post/{post_id}/{occ_token}"
EXECUTE_PATH = "communication/posts/manage/execute-post-workflow-operation/{post_id}/{operation_id}"
EDIT_SCREEN_PATH = (
    "communication/posts/manage/edit-post-workflow-screen-data/{post_id}/{screen_occ_token}"
)

MARKDOWN = (
    "Text is Markdown: blank lines and line breaks, **bold**, *italic*, [links](url), bullet "
    "and numbered lists (also nested), `>` quotes and `inline code` are converted; bare "
    "`http://`, `https://` and `www.` addresses become links; only `http`, `https` and `mailto` "
    "links, or links without a scheme, are kept as links; `#` headings of any level become bold "
    "lines; anything else stays literal text."
)
CONFIRM = "Ask the person to confirm before writing."

_ADD_COMMENT = (
    "Add a comment to a post, optionally as a reply to another comment "
    f"(`parent_comment_id`); no attachments. {MARKDOWN} Returns the comment id, the post id, "
    f"the `client_uid` sent with the comment and the web link of the post. {LIMIT} {CONFIRM} "
    "If the result is `unknown_outcome`, do not call again: first look for the comment with "
    "`list_post_comments`."
)

FIELDS = (
    "Field values use the input form returned by `get_post_for_edit` and "
    "`get_workflow_screen`: DELTA_AREA as Markdown, DATETIME as ISO 8601 with a time zone "
    "offset, DATE as YYYY-MM-DD, LINK as an http(s) URL or `{url, label}`, entries, posts and "
    "people as lists of integer ids; null clears a field. FEEDBACK fields cannot be written. "
    "People written in a field with `notifies: true` are notified by Interacta and may gain "
    "access to the post."
)
READONLY = "Fields with `readonly: true` cannot be written: do not pass them, not even as null."
_CREATE_POST = (
    "Create a custom post in a community enabled for writes: a title, an optional description, "
    "custom field values by field id (as in `get_post_definition`) and `draft` to create it as "
    "a draft, to be reviewed before publishing. Visibility, announcement and initial workflow "
    f"state stay as Interacta sets them by default. {MARKDOWN} {FIELDS} {READONLY} "
    "Required fields are checked unless the post is a draft. Returns the post id, its "
    f"`occ_token`, title, `draft`, web link and the `client_uid` sent with it. {PEOPLE} {LIMIT} "
    f"{CONFIRM} If the result is `unknown_outcome`, do not call again: first look for the post "
    "with `find_post_by_client_uid`."
)
_FIND_BY_CLIENT_UID = (
    "Find the post created with a `client_uid` (as returned by `create_post` or named in an "
    "`unknown_outcome` error). Returns the post in the short form of `search_posts`, or "
    "`post: null` when no post has that `client_uid`."
)

FORMATTING = (
    "Text is returned as Markdown; `formatting_lost: true` means the text had formatting this "
    "server cannot show (underline, colours, mentions, images...), lost if you write it back."
)
_GET_POST_FOR_EDIT = (
    "Get the editable data of a post, to pass to `edit_post`: title, description as Markdown, "
    "`formatting_lost`, custom fields (id, label, type, whether required, `readonly`, "
    "catalog id, `notifies` and value in the input form), `draft`, visibility, "
    f"community and `occ_token`. {FORMATTING} {THIRD_PARTY_NOTICE}"
)
_EDIT_POST = (
    "Edit a post as a patch: pass the `occ_token` read with `get_post_for_edit` and only what "
    "changes (title, description, custom fields): everything else is sent back as read. "
    "Custom fields replace the read ones key by key; null clears a field. A description you "
    "pass replaces the whole description (its formatting outside Markdown is lost); without "
    "it the description is kept as it is. A draft stays a draft: this tool never publishes. "
    f"If the post changed after you read it the result is a `conflict`. {MARKDOWN} {FIELDS} "
    f"{READONLY} Returns the post id, the next `occ_token` and the web link. {PEOPLE} {LIMIT} "
    f"{CONFIRM} If the result is `unknown_outcome`, do not call again: first check the post with "
    "`get_post_for_edit`."
)

SCREEN_NOTES = (
    "Screen fields with `creates_comment: true` become a comment on the post, visible to "
    "everyone who can see it."
)
NOT_EDITABLE = "the current state has no editable screen fields"
_GET_WORKFLOW_SCREEN = (
    "Get the workflow screen of a post, to pass to `execute_workflow_operation` or "
    "`edit_workflow_screen`: without `operation_id` the screen of the current state, with it "
    "the screen of that transition (see `get_post_capabilities`). Returns the state, the fields "
    "(id, label, type, whether required, catalog id, `notifies`, `creates_comment` and value in "
    "the input form) and `screen_occ_token`; a `message` says when there are no fields or the "
    f"current state has no editable screen. {FORMATTING} {THIRD_PARTY_NOTICE}"
)
_EXECUTE_WORKFLOW_OPERATION = (
    "Move a post along its workflow with one of the transitions `get_post_capabilities` lists "
    "as permitted. If the transition has a screen, read it with `get_workflow_screen` and "
    "`operation_id`, then pass its `screen_occ_token` and only the screen fields that change: "
    "the others are sent back as read. "
    f"{FIELDS} {SCREEN_NOTES} Returns the new state, the transitions now permitted and "
    f"the web link. {PEOPLE} {LIMIT} {CONFIRM} If the result is `unknown_outcome`, do not call "
    "again: first check the state of the post with `get_post`."
)
_EDIT_WORKFLOW_SCREEN = (
    "Edit the screen fields of the current workflow state as a patch: pass the "
    "`screen_occ_token` read with `get_workflow_screen` and only the fields that change; the "
    "others are sent back as read. If the screen changed after you read it the result is a "
    f"`conflict`. {FIELDS} {SCREEN_NOTES} Returns the post id, the next `screen_occ_token` and "
    f"the web link. {PEOPLE} {LIMIT} {CONFIRM} If the result is `unknown_outcome`, do not call "
    "again: first check the screen with `get_workflow_screen`."
)

PostId = Annotated[int, Field(description="Id of the post.")]
CustomFields = Annotated[
    dict[str, Any] | None,
    Field(description="Custom field values by field id, in the input form described above."),
]


def post_community(
    ctx: ServerContext, client: InteractaClient, post_id: int, write: WritePhase
) -> None:
    """Rilegge il post e rifiuta una community fuori dall'allowlist."""
    community_id = client.posts.get(post_id).community_id
    ctx.check_community(community_id if community_id is not None else 0, write)


def catalog_check(ctx: ServerContext, client: InteractaClient) -> CatalogCheck:
    """Il controllo delle voci di catalogo per la sessione, con la cache del contesto."""

    def load(catalog_id: int) -> set[int]:
        return {
            entry.id
            for entry in client.catalogs.iterate_entries(catalog_id, page_size=50)
            if entry.id is not None
        }

    return ctx.catalogs.checker(ctx.source.budget_key(), load)


def delta_format(specs: dict[int, FieldSpec], values: dict[int, Any]) -> int | None:
    """``deltaAreaFormat`` ``1`` se tra i valori c'è un campo ``DELTA_AREA``."""
    delta = any(
        specs[field_id].type is FieldType.DELTA_AREA for field_id in values if field_id in specs
    )
    return DELTA_FORMAT if delta else None


def _full_delta(value: Any) -> Any:
    """Un valore ``DELTA_AREA`` nella forma di scrittura ``{"ops": [...]}`` (stringa JSON).

    Interacta rilegge i campi ``DELTA_AREA`` come sola lista ``[...]``; in scrittura è
    verificata solo la forma completa con ``deltaAreaFormat: 1`` (15-C40). Ogni altro valore
    resta com'è.
    """
    parsed = value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except ValueError:
            return value
    if isinstance(parsed, list):
        return json.dumps({"ops": parsed}, ensure_ascii=False)
    if isinstance(parsed, dict) and not isinstance(value, str):
        return json.dumps(parsed, ensure_ascii=False)
    return value


def write_delta_areas(specs: dict[int, FieldSpec], data: dict[str, Any]) -> int | None:
    """Porta nella forma completa i ``DELTA_AREA`` dei valori da inviare, riletti compresi.

    Restituisce ``deltaAreaFormat`` ``1`` se c'è almeno un ``DELTA_AREA`` non vuoto, ``None``
    altrimenti.
    """
    found = False
    for key, value in data.items():
        spec = specs.get(int(key))
        if spec is None or spec.type is not FieldType.DELTA_AREA or value is None:
            continue
        data[key] = _full_delta(value)
        found = True
    return DELTA_FORMAT if found else None


def input_fields(
    specs: dict[int, FieldSpec], values: dict[str, Any] | None, *, with_comment: bool = False
) -> tuple[list[dict[str, Any]], bool]:
    """I campi letti nella forma d'ingresso, con la loro descrizione, e se si è persa
    formattazione."""
    fields: list[dict[str, Any]] = []
    lost = False
    read = values or {}
    for spec in specs.values():
        value, field_lost = read_input_value(spec, read.get(str(spec.id)))
        lost = lost or field_lost
        described = spec.describe()
        if not with_comment:  # campi del post: ``readonly`` vale solo per loro
            described.pop("creates_comment")
            described["readonly"] = spec.readonly
        fields.append({**described, "value": value})
    return fields, lost


def screen_specs(screen: WorkflowScreen) -> dict[int, FieldSpec]:
    """I campi di uno screen letto."""
    return specs_from_screen(results.as_dict(screen.raw.screen))


def merge_screen(
    ctx: ServerContext,
    client: InteractaClient,
    screen: WorkflowScreen,
    fields: dict[str, Any],
) -> dict[str, Any]:
    """Corpo di una scrittura dello screen: i valori letti, sostituiti chiave per chiave da
    quelli passati e validati contro i metadati dello screen (RF-031)."""
    specs = screen_specs(screen)
    changes = validate_values(
        specs, fields, check_required=False, catalog_check=catalog_check(ctx, client)
    )
    data = {
        **screen_base(screen)["screenData"],
        **{str(key): value for key, value in changes.items()},
    }
    require_fields(specs, {int(key): value for key, value in data.items()})
    body: dict[str, Any] = {"screenData": data}
    if (fmt := write_delta_areas(specs, data)) is not None:
        body["deltaAreaFormat"] = fmt
    return body


def _text(value: str, name: str) -> str:
    """Un testo obbligatorio non può essere vuoto o di soli spazi."""
    if not value.strip():
        msg = f"{name} must not be empty"
        raise ArgumentError(msg)
    return value


def register_comment_tools(mcp: FastMCP[Any], ctx: ServerContext) -> None:
    """Registra gli strumenti del gruppo ``comments``."""

    @mcp.tool(description=_ADD_COMMENT, annotations=WRITE)
    def add_comment(
        post_id: PostId,
        text: Annotated[str, Field(description="Text of the comment, in Markdown.")],
        parent_comment_id: Annotated[
            int | None, Field(description="Id of the comment this one replies to.")
        ] = None,
    ) -> dict[str, Any]:
        client_uid = str(uuid.uuid4())
        write = WritePhase(
            tool="add_comment",
            group=WriteGroup.COMMENTS,
            conflict_hint=(
                "Interacta reported a conflict: read the post again with get_post and decide "
                "again. Nothing was retried"
            ),
            outcome_hint=(
                "The comment may or may not have been added. Do not repeat it: first look for "
                f"it with list_post_comments (client_uid {client_uid})"
            ),
        )
        write.note(post_id=post_id)
        with ctx.session(write) as client:
            comment = markdown_to_delta(_text(text, "text"))
            ctx.require_budget()
            post_community(ctx, client, post_id, write)
            fields: dict[str, Any] = {
                "comment": comment,
                "comment_format": DELTA_FORMAT,
                "client_uid": client_uid,
                "parent_comment_id": parent_comment_id,
            }
            body = build_write_body(**fields)
            CreatePostCommentRequestDTO.model_validate(body)
            return ctx.send_write(
                write,
                "POST",
                COMMENT_PATH.format(post_id=post_id),
                body,
                send=lambda: client.posts.add_comment(post_id, **fields),
                result=lambda created: results.comment_write(
                    created, post_id=post_id, client_uid=client_uid, web_urls=client.web_urls
                ),
            )


def register_post_tools(mcp: FastMCP[Any], ctx: ServerContext) -> None:
    """Registra gli strumenti del gruppo ``posts``."""

    @mcp.tool(description=_CREATE_POST, annotations=WRITE)
    def create_post(
        community_id: Annotated[int, Field(description="Id of the community.")],
        title: Annotated[str, Field(description="Title of the post.")],
        description: Annotated[
            str | None, Field(description="Description of the post, in Markdown.")
        ] = None,
        custom_fields: CustomFields = None,
        draft: Annotated[bool, Field(description="Create the post as a draft.")] = False,
    ) -> dict[str, Any]:
        client_uid = str(uuid.uuid4())
        write = WritePhase(
            tool="create_post",
            group=WriteGroup.POSTS,
            conflict_hint=(
                "Interacta reported a conflict. Nothing was retried: look for the post with "
                f"find_post_by_client_uid (client_uid {client_uid}) before creating it again"
            ),
            outcome_hint=(
                "The post may or may not have been created. Do not repeat it: first look for "
                f"it with find_post_by_client_uid (client_uid {client_uid})"
            ),
        )
        with ctx.session(write) as client:
            checked_title = _text(title, "title")
            delta = markdown_to_delta(description) if description is not None else None
            ctx.require_budget()
            ctx.check_community(community_id, write)
            specs = specs_from_definition(client.communities.post_definition(community_id))
            values = validate_values(
                specs,
                custom_fields or {},
                check_required=not draft,
                catalog_check=catalog_check(ctx, client),
            )
            # ``announcement`` è obbligatorio nel DTO: ``false`` è il valore predefinito.
            body = build_write_body(
                announcement=False,
                title=checked_title,
                description=delta,
                description_format=DELTA_FORMAT if delta is not None else None,
                custom_data={str(key): value for key, value in values.items()} or None,
                delta_area_format=delta_format(specs, values),
                draft=draft,
                client_uid=client_uid,
            )
            CreateCustomPostRequest.model_validate(body)
            return ctx.send_write(
                write,
                "POST",
                CREATE_PATH.format(community_id=community_id),
                body,
                send=lambda: client.posts._send_create(community_id, body),
                result=lambda created: results.post_create(
                    created,
                    title=checked_title,
                    draft=draft,
                    client_uid=client_uid,
                    web_urls=client.web_urls,
                ),
            )

    @mcp.tool(description=_FIND_BY_CLIENT_UID, annotations=READ_ONLY)
    def find_post_by_client_uid(
        client_uid: Annotated[str, Field(description="The `client_uid` of the post.")],
    ) -> dict[str, Any]:
        with ctx.session() as client:
            try:
                post = client.posts.get_by_client_uid(client_uid)
            except NotFoundError:
                return {"post": None}
            return {"post": results.post_summary(post.raw, client.web_urls)}

    _register_edit_tools(mcp, ctx)


def _register_edit_tools(mcp: FastMCP[Any], ctx: ServerContext) -> None:
    """Registra la lettura per la modifica e la modifica come patch (gruppo ``posts``)."""

    @mcp.tool(description=_GET_POST_FOR_EDIT, annotations=READ_ONLY)
    def get_post_for_edit(post_id: PostId) -> dict[str, Any]:
        with ctx.session() as client:
            form = client.posts.get_for_edit(post_id)
            content = form.content_data
            specs = (
                specs_from_definition(client.communities.post_definition(form.community_id))
                if form.community_id is not None
                else {}
            )
            description, description_lost = delta_to_markdown(
                content.descriptionDelta if content is not None else None
            )
            fields, fields_lost = input_fields(
                specs, content.customData if content is not None else None
            )
            return {
                "post_id": post_id,
                "community_id": form.community_id,
                "title": content.title if content is not None else None,
                "description": description,
                "formatting_lost": description_lost or fields_lost,
                "custom_fields": fields,
                "draft": bool(content.draft) if content is not None else False,
                "visibility": content.visibility if content is not None else None,
                "occ_token": form.occ_token,
            }

    @mcp.tool(description=_EDIT_POST, annotations=WRITE)
    def edit_post(
        post_id: PostId,
        occ_token: Annotated[
            int, Field(description="Concurrency token, as read with `get_post_for_edit`.")
        ],
        title: Annotated[str | None, Field(description="New title.")] = None,
        description: Annotated[
            str | None, Field(description="New description, in Markdown; replaces it all.")
        ] = None,
        custom_fields: CustomFields = None,
    ) -> dict[str, Any]:
        write = WritePhase(
            tool="edit_post",
            group=WriteGroup.POSTS,
            conflict_hint=(
                "The post changed after it was read: read it again with get_post_for_edit and "
                "decide again. Nothing was retried"
            ),
            outcome_hint=(
                "The edit may or may not have been applied. Do not repeat it: first check the "
                "post with get_post_for_edit"
            ),
        )
        write.note(post_id=post_id)
        with ctx.session(write) as client:
            if title is None and description is None and not custom_fields:
                msg = "pass at least one of title, description and custom_fields"
                raise ArgumentError(msg)
            checked_title = _text(title, "title") if title is not None else None
            delta = markdown_to_delta(description) if description is not None else None
            ctx.require_budget()
            form = client.posts.get_for_edit(post_id)
            ctx.check_community(form.community_id if form.community_id is not None else 0, write)
            draft = bool(form.content_data is not None and form.content_data.draft)
            definition = client.communities.post_definition(form.community_id or 0)
            specs = specs_from_definition(definition)
            changes = validate_values(
                specs,
                custom_fields or {},
                check_required=False,
                catalog_check=catalog_check(ctx, client),
            )
            # Interacta rifiuta un corpo con un campo ``readonly``, anche invariato (spec 23).
            body = drop_readonly(edit_base(form), readonly_fields(definition))
            custom = {
                **(body.get("customData") or {}),
                **{str(key): value for key, value in changes.items()},
            }
            if not draft:
                # Interacta controlla gli obbligatori solo alla pubblicazione (15-C46).
                require_fields(specs, {int(key): value for key, value in custom.items()})
            if custom:
                body["customData"] = custom
            if checked_title is not None:
                body["title"] = checked_title
            if delta is not None:
                body["description"] = delta
                body["descriptionFormat"] = DELTA_FORMAT
            if (fmt := write_delta_areas(specs, custom)) is not None:
                body["deltaAreaFormat"] = fmt
            if draft:
                # Senza ``draft`` Interacta pubblicherebbe la bozza: la modifica non pubblica.
                body["draft"] = True
            request = EditCustomPostRequestDTO.model_validate(body)
            # La modifica usa il token del modello, non quello della rilettura.
            return ctx.send_write(
                write,
                "PUT",
                EDIT_PATH.format(post_id=post_id, occ_token=occ_token),
                request.model_dump(mode="json", exclude_none=True),
                send=lambda: client.posts.edit_raw(post_id, occ_token, request),
                result=lambda edited: {
                    "post_id": post_id,
                    "occ_token": edited.next_occ_token,
                    "web_url": client.web_urls.post(post_id),
                },
            )


def register_workflow_tools(mcp: FastMCP[Any], ctx: ServerContext) -> None:
    """Registra gli strumenti del gruppo ``workflow``."""

    @mcp.tool(description=_GET_WORKFLOW_SCREEN, annotations=READ_ONLY)
    def get_workflow_screen(
        post_id: PostId,
        operation_id: Annotated[
            int | None,
            Field(description="Id of a permitted transition; omit for the current state."),
        ] = None,
    ) -> dict[str, Any]:
        with ctx.session() as client:
            if (
                operation_id is None
                and not client.posts.capabilities(post_id).can_edit_workflow_screen_data
            ):
                # Interacta risponderebbe 403: lo screen non si chiede (15-C47).
                post = results.as_dict(client.posts.get(post_id).raw)
                return {
                    "post_id": post_id,
                    "operation_id": None,
                    "state": results.workflow_state(post.get("currentWorkflowState")),
                    "fields": [],
                    "screen_occ_token": None,
                    "message": "The current state has no editable screen.",
                }
            screen = client.posts.get_workflow_screen(post_id, operation_id=operation_id)
            fields, lost = input_fields(screen_specs(screen), screen.screen_data, with_comment=True)
            data: dict[str, Any] = {
                "post_id": post_id,
                "operation_id": operation_id,
                "state": results.state_entry(screen.workflow_state),
                "fields": fields,
                "formatting_lost": lost,
                "screen_occ_token": screen.screen_occ_token,
            }
            if not fields:
                data["message"] = "This screen has no fields."
            return data

    @mcp.tool(description=_EXECUTE_WORKFLOW_OPERATION, annotations=WRITE)
    def execute_workflow_operation(
        post_id: PostId,
        operation_id: Annotated[
            int, Field(description="Id of a permitted transition, from get_post_capabilities.")
        ],
        screen_occ_token: Annotated[
            int | None,
            Field(description="Screen token read with get_workflow_screen and operation_id."),
        ] = None,
        screen_fields: Annotated[
            dict[str, Any] | None,
            Field(description="Screen field values that change, by field id."),
        ] = None,
    ) -> dict[str, Any]:
        write = WritePhase(
            tool="execute_workflow_operation",
            group=WriteGroup.WORKFLOW,
            conflict_hint=(
                "The screen changed after it was read: read it again with get_workflow_screen "
                "and decide again. Nothing was retried"
            ),
            outcome_hint=(
                "The transition may or may not have been applied. Do not repeat it: first "
                "check the state of the post with get_post"
            ),
        )
        write.note(post_id=post_id)
        with ctx.session(write) as client:
            ctx.require_budget()
            post_community(ctx, client, post_id, write)
            operation = next(
                (
                    item
                    for item in results.post_capabilities(
                        post_id, client.posts.capabilities(post_id)
                    )["workflow_operations"]
                    if item["id"] == operation_id
                ),
                None,
            )
            if operation is None:
                msg = (
                    f"operation {operation_id} is not permitted on post {post_id} now: see "
                    "get_post_capabilities"
                )
                raise ArgumentError(msg)
            body: dict[str, Any] = {}
            if operation["has_screen"]:
                if screen_occ_token is None:
                    msg = (
                        "this operation has a screen: pass the screen_occ_token read with "
                        "get_workflow_screen and operation_id"
                    )
                    raise ArgumentError(msg)
                screen = client.posts.get_workflow_screen(post_id, operation_id=operation_id)
                body = merge_screen(ctx, client, screen, screen_fields or {})
                body["screenOccToken"] = screen_occ_token
            elif screen_fields:
                msg = "this operation has no screen: screen_fields cannot be passed"
                raise ArgumentError(msg)
            request = ExecutePostWorkflowOperationRequestDTO.model_validate(body)
            return ctx.send_write(
                write,
                "POST",
                EXECUTE_PATH.format(post_id=post_id, operation_id=operation_id),
                request.model_dump(mode="json", exclude_none=True),
                send=lambda: client.posts.execute_workflow_operation_raw(
                    post_id, operation_id, request
                ),
                result=lambda done: {
                    **results.workflow_operation(post_id, done),
                    "web_url": client.web_urls.post(post_id),
                },
            )

    @mcp.tool(description=_EDIT_WORKFLOW_SCREEN, annotations=WRITE)
    def edit_workflow_screen(
        post_id: PostId,
        screen_occ_token: Annotated[
            int, Field(description="Screen token, as read with get_workflow_screen.")
        ],
        screen_fields: Annotated[
            dict[str, Any], Field(description="Screen field values that change, by field id.")
        ],
    ) -> dict[str, Any]:
        write = WritePhase(
            tool="edit_workflow_screen",
            group=WriteGroup.WORKFLOW,
            conflict_hint=(
                "The screen changed after it was read: read it again with get_workflow_screen "
                "and decide again. Nothing was retried"
            ),
            outcome_hint=(
                "The edit may or may not have been applied. Do not repeat it: first check the "
                "screen with get_workflow_screen"
            ),
        )
        write.note(post_id=post_id)
        with ctx.session(write) as client:
            if not screen_fields:
                msg = "pass at least one field in screen_fields"
                raise ArgumentError(msg)
            ctx.require_budget()
            post_community(ctx, client, post_id, write)
            if not client.posts.capabilities(post_id).can_edit_workflow_screen_data:
                raise ArgumentError(NOT_EDITABLE)
            screen = client.posts.get_workflow_screen(post_id)
            if not screen_specs(screen):
                raise ArgumentError(NOT_EDITABLE)
            request = EditPostWorkflowScreenDataRequestDTO.model_validate(
                merge_screen(ctx, client, screen, screen_fields)
            )
            return ctx.send_write(
                write,
                "PUT",
                EDIT_SCREEN_PATH.format(post_id=post_id, screen_occ_token=screen_occ_token),
                request.model_dump(mode="json", exclude_none=True),
                send=lambda: client.posts.edit_workflow_screen_raw(
                    post_id, screen_occ_token, request
                ),
                result=lambda done: {
                    "post_id": post_id,
                    "screen_occ_token": done.next_screen_occ_token,
                    "web_url": client.web_urls.post(post_id),
                },
            )
