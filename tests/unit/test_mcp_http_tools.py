# SPDX-License-Identifier: Apache-2.0
"""Strumenti del server MCP di rete: elenco, risultati ed errori uguali a stdio (spec 14)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from fastmcp import Client
from google_fakes import MemoryKeychain, save_session, token_response
from mcp_helpers import (
    ALL_TOOL_CALLS,
    GOOGLE_PROFILE,
    call,
    connect,
    data_of,
    mock_all_tools,
    mock_google_exchange,
    text_of,
    write_config,
)
from mcp_http_helpers import (
    PERSON_A,
    PUBLIC_URL,
    RESOURCE,
    TENANT,
    USER_IDS,
    FakeInteracta,
    http_client,
    login,
    network_server,
)

from pynteracta import google_oauth, mcp_server


def _described(tools: list[Any]) -> list[dict[str, Any]]:
    return sorted(
        (
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.input_schema,
                "annotations": tool.annotations.model_dump(exclude_none=True)
                if tool.annotations
                else None,
            }
            for tool in tools
        ),
        key=lambda tool: str(tool["name"]),
    )


class TestToolList:
    # criterio: 14-C02
    @pytest.mark.asyncio
    async def test_network_list_matches_stdio_without_writes(
        self, tmp_path: Path, snapshot: object
    ) -> None:
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            trace = await login(http, PERSON_A, resource=RESOURCE)
            async with net.bearer_client(trace.tokens["access_token"]) as client:
                network = _described(await client.list_tools())
        stdio_server = mcp_server.build_server(
            "sa", enable_task_writes=False, config_file=write_config(tmp_path)
        )
        async with Client(stdio_server) as client:
            stdio = _described(await client.list_tools())
        assert len(network) == 13  # noqa: PLR2004
        assert network == stdio
        assert network == snapshot


async def _network_results(tmp_path: Path, calls: list[tuple[str, dict[str, Any]]]) -> list[Any]:
    net = network_server(tmp_path / "rete")
    async with http_client(net.app, PUBLIC_URL) as http:
        token = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
        async with net.bearer_client(token) as client:
            return [
                await client.call_tool(name, arguments, raise_on_error=False)
                for name, arguments in calls
            ]


async def _stdio_results(
    tmp_path: Path, memory_keychain: MemoryKeychain, calls: list[tuple[str, dict[str, Any]]]
) -> list[Any]:
    save_session(memory_keychain, GOOGLE_PROFILE)
    respx.post(google_oauth.TOKEN_URL).mock(return_value=token_response(refresh_token=None))
    (tmp_path / "stdio").mkdir(exist_ok=True)
    async with connect(tmp_path / "stdio", GOOGLE_PROFILE) as client:
        return [await call(client, name, arguments) for name, arguments in calls]


def _outcome(result: Any) -> Any:
    return ("error", text_of(result)) if result.is_error else ("ok", result.structured_content)


class TestIdentity:
    # criterio: 14-C23
    @pytest.mark.asyncio
    @respx.mock
    async def test_network_identity_is_personal(self, tmp_path: Path) -> None:
        FakeInteracta().install()
        (result,) = await _network_results(tmp_path, [("get_current_identity", {})])
        assert data_of(result) == {
            "user": {"id": USER_IDS["A"], "name": PERSON_A.name, "email": PERSON_A.email},
            "identity_type": "google_oauth2",
            "origin": "server_login",
            "tenant": TENANT,
            "write_groups": [],
            "write_communities": [],
            "dry_run": False,
            "max_writes": 20,
            "writes_remaining": None,
            "warnings": [],
        }


_READ_CALLS = [(name, args) for name, args in ALL_TOOL_CALLS[1:13]]


class TestParity:
    # criterio: 14-C24
    @pytest.mark.asyncio
    async def test_read_tools_return_the_same_results(
        self, tmp_path: Path, memory_keychain: MemoryKeychain, tz_rome: None
    ) -> None:
        assert len(_READ_CALLS) == 12  # noqa: PLR2004
        with respx.mock:
            mock_google_exchange()
            mock_all_tools()
            stdio = await _stdio_results(tmp_path, memory_keychain, _READ_CALLS)
        with respx.mock:
            mock_google_exchange()
            mock_all_tools()
            network = await _network_results(tmp_path, _READ_CALLS)
        for (name, _args), left, right in zip(_READ_CALLS, stdio, network, strict=True):
            assert left.is_error is False, (name, text_of(left))
            assert _outcome(left) == _outcome(right), name

    # criterio: 14-C24
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "answer",
        [httpx.Response(404, json={}), httpx.Response(403, json={}), httpx.ReadTimeout("t")],
        ids=["404", "403", "timeout"],
    )
    async def test_errors_have_the_same_text(
        self, tmp_path: Path, memory_keychain: MemoryKeychain, answer: Any
    ) -> None:
        calls = [
            ("get_post", {"post_id": 501}),
            ("get_community", {"community_id": 10}),
            ("list_post_comments", {"post_id": 501}),
        ]

        def failing() -> None:
            mock_google_exchange()
            routes = mock_all_tools()
            for key in ("post", "community", "comments"):
                if isinstance(answer, Exception):
                    routes[key].mock(side_effect=answer)
                else:
                    routes[key].mock(return_value=answer)

        with respx.mock:
            failing()
            stdio = await _stdio_results(tmp_path, memory_keychain, calls)
        with respx.mock:
            failing()
            network = await _network_results(tmp_path, calls)
        for (name, _args), left, right in zip(calls, stdio, network, strict=True):
            assert left.is_error is True, name
            assert _outcome(left) == _outcome(right), name
