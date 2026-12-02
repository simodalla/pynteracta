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

from pynteracta._post_patch import DELTA_FORMAT
from pynteracta.api._utils import build_write_body
from pynteracta.mcp_server import results
from pynteracta.mcp_server.delta import markdown_to_delta
from pynteracta.mcp_server.errors import ArgumentError, WritePhase
from pynteracta.mcp_server.tools_write import WRITE
from pynteracta.mcp_server.writes import WriteGroup
from pynteracta.models.generated.external_v2 import CreatePostCommentRequestDTO

if TYPE_CHECKING:
    from pynteracta.client import InteractaClient
    from pynteracta.mcp_server.server import ServerContext

# Percorsi delle scritture, relativi all'API (riconoscono l'errore nato dalla scrittura).
COMMENT_PATH = "communication/posts/manage/create-comment/{post_id}"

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

PostId = Annotated[int, Field(description="Id of the post.")]


def post_community(ctx: ServerContext, client: InteractaClient, post_id: int) -> None:
    """Rilegge il post e rifiuta una community fuori dall'allowlist."""
    community_id = client.posts.get(post_id).community_id
    ctx.check_community(community_id if community_id is not None else 0)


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
