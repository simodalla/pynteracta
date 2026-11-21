# SPDX-License-Identifier: Apache-2.0
"""mcp sub-commands: serve (server MCP locale su stdio, spec 11)."""

from __future__ import annotations

from typing import Annotated

import typer

from pynteracta import mcp_server
from pynteracta.cli._common import EXIT_CONFIG, CliState, _profile_overrides
from pynteracta.exceptions import ConfigurationError

app = typer.Typer(help="Local MCP server commands.", no_args_is_help=True)


@app.command("serve")
def mcp_serve(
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
                "Also expose create_task, edit_task and delete_task. Without it the server is "
                "read-only. Can only be enabled with this flag."
            ),
        ),
    ] = False,
) -> None:
    """Start the local MCP server on stdio, acting as the identity of the profile.

    Standard output carries the MCP protocol only; logs go to standard error. Starting the
    server makes no network request and never opens the browser: sign in first with
    `pynteracta auth login --google`. Needs the `pynteracta[mcp]` extra.
    """
    state: CliState = ctx.obj
    try:
        mcp_server.serve(
            profile if profile is not None else state.profile,
            enable_task_writes=enable_task_writes,
            log_level=state.log_level,
            config_file=state.config_file,
            overrides=_profile_overrides(state),
        )
    except ImportError as exc:
        # Extra ``mcp`` non installato: il messaggio dice quale installare.
        typer.echo(str(exc), err=True)
        raise typer.Exit(EXIT_CONFIG) from None
    except ConfigurationError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(EXIT_CONFIG) from None
