# SPDX-License-Identifier: Apache-2.0
"""mcp sub-commands: serve (server MCP su stdio o in rete, spec 11 e 14)."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

import typer

from pynteracta import mcp_server
from pynteracta.cli._common import EXIT_CONFIG, CliState, _profile_overrides
from pynteracta.exceptions import ConfigurationError

app = typer.Typer(help="MCP server and bridge commands.", no_args_is_help=True)

_NETWORK = "Network server (--transport http only)"


class Transport(StrEnum):
    """Trasporto del server MCP."""

    stdio = "stdio"
    http = "http"


def _fail(message: str) -> typer.Exit:
    typer.echo(message, err=True)
    return typer.Exit(EXIT_CONFIG)


@app.command("serve")
def mcp_serve(  # noqa: PLR0913
    ctx: typer.Context,
    profile: Annotated[
        str | None,
        typer.Option(
            "--profile", help="Profile name from config.toml (default: the current profile)."
        ),
    ] = None,
    enable_task_writes: Annotated[
        bool,
        typer.Option(
            "--enable-task-writes",
            help=(
                "Also expose create_task, edit_task and delete_task: the same as "
                "--enable-writes tasks."
            ),
        ),
    ] = False,
    enable_writes: Annotated[
        list[str] | None,
        typer.Option(
            "--enable-writes",
            help=(
                "Write groups to expose: tasks, comments, posts, workflow. Repeatable or "
                "comma-separated. Without it the server is read-only."
            ),
        ),
    ] = None,
    write_communities: Annotated[
        list[str] | None,
        typer.Option(
            "--write-communities",
            help=(
                "Ids of the communities where writes are allowed. Repeatable or "
                "comma-separated; required by comments, posts and workflow."
            ),
        ),
    ] = None,
    max_writes: Annotated[
        str | None,
        typer.Option(
            "--max-writes",
            help=(
                "Maximum writes of all the groups enabled, tasks included (default 20): per "
                "process on stdio, per person on the network."
            ),
        ),
    ] = None,
    dry_run_writes: Annotated[
        bool,
        typer.Option(
            "--dry-run-writes",
            help="Return the request each write would send, without sending it.",
        ),
    ] = False,
    transport: Annotated[
        Transport,
        typer.Option("--transport", help="stdio (local, default) or http (network server)."),
    ] = Transport.stdio,
    host: Annotated[
        str | None,
        typer.Option(
            "--host", help="Address to listen on (default 127.0.0.1).", rich_help_panel=_NETWORK
        ),
    ] = None,
    port: Annotated[
        int | None,
        typer.Option("--port", help="Port to listen on (default 8765).", rich_help_panel=_NETWORK),
    ] = None,
    public_url: Annotated[
        str | None,
        typer.Option(
            "--public-url",
            help="Public https URL of the server, as clients and Google reach it.",
            rich_help_panel=_NETWORK,
        ),
    ] = None,
    web_client_id: Annotated[
        str | None,
        typer.Option(
            "--web-client-id",
            help="Id of the organisation's Google OAuth 'Web' client.",
            rich_help_panel=_NETWORK,
        ),
    ] = None,
    client_secret_file: Annotated[
        Path | None,
        typer.Option(
            "--client-secret-file",
            help="File holding the 'Web' client secret (mode 600).",
            rich_help_panel=_NETWORK,
        ),
    ] = None,
    server_key_file: Annotated[
        Path | None,
        typer.Option(
            "--server-key-file",
            help="File holding the server key, at least 32 bytes (mode 600).",
            rich_help_panel=_NETWORK,
        ),
    ] = None,
    state_dir: Annotated[
        Path | None,
        typer.Option(
            "--state-dir",
            help="Directory of the encrypted server state (mode 700).",
            rich_help_panel=_NETWORK,
        ),
    ] = None,
    tls_cert_file: Annotated[
        Path | None,
        typer.Option(
            "--tls-cert-file",
            help="TLS certificate; without it the server speaks plain HTTP behind a proxy.",
            rich_help_panel=_NETWORK,
        ),
    ] = None,
    tls_key_file: Annotated[
        Path | None,
        typer.Option(
            "--tls-key-file", help="TLS private key file (mode 600).", rich_help_panel=_NETWORK
        ),
    ] = None,
    session_idle_timeout: Annotated[
        float | None,
        typer.Option(
            "--session-idle-timeout",
            help="Seconds without calls after which a person's session is closed (default 3600).",
            rich_help_panel=_NETWORK,
        ),
    ] = None,
    max_sessions: Annotated[
        int | None,
        typer.Option(
            "--max-sessions",
            help="Maximum sessions kept in memory (default 200).",
            rich_help_panel=_NETWORK,
        ),
    ] = None,
    rate_limit: Annotated[
        int | None,
        typer.Option(
            "--rate-limit",
            help="Tool calls per person per minute (default 60).",
            rich_help_panel=_NETWORK,
        ),
    ] = None,
    client_registration_ttl: Annotated[
        int | None,
        typer.Option(
            "--client-registration-ttl",
            help=(
                "Seconds an MCP client registration lasts after its last token "
                "(default 2592000, 30 days)."
            ),
            rich_help_panel=_NETWORK,
        ),
    ] = None,
) -> None:
    """Start the MCP server: locally on stdio, or as a network server over HTTP.

    On stdio the server acts as the identity of the profile: standard output carries the MCP
    protocol only and logs go to standard error. Sign in first with
    `pynteracta auth login --google`.

    Writes are off by default: `--enable-writes` turns on groups of tools, comments, posts
    and workflow only in the communities of `--write-communities`.

    With `--transport http` the server acts with the personal identity of
    whoever signs in through it with their Google account. Settings also come from
    PYNTERACTA_MCP_* variables and from the [mcp_server] table of config.toml; secrets are
    given only as files. Neither server ever opens the browser. Needs the `pynteracta[mcp]`
    extra.
    """
    state: CliState = ctx.obj
    given: dict[str, Any] = {
        "host": host,
        "port": port,
        "public_url": public_url,
        "web_client_id": web_client_id,
        "client_secret_file": client_secret_file,
        "server_key_file": server_key_file,
        "state_dir": state_dir,
        "tls_cert_file": tls_cert_file,
        "tls_key_file": tls_key_file,
        "session_idle_timeout": session_idle_timeout,
        "max_sessions": max_sessions,
        "rate_limit": rate_limit,
        "client_registration_ttl": client_registration_ttl,
    }
    http = {name: value for name, value in given.items() if value is not None}
    if transport is Transport.stdio and http:
        raise _fail("Error: network server options require --transport http.")
    # Su stdio la chiamata resta quella della spec 11; in rete porta trasporto e impostazioni
    # date (le altre le legge la libreria da PYNTERACTA_MCP_* e da [mcp_server]).
    network: dict[str, Any] = (
        {"transport": transport.value, "http": http} if transport is Transport.http else {}
    )
    # Le opzioni delle scritture valgono nei due trasporti; passano solo quelle date.
    writes: dict[str, Any] = {
        name: value
        for name, value in {
            "enable_writes": enable_writes,
            "write_communities": write_communities,
            "max_writes": max_writes,
        }.items()
        if value
    }
    if dry_run_writes:
        writes["dry_run_writes"] = True
    try:
        mcp_server.serve(
            profile if profile is not None else state.profile,
            enable_task_writes=enable_task_writes,
            **writes,
            log_level=state.log_level,
            config_file=state.config_file,
            overrides=_profile_overrides(state),
            **network,
        )
    except ImportError as exc:
        # Extra ``mcp`` non installato: il messaggio dice quale installare.
        raise _fail(str(exc)) from None
    except ConfigurationError as exc:
        raise _fail(f"Error: {exc}") from None


@app.command("bridge")
def mcp_bridge(
    ctx: typer.Context,
    url: Annotated[
        str,
        typer.Option("--url", help="URL of the network MCP server, e.g. https://host/mcp."),
    ],
    login_timeout: Annotated[
        float,
        typer.Option(
            "--login-timeout", help="Seconds to wait for the sign-in in the browser (default 300)."
        ),
    ] = 300.0,
    logout: Annotated[
        bool,
        typer.Option(
            "--logout",
            help=(
                "Remove the bridge's tokens for this server from the system keychain, without "
                "network, and exit."
            ),
        ),
    ] = False,
) -> None:
    """Local stdio bridge to a network MCP server, for clients such as Claude Desktop.

    The MCP client starts this command as a local process. On first use the bridge opens the
    browser to sign in to the server with your Google account; its tokens stay in the system
    keychain. Standard output carries the MCP protocol only; logs go to standard error. Needs
    the `pynteracta[mcp]` extra.
    """
    state: CliState = ctx.obj
    try:
        if logout:
            removed = mcp_server.bridge_logout(url)
            note = "Removed the bridge sign-in for" if removed else "Nothing to remove for"
            typer.echo(f"{note} {url}.", err=True)
            return
        mcp_server.bridge(url, login_timeout=login_timeout, log_level=state.log_level)
    except ImportError as exc:
        raise _fail(str(exc)) from None
    except ConfigurationError as exc:
        raise _fail(f"Error: {exc}") from None
