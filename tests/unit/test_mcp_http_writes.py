# SPDX-License-Identifier: Apache-2.0
"""Scritture a gruppi nel server MCP di rete: tetto per persona e log (spec 15)."""

from __future__ import annotations

import functools
import logging
from pathlib import Path
from typing import Any

import pytest
import respx
from mcp_http_helpers import (
    PERSON_A,
    PERSON_B,
    PUBLIC_URL,
    RESOURCE,
    FakeInteracta,
    NetworkServer,
    http_client,
    login,
    network_server,
)
from mcp_write_helpers import (
    ALLOWED,
    POST,
    SECRET_COMMENT,
    SECRET_FIELD,
    SECRET_TEXT,
    SECRET_TITLE,
    WriteInteracta,
    write_calls,
)

from pynteracta.logging import setup_default_logging
from pynteracta.mcp_server import http_server, server
from pynteracta.mcp_server.writes import WriteBudget

_IDLE = 100.0


class _Clock:
    """Un orologio simulato per il tetto per persona."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    fake = _Clock()
    monkeypatch.setattr(http_server, "WriteBudget", functools.partial(WriteBudget, clock=fake))
    return fake


def _install(**kwargs: Any) -> WriteInteracta:
    FakeInteracta().install()
    interacta = WriteInteracta(**kwargs)
    respx.route().mock(side_effect=interacta)
    return interacta


def _server(tmp_path: Path, **overrides: Any) -> NetworkServer:
    overrides.setdefault("enable_writes", ["comments"])
    overrides.setdefault("write_communities", [str(ALLOWED)])
    overrides.setdefault("session_idle_timeout", _IDLE)
    return network_server(tmp_path, **overrides)


async def _call(net: NetworkServer, token: str, tool: str, arguments: dict[str, Any]) -> Any:
    async with net.bearer_client(token) as client:
        return await client.call_tool(tool, arguments, raise_on_error=False)


async def _comment(net: NetworkServer, token: str) -> str:
    result = await _call(net, token, "add_comment", {"post_id": POST, "text": "ciao"})
    text = str(result.content[0].text)
    return "ok" if not result.is_error else text.split("]", maxsplit=1)[0].lstrip("[")


async def _remaining(net: NetworkServer, token: str) -> Any:
    result = await _call(net, token, "get_current_identity", {})
    return result.structured_content["writes_remaining"]


class TestPersonBudget:
    # criterio: 15-C16
    @pytest.mark.asyncio
    @respx.mock
    async def test_people_have_separate_counters(self, tmp_path: Path) -> None:
        interacta = _install()
        net = _server(tmp_path, max_writes=2)
        async with http_client(net.app, PUBLIC_URL) as http:
            a = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            b = (await login(http, PERSON_B, resource=RESOURCE)).tokens["access_token"]
            outcomes = [await _comment(net, a) for _ in range(3)]
            outcome_b = await _comment(net, b)
            remaining = (await _remaining(net, a), await _remaining(net, b))
        assert outcomes == ["ok", "ok", "write_limit_reached"]
        assert outcome_b == "ok"
        assert remaining == (0, 1)
        assert len(interacta.writes()) == 3  # noqa: PLR2004

    # criterio: 18-C05
    @pytest.mark.asyncio
    @respx.mock
    async def test_task_writes_count_per_person(self, tmp_path: Path) -> None:
        interacta = _install()
        net = _server(tmp_path, enable_writes=["tasks"], max_writes=1)
        task = write_calls()["create_task"]
        async with http_client(net.app, PUBLIC_URL) as http:
            a = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            b = (await login(http, PERSON_B, resource=RESOURCE)).tokens["access_token"]
            first = await _call(net, a, "create_task", task)
            second = await _call(net, a, "create_task", task)
            other = await _call(net, b, "create_task", task)
        assert first.is_error is False, first.content
        assert str(second.content[0].text).startswith("[write_limit_reached] ")
        assert other.is_error is False, other.content
        assert len(interacta.writes()) == 2  # noqa: PLR2004

    # criterio: 15-C16
    @pytest.mark.asyncio
    @respx.mock
    async def test_any_call_postpones_the_reset(self, tmp_path: Path, clock: _Clock) -> None:
        interacta = _install()
        net = _server(tmp_path, max_writes=1)
        async with http_client(net.app, PUBLIC_URL) as http:
            a = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            assert await _comment(net, a) == "ok"
            clock.now += _IDLE - 10
            await _call(net, a, "list_communities", {})
            clock.now += _IDLE - 10
            # Più di session_idle_timeout dopo la scrittura, meno dopo l'ultima chiamata.
            assert await _comment(net, a) == "write_limit_reached"
            clock.now += _IDLE + 1
            # Nessuna chiamata per più di session_idle_timeout: il tetto riparte.
            assert await _comment(net, a) == "ok"
        assert len(interacta.writes()) == 2  # noqa: PLR2004

    # criterio: 15-C16
    @pytest.mark.asyncio
    @respx.mock
    async def test_closing_the_session_keeps_the_counter(self, tmp_path: Path) -> None:
        _install()
        net = _server(tmp_path, max_writes=1, max_sessions=1)
        async with http_client(net.app, PUBLIC_URL) as http:
            a = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            b = (await login(http, PERSON_B, resource=RESOURCE)).tokens["access_token"]
            assert await _comment(net, a) == "ok"
            # La sessione di B chiude quella di A (max_sessions = 1).
            assert await _remaining(net, b) == 1
            assert await _comment(net, a) == "write_limit_reached"


@pytest.mark.usefixtures("clean_logging")
class TestLogs:
    # criterio: 15-C39
    @pytest.mark.asyncio
    @pytest.mark.parametrize("dry_run", [False, True], ids=["invio", "prova"])
    @respx.mock
    async def test_network_logs_carry_no_content_and_no_sub(
        self,
        tmp_path: Path,
        dry_run: bool,
        capsys: pytest.CaptureFixture[str],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        _install()
        net = _server(
            tmp_path,
            enable_writes=["tasks,comments,posts,workflow"],
            dry_run_writes=dry_run,
        )
        caplog.set_level(logging.DEBUG)
        setup_default_logging("DEBUG", json=True)
        server.quiet_third_party_loggers()
        async with http_client(net.app, PUBLIC_URL) as http:
            a = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            for tool, arguments in write_calls().items():
                result = await _call(net, a, tool, arguments)
                assert result.is_error is False, (tool, result.content)
        captured = capsys.readouterr()
        logs = captured.err + captured.out + caplog.text
        assert "mcp.http.request" in logs
        values = (SECRET_TITLE, SECRET_TEXT, SECRET_COMMENT, SECRET_FIELD, "riservato")
        for value in (*values, PERSON_A.sub, PERSON_A.email):
            assert value not in logs, value
