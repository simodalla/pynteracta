# SPDX-License-Identifier: Apache-2.0
"""Strumenti del server MCP di rete: elenco, risultati ed errori uguali a stdio (spec 14)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastmcp import Client
from mcp_helpers import write_config
from mcp_http_helpers import PERSON_A, PUBLIC_URL, RESOURCE, http_client, login, network_server

from pynteracta import mcp_server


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
        assert len(network) == 12  # noqa: PLR2004
        assert network == stdio
        assert network == snapshot
