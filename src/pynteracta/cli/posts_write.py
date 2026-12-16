# SPDX-License-Identifier: Apache-2.0
"""Comandi di scrittura dei post (spec 03), registrati sul gruppo ``posts`` di ``cli/posts.py``.

I testi della CLI (help, prompt, messaggi) sono in inglese, come il resto della CLI. Ogni comando
invia una sola richiesta di scrittura e non riprova mai: un ``409`` esce con il codice ``9``.
"""

from __future__ import annotations

import json
import pathlib
from typing import Annotated, Any, cast

import typer

# `to_write_value` e `to_write_values` restano importabili da qui (test e integrazione).
from pynteracta._post_patch import (  # noqa: F401
    DELTA_FORMAT,
    PLAIN_TEXT_FORMAT,
    copy_base,
    drop_readonly,
    edit_base,
    merge_custom_data,
    readonly_fields,
    screen_base,
    to_write_value,
    to_write_values,
)
from pynteracta.cli._common import (
    EXIT_CONFIG,
    EXIT_GENERIC,
    EXIT_SUCCESS,
    CliState,
    EpochMs,
    ExportFormatOption,
    ExportOption,
    FieldsOption,
    FullOption,
    OutputOption,
    build_client,
    confirm_destructive,
    handle_error,
    load_json_body,
    make_console,
    render_output,
    resolve_output,
    validate_export_options,
    validate_full_fields,
)
from pynteracta.cli._write import (
    DEFAULT_TIMEZONE,
    AttachOption,
    append_attachments,
    merge_body,
    parse_id_path_pairs,
    parse_kv_values,
    parse_zoned_datetime,
    upload_all,
    validate_body,
)
from pynteracta.cli.posts import app
from pynteracta.client import InteractaClient
from pynteracta.exceptions import InteractaError
from pynteracta.models.facade.posts_write import (
    PostAttachmentsWriteResult,
    PostComment,
    PostForCopy,
    PostForCreate,
    PostForEdit,
    PostWriteResult,
    WorkflowOperationResult,
    WorkflowScreen,
    WorkflowScreenWriteResult,
)
from pynteracta.models.facade.users import display_name
from pynteracta.models.generated.external_v2 import (
    CopyCustomPostRequestDTO,
    CreateCustomPostRequest,
    CreatePostCommentRequestDTO,
    EditCustomPostRequestDTO,
    EditPostCustomDataRequestDTO,
    EditPostWorkflowScreenDataRequestDTO,
    ExecutePostWorkflowOperationRequestDTO,
)

# Nomi brevi dei formati, usati anche da ``cli/posts_event.py``.
_PLAIN_TEXT = PLAIN_TEXT_FORMAT
_DELTA = DELTA_FORMAT

# --- opzioni condivise --------------------------------------------------------------------

TitleOption = Annotated[str | None, typer.Option("--title", help="Post title.")]
DescriptionOption = Annotated[
    str | None,
    typer.Option("--description", help="Plain-text description (sent with descriptionFormat 2)."),
]
CustomDataOption = Annotated[
    list[str] | None,
    typer.Option(
        "--custom-data",
        help=(
            "Custom field value as FIELD_ID=VALUE (repeatable); true/false and integers are "
            "typed, anything else is a string. Use --json for list or object values."
        ),
    ),
]
WatcherUserOption = Annotated[
    list[int] | None, typer.Option("--watcher-user", help="Watcher user ID (repeatable).")
]
VisibilityOption = Annotated[
    int | None, typer.Option("--visibility", help="Visibility: 1 = private, 2 = public.")
]
AnnouncementOption = Annotated[
    bool, typer.Option("--announcement", help="Mark the post as an announcement.")
]
DraftOption = Annotated[bool, typer.Option("--draft", help="Save the post as a draft.")]
ScheduledPublicationOption = Annotated[
    str | None,
    typer.Option(
        "--scheduled-publication",
        help=(
            "Scheduled publication date-time, ISO 8601 (e.g. 2026-12-31T18:00). Without an "
            "offset it is read in the --timezone zone."
        ),
    ),
]
TimezoneOption = Annotated[
    str,
    typer.Option(
        "--timezone",
        help=(f"IANA time zone for date-times without an offset (default {DEFAULT_TIMEZONE})."),
    ),
]
WorkflowInitStateOption = Annotated[
    int | None,
    typer.Option("--workflow-init-state", help="Initial workflow state ID, if allowed."),
]
ClientUidOption = Annotated[
    str | None,
    typer.Option("--client-uid", help="Client-side identifier (find the post again by it)."),
]
JsonBodyOption = Annotated[
    str | None,
    typer.Option(
        "--json",
        help=(
            "Full request body as JSON: a file path, or '-' to read stdin. Needed for "
            "attachments and non-scalar custom values. Flags override the keys they set; "
            "customData is merged field by field."
        ),
    ),
]
RemoveWatcherUserOption = Annotated[
    list[int] | None,
    typer.Option("--remove-watcher-user", help="Watcher user ID to remove (repeatable)."),
]
OccTokenOption = Annotated[
    int | None,
    typer.Option(
        "--occ-token",
        help=(
            "Concurrency token to send instead of the one just read (the post is always read "
            "to keep the fields you do not change). A 409 (token mismatch) exits with code 9; "
            "nothing is retried."
        ),
    ),
]
NoAttachmentsOption = Annotated[
    bool,
    typer.Option("--no-attachments", help="Do not load attachments (loadAttachments=false)."),
]


