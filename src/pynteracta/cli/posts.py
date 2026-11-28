# SPDX-License-Identifier: Apache-2.0
"""posts sub-commands: get, list, comments."""

from __future__ import annotations

from typing import Annotated, Any

import typer
from rich.console import Console

from pynteracta.api.posts import POST_ORDER_FIELDS
from pynteracta.cli._common import (
    EXIT_SUCCESS,
    CliState,
    EpochMs,
    ExportFormatOption,
    ExportOption,
    FieldsOption,
    FullOption,
    OutputOption,
    _check_paging_flags,
    _echo_next_page_token,
    _print_count,
    build_client,
    handle_error,
    make_console,
    parse_kv_filters,
    render_output,
    resolve_output,
    validate_export_options,
    validate_full_fields,
)
from pynteracta.exceptions import InteractaError
from pynteracta.models.facade.post_filters import PostFieldFilter

app = typer.Typer(help="Post commands.", no_args_is_help=True)


def _post_element_to_row(item: object, *, web_url: str | None = None) -> dict[str, object]:
    row: dict[str, object] = {}
    if hasattr(item, "id"):
        row["id"] = getattr(item, "id", None)
    if hasattr(item, "title"):
        row["title"] = getattr(item, "title", None)
    if hasattr(item, "communityId"):
        row["community_id"] = getattr(item, "communityId", None)
    if hasattr(item, "creationTimestamp"):
        v = getattr(item, "creationTimestamp", None)
        row["creation_ts"] = EpochMs(v) if v is not None else None
    if web_url is not None:
        row["web_url"] = web_url
    return row


