# SPDX-License-Identifier: Apache-2.0
"""Garanzie di fastmcp su cui poggia il server MCP (spec 11, T05).

Questi test non provano codice di pynteracta: fissano i comportamenti di fastmcp che il piano
dà per buoni e scattano se un aggiornamento li cambia.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from typing import Annotated, Any

import pytest
from fastmcp import Client, FastMCP
from fastmcp.exceptions import NotFoundError, ToolError, ValidationError
from fastmcp.server.middleware import Middleware, MiddlewareContext
from pydantic import Field

_OUR_TEXT = "[validation] testo nostro"
_SECRET = "dettaglio-interno-da-non-mostrare"


class _Translate(Middleware):
    """Trasforma gli errori di validazione degli argomenti in un ``ToolError`` nostro."""

    def __init__(self) -> None:
        self.seen: list[Exception] = []

    async def on_call_tool(self, context: MiddlewareContext[Any], call_next: Any) -> Any:
        try:
            return await call_next(context)
        except ValidationError as exc:
            self.seen.append(exc)
            raise ToolError(_OUR_TEXT) from None


def _server() -> tuple[FastMCP, _Translate, dict[str, int]]:
    mcp = FastMCP("contract", mask_error_details=True)
    middleware = _Translate()
    mcp.add_middleware(middleware)
    threads: dict[str, int] = {}

    @mcp.tool(annotations={"readOnlyHint": True})
    def read_thing(n: Annotated[int, Field(description="A number.")]) -> dict[str, Any]:
        """Read only."""
        threads["tool"] = threading.get_ident()
        return {"n": n}

    @mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
    def delete_thing() -> dict[str, Any]:
        """Destructive."""
        raise RuntimeError(_SECRET)

    return mcp, middleware, threads


def _text(result: Any) -> str:
    return "".join(getattr(block, "text", "") for block in result.content)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    [{"n": "abc"}, {}, {"n": 1, "unexpected": 2}],
    ids=["tipo-sbagliato", "mancante", "sconosciuto"],
)
async def test_middleware_translates_argument_validation_errors(arguments: dict[str, Any]) -> None:
    mcp, middleware, _ = _server()
    async with Client(mcp) as client:
        result = await client.call_tool("read_thing", arguments, raise_on_error=False)
    assert result.is_error is True
    assert _text(result) == _OUR_TEXT
    assert len(middleware.seen) == 1


@pytest.mark.asyncio
async def test_unknown_tool_is_not_a_validation_error() -> None:
    mcp, middleware, _ = _server()
    async with Client(mcp) as client:
        result = await client.call_tool("no_such_tool", {}, raise_on_error=False)
    assert result.is_error is True
    assert "Unknown tool" in _text(result)
    assert middleware.seen == []
    assert not issubclass(NotFoundError, ValidationError)


@pytest.mark.asyncio
async def test_list_tools_exposes_annotations() -> None:
    mcp, _, _ = _server()
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
    read, delete = tools["read_thing"].annotations, tools["delete_thing"].annotations
    assert read is not None
    assert delete is not None
    assert read.read_only_hint is True
    assert read.destructive_hint is None
    assert delete.read_only_hint is False
    assert delete.destructive_hint is True


@pytest.mark.asyncio
async def test_sync_tool_runs_outside_event_loop_thread() -> None:
    mcp, _, threads = _server()
    async with Client(mcp) as client:
        result = await client.call_tool("read_thing", {"n": 3}, raise_on_error=False)
    assert result.is_error is False
    assert result.structured_content == {"n": 3}
    assert threads["tool"] != threading.get_ident()


@pytest.mark.asyncio
async def test_mask_error_details_hides_unexpected_exception_message() -> None:
    mcp, _, _ = _server()
    async with Client(mcp) as client:
        result = await client.call_tool("delete_thing", {}, raise_on_error=False)
    assert result.is_error is True
    assert _SECRET not in _text(result)
    assert "RuntimeError" not in _text(result)


def test_settings_read_forced_environment_before_import() -> None:
    code = (
        "import json, fastmcp; s = fastmcp.settings; "
        "print(json.dumps([s.show_server_banner, s.check_for_updates, s.telemetry_mode, "
        "s.log_enabled]))"
    )
    env = {
        **os.environ,
        "FASTMCP_SHOW_SERVER_BANNER": "false",
        "FASTMCP_CHECK_FOR_UPDATES": "off",
        "FASTMCP_TELEMETRY_MODE": "off",
        "FASTMCP_LOG_ENABLED": "false",
        "FASTMCP_ENV_FILE": os.devnull,
    }
    proc = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True
    )
    assert json.loads(proc.stdout) == [False, "off", "off", False]