# --- funzioni pure ------------------------------------------------------------------------


def _keep_draft(base: dict[str, Any], form: PostForEdit) -> dict[str, Any]:
    """Rimanda ``draft: true`` se il post letto è una bozza.

    Interacta tratta ``edit-post`` senza ``draft`` come una pubblicazione: la bozza diventa
    pubblicata. Su un post pubblicato ``draft`` non si manda (``draft: true`` è
    ``400 ALREADY_PUBLISHED``). Sta nella base, quindi ``--json`` e ``--draft`` la superano.
    Una bozza programmata resta programmata: ``scheduledPublication`` non va rimandata, Interacta
    la conserva (verificato sul tenant il 2026-12-02).
    """
    content = form.content_data
    if content is not None and content.draft:
        return {**base, "draft": True}
    return base


def _patch_body(
    base: dict[str, Any],
    json_part: dict[str, Any],
    custom_flags: dict[str, Any],
    *,
    description: str | None,
    **flags: Any,
) -> dict[str, Any]:
    """Letto < ``--json`` < flag; ``customData`` unito campo per campo; ``--description`` in
    testo semplice."""
    merged = merge_body(
        {**base, **json_part},
        description=description,
        description_format=_PLAIN_TEXT if description is not None else None,
        **flags,
    )
    if custom_flags or "customData" in base or "customData" in json_part:
        merged["customData"] = merge_custom_data(base, json_part, custom_flags)
    return merged


def _writable_base(
    client: InteractaClient, base: dict[str, Any], community_id: int | None
) -> dict[str, Any]:
    """La base riletta senza i campi ``readonly`` della community (spec 23).

    Interacta rifiuta una scrittura che ne contiene uno, anche invariato. La definizione si legge
    solo se ci sono campi custom da controllare e si conosce la community; un errore nella lettura
    risale, prima di ogni upload e scrittura. I campi dati dalla persona si aggiungono dopo e si
    inviano comunque.
    """
    if community_id is None or not base.get("customData"):
        return base
    return drop_readonly(base, readonly_fields(client.communities.post_definition(community_id)))


def _copy_readonly(
    client: InteractaClient, base: dict[str, Any], post_id: int
) -> dict[int, str | None]:
    """I campi ``readonly`` della community del post da copiare.

    ``post-data-for-copy`` non dice la community: si legge dal dettaglio del post, e solo se ci
    sono campi custom da controllare.
    """
    if not base.get("customData"):
        return {}
    community_id = client.posts.get(post_id).community_id
    if community_id is None:
        return {}
    return readonly_fields(client.communities.post_definition(community_id))


def _is_blank(value: Any) -> bool:
    """Un valore letto che a chi guarda il post appare vuoto.

    Comprende un flag spento e un delta senza testo né oggetti, come dato o come stringa JSON.
    """
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except ValueError:
            return not value.strip()
        value = parsed if isinstance(parsed, dict) else value
    if isinstance(value, dict) and isinstance(value.get("ops"), list):
        inserts = [op.get("insert") for op in value["ops"] if isinstance(op, dict)]
        return all(isinstance(text, str) and not text.strip() for text in inserts)
    return value is None or value is False or value in ("", [])


def _warn_not_copied(
    base: dict[str, Any], sent: dict[str, Any], readonly: dict[int, str | None]
) -> None:
    """Avvisa, sullo standard error, dei campi ``readonly`` compilati che la copia non ha.

    Solo id ed etichetta: il valore non si ripete.
    """
    read: dict[str, Any] = base.get("customData") or {}
    given: dict[str, Any] = sent.get("customData") or {}
    names = [
        f"{field_id} ({label})" if label else str(field_id)
        for field_id, label in readonly.items()
        if not _is_blank(read.get(str(field_id))) and str(field_id) not in given
    ]
    if names:
        typer.echo(f"Read-only fields not copied: {', '.join(names)}.", err=True)