@app.command("get")
def posts_get(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    show_web_url: Annotated[
        bool,
        typer.Option("--web-url", help="Include Web URL in output."),
    ] = False,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Fetch a single post by ID."""
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            post = client.posts.get(post_id)
            web_url = client.web_urls.post(post_id) if show_web_url else None

        def _curated(obj: object) -> dict[str, object]:
            cts = getattr(obj, "creation_timestamp", None)
            lmts = getattr(obj, "last_modify_timestamp", None)
            pts = getattr(obj, "publication_timestamp", None)
            return {
                "id": getattr(obj, "id", None),
                "title": getattr(obj, "title", None),
                "community_id": getattr(obj, "community_id", None),
                "description": getattr(obj, "description_plain_text", None),
                "creation_ts": EpochMs(cts) if cts is not None else None,
                "last_modify_ts": EpochMs(lmts) if lmts is not None else None,
                "comments_count": getattr(obj, "comments_count", None),
                "likes_count": getattr(obj, "likes_count", None),
                "draft": getattr(obj, "draft", None),
                "publication_ts": EpochMs(pts) if pts is not None else None,
                **({"web_url": web_url} if web_url is not None else {}),
            }

        def _extra(obj: object) -> dict[str, Any]:
            return {"web_url": web_url} if web_url is not None else {}

        fmt = resolve_output(state, output)
        render_output(
            fmt,
            [post],
            _curated,
            full=full,
            fields=fields,
            extra_fn=_extra if show_web_url else None,
            console=console,
            title=f"Post {post_id}",
            export_path=export,
            export_format=export_format,
            quiet=state.quiet,
            single_command=True,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


def _parse_field_filter(value: str, option: str = "--field-filter") -> PostFieldFilter:
    """Parse ``COLUMN:TYPE:VAL[,VAL...]`` into a :class:`PostFieldFilter`.

    Token coercion: integer literal (``^-?\\d+$``) → int, otherwise str.
    COLUMN and TYPE are always int. ``option`` is the flag name used in error messages
    (shared by ``--field-filter`` and ``--screen-field-filter``).
    """
    parts = value.split(":", 2)
    if len(parts) != 3:  # noqa: PLR2004
        raise typer.BadParameter(f"{option} must be COLUMN:TYPE:VAL[,VAL...], got: {value!r}")
    try:
        col = int(parts[0])
        tid = int(parts[1])
    except ValueError as err:
        raise typer.BadParameter(
            f"{option} COLUMN and TYPE must be integers, got: {value!r}"
        ) from err
    raw_params = parts[2].split(",") if parts[2] else []
    params: list[int | str | float] = []
    for tok in raw_params:
        try:
            params.append(int(tok))
        except ValueError:
            params.append(tok)
    return PostFieldFilter(column_id=col, type_id=tid, parameters=params)


def _parse_field_filter_flag(
    console: Console, values: list[str] | None, option: str
) -> list[PostFieldFilter] | None:
    """Parse a repeatable ``COLUMN:TYPE:VAL`` flag; print the error and exit 1 on bad grammar."""
    if not values:
        return None
    try:
        return [_parse_field_filter(v, option=option) for v in values]
    except typer.BadParameter as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.command("list")
def posts_list(  # noqa: PLR0913
    ctx: typer.Context,
    community: Annotated[int, typer.Option("--community", help="Community ID (required).")],
    page_size: Annotated[
        int | None,
        typer.Option("--page-size", help="Items per page."),
    ] = None,
    all_pages: Annotated[
        bool,
        typer.Option("--all", help="Iterate through all pages."),
    ] = False,
    page_token: Annotated[
        str | None,
        typer.Option(
            "--page-token",
            help="Fetch the page identified by this token (see 'Next page token' on stderr).",
        ),
    ] = None,
    count: Annotated[
        bool,
        typer.Option("--count", help="Print only the total number of matching posts and exit."),
    ] = False,
    show_web_url: Annotated[
        bool,
        typer.Option("--web-url", help="Include Web URL in output."),
    ] = False,
    # --- ordering ---
    order_by: Annotated[
        str | None,
        typer.Option(
            "--order-by",
            help=(
                "Sort field. Allowed values: "
                + ", ".join(POST_ORDER_FIELDS)
                + ". Dynamic form: postCustomField-<id>."
            ),
        ),
    ] = None,
    order_desc: Annotated[
        bool,
        typer.Option("--desc/--asc", help="Descending (default) or ascending sort."),
    ] = True,
    pinned_first: Annotated[
        bool | None,
        typer.Option("--pinned-first/--no-pinned-first", help="Pinned posts first."),
    ] = None,
    # --- common filters ---
    title: Annotated[
        str | None,
        typer.Option("--title", help="Filter on post title."),
    ] = None,
    contains_text: Annotated[
        str | None,
        typer.Option("--contains-text", help="Full-text filter on post content."),
    ] = None,
    created_by: Annotated[
        list[int] | None,
        typer.Option("--created-by", help="Filter by creator user id (repeatable)."),
    ] = None,
    hashtag: Annotated[
        list[int] | None,
        typer.Option("--hashtag", help="Filter by hashtag id (repeatable)."),
    ] = None,
    post_type: Annotated[
        list[int] | None,
        typer.Option("--post-type", help="Post type id (repeatable)."),
    ] = None,
    workflow_status: Annotated[
        list[int] | None,
        typer.Option("--workflow-status", help="Filter by workflow status id (repeatable)."),
    ] = None,
    created_from: Annotated[
        str | None,
        typer.Option("--created-from", help="Creation date lower bound (ISO-8601 or epoch-ms)."),
    ] = None,
    created_to: Annotated[
        str | None,
        typer.Option("--created-to", help="Creation date upper bound (ISO-8601 or epoch-ms)."),
    ] = None,
    followed_by_me: Annotated[
        bool | None,
        typer.Option("--followed-by-me/--no-followed-by-me", help="Only posts followed by me."),
    ] = None,
    to_manage: Annotated[
        bool | None,
        typer.Option("--to-manage/--no-to-manage", help="Only posts with pending actions."),
    ] = None,
    to_manage_standard_tasks: Annotated[
        bool | None,
        typer.Option(
            "--to-manage-standard-tasks/--no-to-manage-standard-tasks",
            help="Only posts with standard tasks I have to manage.",
        ),
    ] = None,
    to_manage_processes: Annotated[
        bool | None,
        typer.Option(
            "--to-manage-processes/--no-to-manage-processes",
            help="Only posts with workflow transitions I have to perform.",
        ),
    ] = None,
    only_pinned: Annotated[
        bool | None,
        typer.Option("--only-pinned/--no-only-pinned", help="Only pinned posts."),
    ] = None,
    description: Annotated[
        str | None,
        typer.Option("--description", help="Filter on post description."),
    ] = None,
    created_by_group: Annotated[
        list[int] | None,
        typer.Option("--created-by-group", help="Filter by creator group id (repeatable)."),
    ] = None,
    modified_from: Annotated[
        str | None,
        typer.Option(
            "--modified-from", help="Last-modification lower bound (ISO-8601 or epoch-ms)."
        ),
    ] = None,
    modified_to: Annotated[
        str | None,
        typer.Option("--modified-to", help="Last-modification upper bound (ISO-8601 or epoch-ms)."),
    ] = None,
    hashtags_and: Annotated[
        bool | None,
        typer.Option(
            "--hashtags-and/--no-hashtags-and",
            help="Combine --hashtag filters with AND instead of OR.",
        ),
    ] = None,
    visibility: Annotated[
        int | None,
        typer.Option("--visibility", help="Filter by visibility id."),
    ] = None,
    mentioned: Annotated[
        bool | None,
        typer.Option("--mentioned/--no-mentioned", help="Only posts mentioning me."),
    ] = None,
    # --- custom-field filters ---
    field_filter: Annotated[
        list[str] | None,
        typer.Option(
            "--field-filter",
            help=(
                "Custom-field filter: COLUMN_ID:TYPE_ID:VAL[,VAL...]. "
                "TYPE_ID: 1=EQUAL 2=INTERVAL 3=LIKE 4=IN 5=CONTAINS 6=IS_NULL_OR_IN 7=IS_EMPTY. "
                "Numeric tokens are coerced to int. Repeatable."
            ),
        ),
    ] = None,
    screen_field_filter: Annotated[
        list[str] | None,
        typer.Option(
            "--screen-field-filter",
            help=(
                "Workflow screen-field filter: COLUMN_ID:TYPE_ID:VAL[,VAL...]. "
                "Same grammar and TYPE_ID values as --field-filter. Repeatable."
            ),
        ),
    ] = None,
    validate: Annotated[
        bool,
        typer.Option(
            "--validate",
            help=(
                "Validate --field-filter/--screen-field-filter against the community "
                "post-definition before sending (one extra GET)."
            ),
        ),
    ] = False,
    # --- generic escape hatch ---
    filter_kv: Annotated[
        list[str] | None,
        typer.Option(
            "--filter",
            help=(
                "Generic filter key=value (snake_case keys; true/false and integers are typed, "
                "everything else is a string). Repeatable."
            ),
        ),
    ] = None,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """List posts in a community with filtering and ordering.

    Examples::

        # Order by last modification, most recent first
        pynteracta posts list --community 56 --order-by postLastModifyTimestamp --desc

        # Filter by title and post type
        pynteracta posts list --community 56 --title "Report" --post-type 1

        # Custom-field filter: column 1411 IN [226, 512]
        pynteracta posts list --community 56 --field-filter 1411:4:226,512

        # Date range on custom datetime field (epoch-ms)
        pynteracta posts list --community 56 --field-filter 1954:2:1780264800000,1780955999999

        # Workflow screen-field filter: screen column 2001 EQUAL 7
        pynteracta posts list --community 56 --screen-field-filter 2001:1:7

        # Posts mentioning me, modified this year, created by a group
        pynteracta posts list --community 56 --mentioned --modified-from 2026-01-01
        pynteracta posts list --community 56 --created-by-group 12 --hashtag 3 --hashtag 5 \
            --hashtags-and

        # Validate custom-field filters against the community post-definition first
        pynteracta posts list --community 56 --field-filter 1411:4:226 --validate

        # Count matching posts / resume from a page token
        pynteracta posts list --community 56 --mentioned --count
        pynteracta posts list --community 56 --page-token eyJwYWdlIjoyfQ

        # Generic passthrough for long-tail filters (true/false and integers are typed)
        pynteracta posts list --community 56 --filter draft_type=1
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    _check_paging_flags(console, all_pages=all_pages, page_token=page_token, count=count)

    parsed_field_filters = _parse_field_filter_flag(console, field_filter, "--field-filter")
    parsed_screen_filters = _parse_field_filter_flag(
        console, screen_field_filter, "--screen-field-filter"
    )
    try:
        extra_filters = parse_kv_filters(filter_kv)
    except typer.BadParameter as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc

    # order_desc is always meaningful (API has a default order_by)
    # pass it through even when order_by is None

    try:
        with build_client(state) as client:
            items = []
            # --validate: one post-definition lookup, only when there is something to validate
            validate_with = None
            if validate and (parsed_field_filters or parsed_screen_filters):
                validate_with = client.communities.post_definition(community)
            call_kwargs: dict[str, Any] = dict(
                page_size=page_size,
                order_by=order_by,
                order_desc=order_desc,
                pinned_first=pinned_first,
                title=title,
                contains_text=contains_text,
                created_by_user_ids=created_by or None,
                hashtag_ids=hashtag or None,
                post_types=post_type or None,
                current_workflow_status_ids=workflow_status or None,
                creation_timestamp_from=created_from,
                creation_timestamp_to=created_to,
                followed_by_me=followed_by_me,
                to_manage=to_manage,
                to_manage_standard_tasks=to_manage_standard_tasks,
                to_manage_processes=to_manage_processes,
                only_pinned=only_pinned,
                description=description,
                created_by_group_ids=created_by_group or None,
                modified_timestamp_from=modified_from,
                modified_timestamp_to=modified_to,
                hashtags_logical_and=hashtags_and,
                visibility=visibility,
                mentioned=mentioned,
                post_field_filters=parsed_field_filters,
                screen_field_filters=parsed_screen_filters,
                validate_with=validate_with,
                community_post_filters=extra_filters or None,
            )
            if count:
                call_kwargs.update(page_size=1, calculate_total_items_count=True)
                total = client.posts.list_in_community(community, **call_kwargs).total_items_count
                raise typer.Exit(_print_count(console, total))
            if all_pages:
                for item in client.posts.iterate_in_community(community, **call_kwargs):
                    items.append(item)
            else:
                result = client.posts.list_in_community(
                    community, page_token=page_token, **call_kwargs
                )
                items = list(result.items_typed)
                _echo_next_page_token(result.next_page_token, quiet=state.quiet)

            fmt = resolve_output(state, output)
            title_str = f"Posts (community {community})"

            def _curated(obj: object) -> dict[str, object]:
                pid = getattr(obj, "id", None)
                wu = client.web_urls.post(int(pid)) if show_web_url and pid else None
                return _post_element_to_row(obj, web_url=wu)

            def _extra(obj: object) -> dict[str, Any]:
                pid = getattr(obj, "id", None)
                return {"web_url": client.web_urls.post(int(pid))} if show_web_url and pid else {}

            render_output(
                fmt,
                items,
                _curated,
                full=full,
                fields=fields,
                extra_fn=_extra if show_web_url else None,
                console=console,
                title=title_str,
                export_path=export,
                export_format=export_format,
                quiet=state.quiet,
            )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("get-by-client-uid")
def posts_get_by_client_uid(  # noqa: PLR0913
    ctx: typer.Context,
    client_uid: Annotated[str, typer.Argument(help="Post client UID.")],
    show_web_url: Annotated[
        bool,
        typer.Option("--web-url", help="Include Web URL in output."),
    ] = False,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Fetch a single post by client UID."""
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            post = client.posts.get_by_client_uid(client_uid)
            web_url = client.web_urls.post(post.id) if show_web_url and post.id else None

        def _curated(obj: object) -> dict[str, object]:
            cts = getattr(obj, "creation_timestamp", None)
            lmts = getattr(obj, "last_modify_timestamp", None)
            return {
                "id": getattr(obj, "id", None),
                "title": getattr(obj, "title", None),
                "community_id": getattr(obj, "community_id", None),
                "description": getattr(obj, "description_plain_text", None),
                "creation_ts": EpochMs(cts) if cts is not None else None,
                "last_modify_ts": EpochMs(lmts) if lmts is not None else None,
                "comments_count": getattr(obj, "comments_count", None),
                "likes_count": getattr(obj, "likes_count", None),
                **({"web_url": web_url} if web_url is not None else {}),
            }

        def _extra(obj: object) -> dict[str, Any]:
            return {"web_url": web_url} if web_url is not None else {}

        fmt = resolve_output(state, output)
        render_output(
            fmt,
            [post],
            _curated,
            full=full,
            fields=fields,
            extra_fn=_extra if show_web_url else None,
            console=console,
            title=f"Post (clientUid={client_uid})",
            export_path=export,
            export_format=export_format,
            quiet=state.quiet,
            single_command=True,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("capabilities")
def posts_capabilities(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Fetch capability flags for a post."""
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            caps = client.posts.capabilities(post_id)

        def _curated(obj: object) -> dict[str, object]:
            return {
                "can_view_detail": getattr(obj, "can_view_detail", None),
                "can_modify": getattr(obj, "can_modify", None),
                "can_delete": getattr(obj, "can_delete", None),
                "can_view_comment": getattr(obj, "can_view_comment", None),
                "can_add_comment": getattr(obj, "can_add_comment", None),
                "can_edit_like": getattr(obj, "can_edit_like", None),
                "can_edit_follow": getattr(obj, "can_edit_follow", None),
                "can_copy": getattr(obj, "can_copy", None),
                "can_edit_attachments": getattr(obj, "can_edit_attachments", None),
                "can_edit_workflow_screen_data": getattr(
                    obj, "can_edit_workflow_screen_data", None
                ),
                "workflow_operations": ", ".join(
                    f"{op.id} {op.name}" for op in getattr(obj, "workflow_permitted_operations", [])
                ),
            }

        fmt = resolve_output(state, output)
        render_output(
            fmt,
            [caps],
            _curated,
            full=full,
            fields=fields,
            console=console,
            title=f"Capabilities (post {post_id})",
            export_path=export,
            export_format=export_format,
            quiet=state.quiet,
            single_command=True,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("history")
def posts_history(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    page_size: Annotated[
        int | None,
        typer.Option("--page-size", help="Items per page."),
    ] = None,
    all_pages: Annotated[
        bool,
        typer.Option("--all", help="Iterate through all pages."),
    ] = False,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """List history events for a post."""
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            items = []
            if all_pages:
                for item in client.posts.iterate_history(post_id, page_size=page_size):
                    items.append(item)
            else:
                result = client.posts.history(post_id, page_size=page_size)
                items = list(result.items_typed)

        def _curated(obj: object) -> dict[str, object]:
            ts = getattr(obj, "timestamp", None)
            return {
                "id": getattr(obj, "id", None),
                "type_id": getattr(obj, "typeId", None),
                "type_description": getattr(obj, "typeDescription", None),
                "timestamp": EpochMs(ts) if ts is not None else None,
            }

        fmt = resolve_output(state, output)
        render_output(
            fmt,
            items,
            _curated,
            full=full,
            fields=fields,
            console=console,
            title=f"History (post {post_id})",
            export_path=export,
            export_format=export_format,
            quiet=state.quiet,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("global-stream")
def posts_global_stream(  # noqa: PLR0913
    ctx: typer.Context,
    sync_token: Annotated[
        str | None,
        typer.Option("--sync-token", help="Sync token for incremental polling."),
    ] = None,
    all_pages: Annotated[
        bool,
        typer.Option("--all", help="Iterate through all pages."),
    ] = False,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Stream posts created/modified/deleted across all communities."""
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            items = []
            if all_pages:
                for item in client.posts.iterate_global_stream(sync_token=sync_token):
                    items.append(item)
            else:
                result = client.posts.global_stream(sync_token=sync_token)
                items = list(result.items_typed)

        fmt = resolve_output(state, output)
        render_output(
            fmt,
            items,
            _post_element_to_row,
            full=full,
            fields=fields,
            console=console,
            title="Global stream",
            export_path=export,
            export_format=export_format,
            quiet=state.quiet,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("community-list")
def posts_community_list(  # noqa: PLR0913
    ctx: typer.Context,
    community: Annotated[int, typer.Option("--community", help="Community ID (required).")],
    page_size: Annotated[
        int | None,
        typer.Option("--page-size", help="Items per page."),
    ] = None,
    all_pages: Annotated[
        bool,
        typer.Option("--all", help="Iterate through all pages."),
    ] = False,
    show_web_url: Annotated[
        bool,
        typer.Option("--web-url", help="Include Web URL in output."),
    ] = False,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """List posts in a community (data/community-list endpoint, basic filters).

    Distinct from ``posts list`` which uses the more fully-featured
    ``data/list/community`` endpoint with extended filter support.
    """
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            items = []
            if all_pages:
                for item in client.posts.iterate_community_list(community, page_size=page_size):
                    items.append(item)
            else:
                result = client.posts.community_list(community, page_size=page_size)
                items = list(result.items_typed)

            fmt = resolve_output(state, output)

            def _curated(obj: object) -> dict[str, object]:
                pid = getattr(obj, "id", None)
                wu = client.web_urls.post(int(pid)) if show_web_url and pid else None
                return _post_element_to_row(obj, web_url=wu)

            def _extra(obj: object) -> dict[str, Any]:
                pid = getattr(obj, "id", None)
                return {"web_url": client.web_urls.post(int(pid))} if show_web_url and pid else {}

            render_output(
                fmt,
                items,
                _curated,
                full=full,
                fields=fields,
                extra_fn=_extra if show_web_url else None,
                console=console,
                title=f"Posts community-list (community {community})",
                export_path=export,
                export_format=export_format,
                quiet=state.quiet,
            )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("check-visibility")
def posts_check_visibility(  # noqa: PLR0913
    ctx: typer.Context,
    post_ids: Annotated[list[int], typer.Argument(help="Post IDs to check.")],
    with_comments: Annotated[
        bool,
        typer.Option("--with-comments", help="Also resolve comment visibility."),
    ] = False,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """Check which posts are visible to the current user."""
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            if with_comments:
                result = client.posts.check_visibility_with_comments(post_ids)
            else:
                result = client.posts.check_visibility(post_ids)
            items = result.posts_typed

        def _curated(obj: object) -> dict[str, object]:
            row: dict[str, object] = {"id": getattr(obj, "id", None)}
            can_view = getattr(obj, "canViewComments", None)
            if can_view is not None:
                row["can_view_comments"] = can_view
            return row

        fmt = resolve_output(state, output)
        render_output(
            fmt,
            items,
            _curated,
            full=full,
            fields=fields,
            console=console,
            title="Visibility check",
            export_path=export,
            export_format=export_format,
            quiet=state.quiet,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc


@app.command("comments")
def posts_comments(  # noqa: PLR0913
    ctx: typer.Context,
    post_id: Annotated[int, typer.Argument(help="Post ID.")],
    page_size: Annotated[
        int | None,
        typer.Option("--page-size", help="Items per page."),
    ] = None,
    all_pages: Annotated[
        bool,
        typer.Option("--all", help="Iterate through all pages."),
    ] = False,
    output: OutputOption = None,
    full: FullOption = False,
    fields: FieldsOption = None,
    export: ExportOption = None,
    export_format: ExportFormatOption = None,
) -> None:
    """List comments on a post."""
    state: CliState = ctx.obj
    console = make_console(state)
    validate_full_fields(full, fields)
    validate_export_options(export, export_format)
    try:
        with build_client(state) as client:
            items = []
            if all_pages:
                for item in client.posts.iterate_comments(post_id, page_size=page_size):
                    items.append(item)
            else:
                result = client.posts.comments(post_id, page_size=page_size)
                items = list(result.items_typed)

        def _curated_comment(obj: object) -> dict[str, object]:
            cts = getattr(obj, "creationTimestamp", None)
            return {
                "id": getattr(obj, "id", None),
                "text": getattr(obj, "commentPlainText", None),
                "creation_ts": EpochMs(cts) if cts is not None else None,
            }

        fmt = resolve_output(state, output)
        render_output(
            fmt,
            items,
            _curated_comment,
            full=full,
            fields=fields,
            console=console,
            title=f"Comments (post {post_id})",
            export_path=export,
            export_format=export_format,
            quiet=state.quiet,
        )
        raise typer.Exit(EXIT_SUCCESS)
    except InteractaError as exc:
        raise handle_error(exc, console=console) from exc
