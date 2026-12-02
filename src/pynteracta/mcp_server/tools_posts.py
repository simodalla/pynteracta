# SPDX-License-Identifier: Apache-2.0
"""Strumenti dei gruppi ``comments``, ``posts`` e ``workflow`` (spec 15, RF-031).

Ogni strumento di scrittura segue lo stesso schema: argomenti, tetto della sessione, rilettura
della community per l'allowlist, riletture della patch, validazione dei campi, poi una sola
richiesta di scrittura da :meth:`ServerContext.send_write` (che in prova restituisce la richiesta
senza inviarla). Un errore nato dalla richiesta di scrittura già partita è un esito sconosciuto,
mai ripetuto (RNF-009); uno nato prima ha la sua categoria normale.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Annotated, Any

from fastmcp import FastMCP
from pydantic import Field

from pynteracta._post_patch import DELTA_FORMAT, edit_base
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
    validate_values,
)
from pynteracta.mcp_server.tools_read import READ_ONLY, THIRD_PARTY_NOTICE
from pynteracta.mcp_server.tools_write import PEOPLE, WRITE
from pynteracta.mcp_server.writes import WriteGroup
from pynteracta.models.facade.communities import FieldType
from pynteracta.models.generated.external_v2 import (
    CreateCustomPostRequest,
    CreatePostCommentRequestDTO,
    EditCustomPostRequestDTO,
)

if TYPE_CHECKING:
    from pynteracta.client import InteractaClient
    from pynteracta.mcp_server.server import ServerContext

# Percorsi delle scritture, relativi all'API (riconoscono l'errore nato dalla scrittura).
COMMENT_PATH = "communication/posts/manage/create-comment/{post_id}"
CREATE_PATH = "communication/posts/manage/create-post/{community_id}"
EDIT_PATH = "communication/posts/manage/edit-post/{post_id}/{occ_token}"

MARKDOWN = (
    "Text is Markdown: blank lines and line breaks, **bold**, *italic*, [links](url), bullet "
    "and numbered lists (also nested), `#` and `##` headings, `>` quotes and `inline code` are "
    "converted; anything else stays literal text."
)
CONFIRM = "Ask the person to confirm before writing."
LIMIT = (
    "Each write sent counts against the session limit (`writes_remaining` in "
    "`get_current_identity`)."
)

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
_CREATE_POST = (
    "Create a custom post in a community enabled for writes: a title, an optional description, "
    "custom field values by field id (as in `get_post_definition`) and `draft` to create it as "
    "a draft, to be reviewed before publishing. Visibility, announcement and initial workflow "
    f"state stay as Interacta sets them by default. {MARKDOWN} {FIELDS} Required fields are "
    "checked unless the post is a draft. Returns the post id, its `occ_token`, title, `draft`, "
    f"web link and the `client_uid` sent with it. {PEOPLE} {LIMIT} {CONFIRM} If the result is "
    "`unknown_outcome`, do not call again: first look for the post with "
    "`find_post_by_client_uid`."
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
    "`formatting_lost`, custom fields (id, label, type, whether required, catalog id, "
    "`notifies` and value in the input form), `draft`, visibility, community and `occ_token`. "
    f"{FORMATTING} {THIRD_PARTY_NOTICE}"
)
_EDIT_POST = (
    "Edit a post as a patch: pass the `occ_token` read with `get_post_for_edit` and only what "
    "changes (title, description, custom fields): everything else is sent back as read. "
    "Custom fields replace the read ones key by key; null clears a field. A description you "
    "pass replaces the whole description (its formatting outside Markdown is lost); without "
    "it the description is kept as it is. A draft stays a draft: this tool never publishes. "
    f"If the post changed after you read it the result is a `conflict`. {MARKDOWN} {FIELDS} "
    f"Returns the post id, the next `occ_token` and the web link. {PEOPLE} {LIMIT} {CONFIRM} "
    "If the result is `unknown_outcome`, do not call again: first check the post with "
    "`get_post_for_edit`."
)

PostId = Annotated[int, Field(description="Id of the post.")]
CustomFields = Annotated[
    dict[str, Any] | None,
    Field(description="Custom field values by field id, in the input form described above."),
]


def post_community(ctx: ServerContext, client: InteractaClient, post_id: int) -> None:
    """Rilegge il post e rifiuta una community fuori dall'allowlist."""
    community_id = client.posts.get(post_id).community_id
    ctx.check_community(community_id if community_id is not None else 0)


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
        if not with_comment:
            described.pop("creates_comment")
        fields.append({**described, "value": value})
    return fields, lost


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
            outcome_hint=(
                "The comment may or may not have been added. Do not repeat it: first look for "
                f"it with list_post_comments (client_uid {client_uid})"
            )
        )
        with ctx.session(write) as client:
            comment = markdown_to_delta(_text(text, "text"))
            ctx.require_budget(WriteGroup.COMMENTS)
            post_community(ctx, client, post_id)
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
                WriteGroup.COMMENTS,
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
            outcome_hint=(
                "The post may or may not have been created. Do not repeat it: first look for "
                f"it with find_post_by_client_uid (client_uid {client_uid})"
            )
        )
        with ctx.session(write) as client:
            checked_title = _text(title, "title")
            delta = markdown_to_delta(description) if description is not None else None
            ctx.require_budget(WriteGroup.POSTS)
            ctx.check_community(community_id)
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
                WriteGroup.POSTS,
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
            conflict_hint=(
                "The post changed after it was read: read it again with get_post_for_edit and "
                "decide again. Nothing was retried"
            ),
            outcome_hint=(
                "The edit may or may not have been applied. Do not repeat it: first check the "
                "post with get_post_for_edit"
            ),
        )
        with ctx.session(write) as client:
            if title is None and description is None and not custom_fields:
                msg = "pass at least one of title, description and custom_fields"
                raise ArgumentError(msg)
            checked_title = _text(title, "title") if title is not None else None
            delta = markdown_to_delta(description) if description is not None else None
            ctx.require_budget(WriteGroup.POSTS)
            form = client.posts.get_for_edit(post_id)
            ctx.check_community(form.community_id if form.community_id is not None else 0)
            draft = bool(form.content_data is not None and form.content_data.draft)
            specs = specs_from_definition(
                client.communities.post_definition(form.community_id or 0)
            )
            changes = validate_values(
                specs,
                custom_fields or {},
                check_required=False,
                catalog_check=catalog_check(ctx, client),
            )
            body = edit_base(form)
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
            if (fmt := delta_format(specs, changes)) is not None:
                body["deltaAreaFormat"] = fmt
            if draft:
                # Senza ``draft`` Interacta pubblicherebbe la bozza: la modifica non pubblica.
                body["draft"] = True
            request = EditCustomPostRequestDTO.model_validate(body)
            # La modifica usa il token del modello, non quello della rilettura.
            return ctx.send_write(
                write,
                WriteGroup.POSTS,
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