def _merge_screen_data(
    base: dict[str, Any], json_part: dict[str, Any], flags: dict[str, Any]
) -> dict[str, Any]:
    """``screenData`` unito campo per campo: flag > ``--json`` > letto."""
    return {**(base.get("screenData") or {}), **(json_part.get("screenData") or {}), **flags}


def _token_or_exit(token: int | None, post_id: int) -> int:
    if token is None:
        typer.echo(
            f"Post {post_id} has no occToken in the server response: pass --occ-token explicitly.",
            err=True,
        )
        raise typer.Exit(EXIT_GENERIC)
    return token


def _root(value: Any) -> Any:
    return getattr(value, "root", value)


def _flatten(prefix: str, values: dict[str, Any] | None) -> dict[str, object]:
    """Un campo per riga nelle tabelle: ``{"5": "a"}`` → ``{"screen_data.5": "a"}``."""
    return {f"{prefix}.{key}": value for key, value in (values or {}).items()}


def _state_name(state: Any) -> str | None:
    root = _root(state)
    # Il nome dello stato del workflow, letto dal dict o dal DTO: una stringa o niente.
    if isinstance(root, dict):
        return cast("str | None", root.get("name"))
    return cast("str | None", getattr(root, "name", None))


# --- righe curate -------------------------------------------------------------------------


def write_result_row(obj: object) -> dict[str, object]:
    """Tabella di ``create``, ``edit``, ``edit-custom-data`` e ``copy``."""
    result = obj if isinstance(obj, PostWriteResult) else None
    post = result.post if result is not None else None
    return {
        "id": result.post_id if result is not None else None,
        "community_id": post.communityId if post is not None else None,
        "title": post.title if post is not None else None,
        "visibility": post.visibility if post is not None else None,
        "current_state": _state_name(post.currentWorkflowState) if post is not None else None,
        "next_occ_token": result.next_occ_token if result is not None else None,
    }


def comment_row(obj: object) -> dict[str, object]:
    """Tabella di ``comment``: id, autore, testo, data."""
    comment = obj if isinstance(obj, PostComment) else None
    if comment is None:
        return {}
    creator = comment.creator_user
    ts = comment.creation_timestamp
    return {
        "id": comment.id,
        "creator": (
            display_name(creator.firstName, creator.lastName, creator.caption)
            if creator is not None
            else None
        ),
        "text": comment.comment_plain_text,
        "creation_ts": EpochMs(ts) if ts is not None else None,
    }


def for_edit_row(obj: object) -> dict[str, object]:
    """Tabella di ``get-for-edit``: ``occ_token`` in testa."""
    form = obj if isinstance(obj, PostForEdit) else None
    if form is None:
        return {}
    content = form.content_data
    return {
        "occ_token": form.occ_token,
        "community_id": form.community_id,
        "custom_id": form.custom_id,
        "title": content.title if content is not None else None,
        "visibility": content.visibility if content is not None else None,
        "current_state": _state_name(form.workflow_state),
    }


def for_copy_row(obj: object) -> dict[str, object]:
    """Tabella di ``get-for-copy``: ``occ_token`` in testa."""
    form = obj if isinstance(obj, PostForCopy) else None
    if form is None:
        return {}
    content = form.content_data
    return {
        "occ_token": form.occ_token,
        "title": content.title if content is not None else None,
        "visibility": content.visibility if content is not None else None,
        "announcement": content.announcement if content is not None else None,
    }


def for_create_row(obj: object) -> dict[str, object]:
    """Tabella di ``get-for-create``: i valori proposti per un post nuovo."""
    form = obj if isinstance(obj, PostForCreate) else None
    content = form.content_data if form is not None else None
    if content is None:
        return {}
    return {
        "title": content.title,
        "visibility": content.visibility,
        "announcement": content.announcement,
        "draft": content.draft,
        **_flatten("custom_data", content.customData),
    }


def screen_row(obj: object) -> dict[str, object]:
    """Tabella di ``workflow-screen``: token, stato, screen e valori dei campi."""
    screen = obj if isinstance(obj, WorkflowScreen) else None
    if screen is None:
        return {}
    return {
        "screen_occ_token": screen.screen_occ_token,
        "current_state": _state_name(screen.workflow_state),
        "screen": screen.screen.name if screen.screen is not None else None,
        **_flatten("screen_data", screen.screen_data),
    }


def operation_result_row(obj: object) -> dict[str, object]:
    """Tabella di ``workflow-execute``: nuovo stato e transizioni permesse."""
    result = obj if isinstance(obj, WorkflowOperationResult) else None
    if result is None:
        return {}
    return {
        "new_state": _state_name(result.new_state),
        "permitted_operations": ", ".join(f"{op.id} {op.name}" for op in result.new_transitions),
        "can_edit_screen_data": result.new_can_edit_workflow_screen_data,
        "post_data_has_changed": result.post_data_has_changed,
        **_flatten("screen_data", result.new_screen_data),
    }


def screen_write_row(obj: object) -> dict[str, object]:
    """Tabella di ``workflow-edit-screen``: nuovo token e valori dei campi."""
    result = obj if isinstance(obj, WorkflowScreenWriteResult) else None
    if result is None:
        return {}
    return {
        "next_screen_occ_token": result.next_screen_occ_token,
        "post_data_has_changed": result.post_data_has_changed,
        **_flatten("screen_data", result.new_screen_data),
    }


def _render_single(  # noqa: PLR0913
    state: CliState,
    output: str | None,
    obj: object,
    row: Any,
    *,
    title: str,
    full: bool,
    fields: str | None,
    export: Any,
    export_format: str | None,
    console: Any,
) -> None:
    render_output(
        resolve_output(state, output),
        [obj],
        row,
        full=full,
        fields=fields,
        console=console,
        title=title,
        export_path=export,
        export_format=export_format,
        quiet=state.quiet,
        single_command=True,
    )


# --- comandi ------------------------------------------------------------------------------


@app.command("create")
def posts_create(  # noqa: PLR0913
    ctx: typer.Context,
    community_id: Annotated[int, typer.Argument(help="ID of the community to post in.")],
    title: TitleOption = None,
    description: DescriptionOption = None,
    custom_data: CustomDataOption = None,
    watcher_user: WatcherUserOption = None,
    visibility: VisibilityOption = None,
    announcement: AnnouncementOption = False,
    draft: DraftOption = False,
    scheduled_publication: ScheduledPublicationOption = None,
    timezone: TimezoneOption = DEFAULT_TIMEZONE,
    workflow_init_state: WorkflowInitStateOption = None,
    client_uid: ClientUidOption = None,
    attach: AttachOption = None,
    json_body: JsonBodyOption = None,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Create a custom post in a community.

    Simple fields come from flags; attachments and non-scalar custom values from --json (file
    or '-' for stdin). Flags override the keys of the JSON body; customData is merged field by
    field. Only the fields given are sent, plus 'announcement' (false unless --announcement).
    --attach uploads files and appends them to the attachments of --json; a failed upload exits
    with code 11 and the post is not created. Validation errors from the server (e.g. a bad
    custom value) exit with code 6.
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    json_part = load_json_body(json_body, CreateCustomPostRequest)
    custom_flags = parse_kv_values(custom_data, option="--custom-data")
    merged = merge_body(
        json_part,
        title=title,
        description=description,
        description_format=_PLAIN_TEXT if description is not None else None,
        watcher_user_ids=watcher_user,
        visibility=visibility,
        announcement=True if announcement else None,
        draft=True if draft else None,
        scheduled_publication=parse_zoned_datetime(
            scheduled_publication, timezone, option="--scheduled-publication"
        ),
        workflow_init_state_id=workflow_init_state,
        client_uid=client_uid,
    )
    merged.setdefault("announcement", False)
    if custom_flags or "customData" in json_part:
        merged["customData"] = merge_custom_data({}, json_part, custom_flags)
    validate_body(merged, CreateCustomPostRequest)
    try:
        with build_client(state) as client:
            append_attachments(merged, "attachments", upload_all(client, attach))
            req = validate_body(merged, CreateCustomPostRequest)
            result = client.posts.create_raw(community_id, req)
        _render_single(
            state,
            output,
            result,
            write_result_row,
            title=f"Post {result.post_id} created in community {community_id}",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("comment")
def posts_comment(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="ID of the post to comment on.")],
    text: Annotated[
        str | None,
        typer.Option("--text", help="Plain-text comment (sent with commentFormat 2)."),
    ] = None,
    parent: Annotated[
        int | None, typer.Option("--parent", help="ID of the comment this one replies to.")
    ] = None,
    client_uid: ClientUidOption = None,
    attach: AttachOption = None,
    json_body: JsonBodyOption = None,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Add a comment to a post.

    --text sends a plain-text comment; --json takes the full body (e.g. a rich-text delta or
    attachments). One of the two is required. --attach uploads files and attaches them; a
    failed upload exits with code 11 and the comment is not sent.
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    if text is None and json_body is None:
        typer.echo("--text or --json is required.", err=True)
        raise typer.Exit(EXIT_CONFIG)
    merged = merge_body(
        load_json_body(json_body, CreatePostCommentRequestDTO),
        comment=text,
        comment_format=_PLAIN_TEXT if text is not None else None,
        parent_comment_id=parent,
        client_uid=client_uid,
    )
    validate_body(merged, CreatePostCommentRequestDTO)
    try:
        with build_client(state) as client:
            append_attachments(merged, "attachments", upload_all(client, attach))
            req = validate_body(merged, CreatePostCommentRequestDTO)
            comment = client.posts.add_comment_raw(post_id, req)
        _render_single(
            state,
            output,
            comment,
            comment_row,
            title=f"Comment {comment.id} added to post {post_id}",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("get-for-create")
def posts_get_for_create(  # noqa: PLR0913
    ctx: typer.Context,
    community_id: Annotated[int, typer.Argument(help="Community ID.")],
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Show the initial data the server proposes for a new post in a community."""
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            form = client.posts.get_for_create(community_id)
        _render_single(
            state,
            output,
            form,
            for_create_row,
            title=f"New post data (community {community_id})",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("get-for-edit")
def posts_get_for_edit(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    no_attachments: NoAttachmentsOption = False,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Show the editable data of a post and its occ_token (the concurrency token for edits)."""
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            form = client.posts.get_for_edit(
                post_id, load_attachments=False if no_attachments else None
            )
        _render_single(
            state,
            output,
            form,
            for_edit_row,
            title=f"Post {post_id} (for edit)",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("get-for-copy")
def posts_get_for_copy(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    no_attachments: NoAttachmentsOption = False,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Show the data a copy of the post would start from, and its occ_token."""
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            form = client.posts.get_for_copy(
                post_id, load_attachments=False if no_attachments else None
            )
        _render_single(
            state,
            output,
            form,
            for_copy_row,
            title=f"Post {post_id} (for copy)",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("edit")
def posts_edit(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    occ_token: OccTokenOption = None,
    title: TitleOption = None,
    description: DescriptionOption = None,
    custom_data: CustomDataOption = None,
    watcher_user: WatcherUserOption = None,
    remove_watcher_user: RemoveWatcherUserOption = None,
    visibility: VisibilityOption = None,
    draft: DraftOption = False,
    scheduled_publication: ScheduledPublicationOption = None,
    timezone: TimezoneOption = DEFAULT_TIMEZONE,
    workflow_init_state: WorkflowInitStateOption = None,
    attach: AttachOption = None,
    json_body: JsonBodyOption = None,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Edit a custom post, keeping the fields you do not mention.

    The post is read first (post-data-for-edit) and its title, description, custom data and
    visibility are sent back unless a flag or --json overrides them (flags win over --json,
    --json over the post as read; customData is merged field by field). Custom fields the
    community declares read-only are not sent back; they are sent only if you give them.
    A draft stays a draft unless --json sends "draft": false. --description replaces the
    description with plain text. --watcher-user adds watchers,
    --remove-watcher-user removes them. The concurrency token is the one just read, or
    --occ-token. --attach uploads files and adds them to the post (a failed upload exits with
    code 11 and the post is not changed). If the post changed since it was read the command
    exits with code 9 and never retries.
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    json_part = load_json_body(json_body, EditCustomPostRequestDTO)
    custom_flags = parse_kv_values(custom_data, option="--custom-data")
    scheduled = parse_zoned_datetime(
        scheduled_publication, timezone, option="--scheduled-publication"
    )
    try:
        with build_client(state) as client:
            form = client.posts.get_for_edit(post_id)
            token = _token_or_exit(occ_token if occ_token is not None else form.occ_token, post_id)
            merged = _patch_body(
                _keep_draft(_writable_base(client, edit_base(form), form.community_id), form),
                json_part,
                custom_flags,
                description=description,
                title=title,
                add_watcher_user_ids=watcher_user,
                remove_watcher_user_ids=remove_watcher_user,
                visibility=visibility,
                draft=True if draft else None,
                scheduled_publication=scheduled,
                workflow_init_state_id=workflow_init_state,
            )
            validate_body(merged, EditCustomPostRequestDTO)
            append_attachments(merged, "addAttachments", upload_all(client, attach))
            req = validate_body(merged, EditCustomPostRequestDTO)
            result = client.posts.edit_raw(post_id, token, req)
        _render_single(
            state,
            output,
            result,
            write_result_row,
            title=f"Post {post_id} updated",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console, resource=f"Post {post_id}") from exc


@app.command("edit-custom-data")
def posts_edit_custom_data(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    custom_data: CustomDataOption = None,
    occ_token: OccTokenOption = None,
    json_body: JsonBodyOption = None,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Edit only the custom fields of a post.

    The post is read first; the custom data as read is sent back with the fields given by
    --custom-data or --json replaced (one of the two is required). Fields the community
    declares read-only are not sent back; they are sent only if you give them. A 409 exits
    with code 9.
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    if not custom_data and json_body is None:
        typer.echo("--custom-data or --json is required.", err=True)
        raise typer.Exit(EXIT_CONFIG)
    json_part = load_json_body(json_body, EditPostCustomDataRequestDTO)
    custom_flags = parse_kv_values(custom_data, option="--custom-data")
    try:
        with build_client(state) as client:
            form = client.posts.get_for_edit(post_id)
            token = _token_or_exit(occ_token if occ_token is not None else form.occ_token, post_id)
            base = _writable_base(client, edit_base(form), form.community_id)
            merged = {**json_part, "customData": merge_custom_data(base, json_part, custom_flags)}
            req = validate_body(merged, EditPostCustomDataRequestDTO)
            result = client.posts.edit_custom_data_raw(post_id, token, req)
        _render_single(
            state,
            output,
            result,
            write_result_row,
            title=f"Custom data of post {post_id} updated",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console, resource=f"Post {post_id}") from exc


@app.command("copy")
def posts_copy(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="ID of the post to copy.")],
    occ_token: OccTokenOption = None,
    title: TitleOption = None,
    description: DescriptionOption = None,
    custom_data: CustomDataOption = None,
    watcher_user: WatcherUserOption = None,
    visibility: VisibilityOption = None,
    announcement: AnnouncementOption = False,
    draft: DraftOption = False,
    scheduled_publication: ScheduledPublicationOption = None,
    timezone: TimezoneOption = DEFAULT_TIMEZONE,
    workflow_init_state: WorkflowInitStateOption = None,
    attach: AttachOption = None,
    json_body: JsonBodyOption = None,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Copy a custom post into a new one, changing the fields you mention.

    The post is read first (post-data-for-copy); title, description, custom data, visibility
    and announcement are copied unless a flag or --json overrides them. Custom fields the
    community declares read-only are not copied, unless you give them: a warning on stderr
    names the ones that had a value. --attach uploads files and adds them to the copy (a
    failed upload exits with code 11 and nothing is copied). The result shows the new post. A
    409 exits with code 9 and is never retried.
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    json_part = load_json_body(json_body, CopyCustomPostRequestDTO)
    custom_flags = parse_kv_values(custom_data, option="--custom-data")
    scheduled = parse_zoned_datetime(
        scheduled_publication, timezone, option="--scheduled-publication"
    )
    try:
        with build_client(state) as client:
            form = client.posts.get_for_copy(post_id)
            token = _token_or_exit(occ_token if occ_token is not None else form.occ_token, post_id)
            base = copy_base(form)
            readonly = _copy_readonly(client, base, post_id)
            merged = _patch_body(
                drop_readonly(base, readonly),
                json_part,
                custom_flags,
                description=description,
                title=title,
                add_watcher_user_ids=watcher_user,
                visibility=visibility,
                announcement=True if announcement else None,
                draft=True if draft else None,
                scheduled_publication=scheduled,
                workflow_init_state_id=workflow_init_state,
            )
            validate_body(merged, CopyCustomPostRequestDTO)
            append_attachments(merged, "addAttachments", upload_all(client, attach))
            req = validate_body(merged, CopyCustomPostRequestDTO)
            result = client.posts.copy_raw(post_id, token, req)
        _render_single(
            state,
            output,
            result,
            write_result_row,
            title=f"Post {post_id} copied to post {result.post_id}",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        if not state.quiet:
            _warn_not_copied(base, merged, readonly)
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console, resource=f"Post {post_id}") from exc


@app.command("edit-watchers")
def posts_edit_watchers(
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    add: Annotated[
        list[int] | None, typer.Option("--add", help="Watcher user ID to add (repeatable).")
    ] = None,
    remove: Annotated[
        list[int] | None,
        typer.Option("--remove", help="Watcher user ID to remove (repeatable)."),
    ] = None,
    output: OutputOption = None,
) -> None:
    """Add or remove the watchers of a post (no concurrency token needed)."""
    state: CliState = ctx.obj
    console = make_console(state)
    if not add and not remove:
        typer.echo("--add or --remove is required.", err=True)
        raise typer.Exit(EXIT_CONFIG)
    try:
        with build_client(state) as client:
            client.posts.edit_watchers(post_id, add_user_ids=add, remove_user_ids=remove)
        if resolve_output(state, output) == "json":
            payload = {
                "post_id": post_id,
                "added_user_ids": add or [],
                "removed_user_ids": remove or [],
            }
            typer.echo(json.dumps(payload))
        elif not state.quiet:
            console.print(f"Watchers of post {post_id} updated")
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


def _attachment_labels(items: list[Any]) -> str:
    """``"4 allegato.pdf, 5 b.pdf"``: id e nome degli allegati scritti."""
    return ", ".join(f"{item.id} {item.name}" for item in items)


def attachments_write_row(obj: object) -> dict[str, object]:
    """Riga curata di ``posts edit-attachments``: post, allegati aggiunti, aggiornati e tolti."""
    result = obj if isinstance(obj, PostAttachmentsWriteResult) else None
    if result is None:
        return {}
    return {
        "post_id": result.post_id,
        "added": _attachment_labels(result.added),
        "updated": _attachment_labels(result.updated),
        "removed_ids": ", ".join(str(i) for i in result.removed_ids),
    }


@app.command("edit-attachments")
def posts_edit_attachments(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    add: Annotated[
        list[pathlib.Path] | None,
        typer.Option(
            "--add",
            help="File to upload and add (repeatable).",
            exists=True,
            dir_okay=False,
            readable=True,
        ),
    ] = None,
    update: Annotated[
        list[str] | None,
        typer.Option(
            "--update",
            help="ID=PATH: upload PATH as a new version of attachment ID (repeatable).",
        ),
    ] = None,
    remove: Annotated[
        list[int] | None,
        typer.Option("--remove", help="Attachment ID to remove (repeatable)."),
    ] = None,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Add, replace or remove the attachments of a post (no concurrency token needed).

    --add uploads a file and attaches it; --update ID=PATH uploads PATH as a new version of
    attachment ID; --remove drops an attachment. Files are uploaded first, in order; if one is
    rejected the command exits with code 11 and the post is not changed. Then one request
    applies all the changes.
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    if not add and not update and not remove:
        typer.echo("--add, --remove or --update is required.", err=True)
        raise typer.Exit(EXIT_CONFIG)
    pairs = parse_id_path_pairs(update, option="--update")
    for _, path in pairs:
        if not path.is_file():
            raise typer.BadParameter(f"--update: file not found: {path}")
    try:
        with build_client(state) as client:
            added = upload_all(client, add)
            updated = [client.attachments.upload(path).as_version_of(i) for i, path in pairs]
            result = client.posts.edit_attachments(
                post_id, add=added or None, update=updated or None, remove_ids=remove or None
            )
        _render_single(
            state,
            output,
            result,
            attachments_write_row,
            title=f"Attachments of post {post_id} updated",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console, resource=f"Post {post_id}") from exc


YesOption = Annotated[bool, typer.Option("--yes", "-y", help="Do not ask for confirmation.")]


def _destructive(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: int,
    *,
    yes: bool,
    output: str | None,
    prompt: str,
    done: str,
    erasable: bool,
) -> None:
    """Flusso comune di ``delete`` e ``mark-erasable``: lettura, conferma, una scrittura."""
    state: CliState = ctx.obj
    console = make_console(state)
    try:
        with build_client(state) as client:
            post = client.posts.get(post_id)
            if not confirm_destructive(prompt.format(id=post_id, title=post.title), yes=yes):
                raise typer.Exit(EXIT_SUCCESS)
            # Il server può rispondere postId 0 (mark-post-as-erasable, T16): si riporta l'id
            # del post richiesto, non quello della risposta (03-C38).
            if erasable:
                client.posts.mark_as_erasable(post_id)
            else:
                client.posts.delete(post_id)
        if resolve_output(state, output) == "json":
            typer.echo(json.dumps({"post_id": post_id}))
        elif not state.quiet:
            console.print(done.format(id=post_id))
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("delete")
def posts_delete(
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    yes: YesOption = False,
    output: OutputOption = None,
) -> None:
    """Delete a post.

    The post is read first and its id and title shown in a confirmation prompt. Without an
    interactive terminal --yes is required: nothing is deleted silently from a script.
    """
    _destructive(
        ctx,
        post_id,
        yes=yes,
        output=output,
        prompt='Delete post {id} "{title}"?',
        done="Post {id} deleted",
        erasable=False,
    )


@app.command("mark-erasable")
def posts_mark_erasable(
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    yes: YesOption = False,
    output: OutputOption = None,
) -> None:
    """Delete a post and mark it for future physical erasure.

    Same confirmation rules as 'posts delete': prompt with id and title, --yes to skip it,
    refused without an interactive terminal and without --yes.
    """
    _destructive(
        ctx,
        post_id,
        yes=yes,
        output=output,
        prompt='Mark post {id} "{title}" as erasable?',
        done="Post {id} marked as erasable",
        erasable=True,
    )


ScreenDataOption = Annotated[
    list[str] | None,
    typer.Option(
        "--screen-data",
        help=(
            "Workflow screen field value as FIELD_ID=VALUE (repeatable); true/false and "
            "integers are typed. Use --json for list or object values."
        ),
    ),
]
ScreenOccTokenOption = Annotated[
    int | None,
    typer.Option(
        "--screen-occ-token",
        help="Screen concurrency token to send instead of the one just read.",
    ),
]
ScreenJsonOption = Annotated[
    str | None,
    typer.Option(
        "--json",
        help=(
            "Full request body as JSON: a file path, or '-' to read stdin. --screen-data "
            "overrides the screenData fields it sets."
        ),
    ),
]


@app.command("workflow-screen")
def posts_workflow_screen(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    operation: Annotated[
        int | None,
        typer.Option(
            "--operation", help="Workflow operation ID: show the screen of that transition."
        ),
    ] = None,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Show the workflow screen of a post: its data and screen_occ_token.

    Without --operation it is the screen of the current state; with it, the screen of that
    transition. 'posts capabilities' lists the permitted operation IDs.
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            screen = client.posts.get_workflow_screen(post_id, operation_id=operation)
        _render_single(
            state,
            output,
            screen,
            screen_row,
            title=f"Workflow screen (post {post_id})",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("workflow-execute")
def posts_workflow_execute(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    operation_id: Annotated[int, typer.Argument(help="Workflow operation (transition) ID.")],
    screen_data: ScreenDataOption = None,
    screen_occ_token: ScreenOccTokenOption = None,
    json_body: ScreenJsonOption = None,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Execute a workflow transition on a post.

    Without screen data the body is empty (a transition without a screen). With --screen-data
    or --json, the transition's screen is read first: its data are sent back with your fields
    replaced, together with the screen_occ_token just read (or --screen-occ-token). If --json
    already carries a screenOccToken the screen is not read. A 409 exits with code 9.
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    json_part = load_json_body(json_body, ExecutePostWorkflowOperationRequestDTO)
    flags = parse_kv_values(screen_data, option="--screen-data")
    try:
        with build_client(state) as client:
            body: dict[str, Any] = dict(json_part)
            if flags or ("screenData" in json_part and "screenOccToken" not in json_part):
                screen = client.posts.get_workflow_screen(post_id, operation_id=operation_id)
                body["screenData"] = _merge_screen_data(screen_base(screen), json_part, flags)
                body["screenOccToken"] = screen.screen_occ_token
            if screen_occ_token is not None:
                body["screenOccToken"] = screen_occ_token
            req = validate_body(body, ExecutePostWorkflowOperationRequestDTO)
            result = client.posts.execute_workflow_operation_raw(post_id, operation_id, req)
        _render_single(
            state,
            output,
            result,
            operation_result_row,
            title=f"Workflow operation {operation_id} executed on post {post_id}",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console, resource=f"Post {post_id}") from exc


@app.command("workflow-edit-screen")
def posts_workflow_edit_screen(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    screen_data: ScreenDataOption = None,
    screen_occ_token: ScreenOccTokenOption = None,
    json_body: ScreenJsonOption = None,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Edit the workflow screen data of the current state of a post.

    The screen is read first; its data are sent back with the fields given by --screen-data or
    --json replaced, with the screen_occ_token just read (or --screen-occ-token). A 409 exits
    with code 9 and is never retried.
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    json_part = load_json_body(json_body, EditPostWorkflowScreenDataRequestDTO)
    flags = parse_kv_values(screen_data, option="--screen-data")
    try:
        with build_client(state) as client:
            screen = client.posts.get_workflow_screen(post_id)
            token = screen_occ_token if screen_occ_token is not None else screen.screen_occ_token
            if token is None:
                typer.echo(
                    f"Post {post_id} has no screenOccToken in the server response: "
                    "pass --screen-occ-token explicitly.",
                    err=True,
                )
                raise typer.Exit(EXIT_GENERIC)
            body = {
                **json_part,
                "screenData": _merge_screen_data(screen_base(screen), json_part, flags),
            }
            req = validate_body(body, EditPostWorkflowScreenDataRequestDTO)
            result = client.posts.edit_workflow_screen_raw(post_id, token, req)
        _render_single(
            state,
            output,
            result,
            screen_write_row,
            title=f"Workflow screen of post {post_id} updated",
            full=full,
            fields=fields,
            export=export,
            export_format=export_format,
            console=console,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console, resource=f"Post {post_id}") from exc
