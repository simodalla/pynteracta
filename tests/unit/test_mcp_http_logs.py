# SPDX-License-Identifier: Apache-2.0
"""Log del server MCP di rete: chiavi derivate, identificativo opaco, accesso (spec 14)."""

from __future__ import annotations

import ast
import json
import logging
import re
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from cryptography.fernet import Fernet
from mcp_helpers import COMMUNITIES
from mcp_http_helpers import (
    CLIENT_SECRET,
    PERSON_A,
    PERSON_B,
    PUBLIC_URL,
    RESOURCE,
    SERVER_KEY,
    FakeInteracta,
    http_client,
    login,
    network_server,
    refresh,
)
from mcp_write_helpers import (
    ALLOWED,
    MIXED_OUTCOMES,
    MIXED_WRITES_CAP,
    SECRET_COMMENT,
    SECRET_FIELD,
    SECRET_TEXT,
    SECRET_TITLE,
    WriteInteracta,
    log_lines,
    mixed_writes,
    write_calls,
)

from pynteracta.logging import setup_default_logging
from pynteracta.mcp_server import server
from pynteracta.mcp_server.keys import ServerKeys

_KEY = b"chiave-del-server-finta-di-32-by"
_OTHER_KEY = b"un-altra-chiave-del-server-32-by"


class TestServerKeys:
    # criterio: 14-C29
    def test_derived_keys_are_distinct(self) -> None:
        keys = ServerKeys.derive(_KEY)
        raw_fernet = keys.storage_fernet_key
        assert len({raw_fernet, keys.jwt_signing_key, keys.person_id_key}) == 3  # noqa: PLR2004
        assert _KEY not in (keys.jwt_signing_key, keys.person_id_key)
        token = Fernet(raw_fernet).encrypt(b"x")
        assert Fernet(raw_fernet).decrypt(token) == b"x"

    # criterio: 14-C32
    def test_opaque_id_is_stable_and_keyed(self) -> None:
        first = ServerKeys.derive(_KEY).opaque_id("sub-finto-A")
        again = ServerKeys.derive(_KEY).opaque_id("sub-finto-A")
        other_key = ServerKeys.derive(_OTHER_KEY).opaque_id("sub-finto-A")
        other_sub = ServerKeys.derive(_KEY).opaque_id("sub-finto-B")
        assert first == again
        assert first != other_key
        assert first != other_sub
        assert re.fullmatch(r"[0-9a-f]{12}", first)
        assert "sub-finto" not in first

    def test_repr_hides_the_keys(self) -> None:
        text = repr(ServerKeys.derive(_KEY))
        keys = ServerKeys.derive(_KEY)
        for secret in (keys.jwt_signing_key, keys.person_id_key, keys.storage_fernet_key):
            assert secret.hex() not in text
            assert repr(secret) not in text


class TestHealth:
    # criterio: 14-C33
    @pytest.mark.asyncio
    @respx.mock
    async def test_health_is_minimal_and_unauthenticated(self, tmp_path: Path) -> None:
        interacta = respx.route().mock(return_value=httpx.Response(500))
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            response = await http.get("/health")
        assert response.status_code == 200  # noqa: PLR2004
        assert json.loads(response.content) == {"status": "ok"}
        assert net.google.calls == []
        assert interacta.call_count == 0


def _all_logs(capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture) -> str:
    captured = capsys.readouterr()
    return captured.err + captured.out + caplog.text


def _server_with_logging(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> Any:
    """Il server di rete con i log come li configura ``serve()``: JSON su stderr, terze parti
    zittite dopo la costruzione del server (fastmcp, se importato con il suo logging attivo, lo
    riconfigura costruendo il server)."""
    net = network_server(tmp_path)
    caplog.set_level(logging.DEBUG)
    setup_default_logging("DEBUG", json=True)
    server.quiet_third_party_loggers()
    return net


def _access_lines(logs: str) -> list[dict[str, Any]]:
    """Le righe di accesso, dal JSON su stderr o dal dizionario registrato da ``caplog``."""
    lines = []
    for line in logs.splitlines():
        if "mcp.http.request" not in line or "{" not in line:
            continue
        payload = line[line.index("{") :]
        try:
            lines.append(json.loads(payload))
        except json.JSONDecodeError:
            lines.append(ast.literal_eval(payload))
    return lines


@pytest.mark.usefixtures("clean_logging")
class TestAccessLog:
    # criterio: 14-C30
    @pytest.mark.asyncio
    async def test_access_line_has_no_query(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        net = _server_with_logging(tmp_path, caplog)
        async with http_client(net.app, PUBLIC_URL) as http:
            await http.get("/auth/callback?code=CODICE-FINTO&state=STATO-FINTO")
            await http.get("/health?x=VALORE-FINTO")
        logs = _all_logs(capsys, caplog)
        lines = _access_lines(logs)
        paths = [(line["method"], line["path"]) for line in lines]
        assert ("GET", "/auth/callback") in paths
        assert ("GET", "/health") in paths
        for line in lines:
            assert isinstance(line["status"], int)
            assert isinstance(line["duration_ms"], (int, float))
        for value in ("CODICE-FINTO", "STATO-FINTO", "VALORE-FINTO"):
            assert value not in logs, value

    # criterio: 14-C31
    # criterio: 14-C32
    @pytest.mark.asyncio
    @respx.mock
    async def test_full_flow_logs_no_secret_and_no_personal_data(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        FakeInteracta().install()
        respx.get(f"{COMMUNITIES}/10/details").mock(return_value=httpx.Response(404, json={}))
        net = _server_with_logging(tmp_path, caplog)
        async with http_client(net.app, PUBLIC_URL) as http:
            a = await login(http, PERSON_A, resource=RESOURCE)
            b = await login(http, PERSON_B, resource=RESOURCE)
            tokens = [a.tokens["access_token"], b.tokens["access_token"]]
            for token in tokens:
                async with net.bearer_client(token) as client:
                    await client.call_tool("get_current_identity", {})
                    await client.call_tool(
                        "get_community", {"community_id": 10}, raise_on_error=False
                    )
            # Errori del proxy OAuth: codice sconosciuto e refresh token sbagliato.
            await http.get("/auth/callback?code=codice-sconosciuto&state=stato-sconosciuto")
            await refresh(http, a.client_id, "refresh-sbagliato")
            await http.post("/mcp", json={}, headers={"Authorization": "Bearer bearer-finto"})
        logs = _all_logs(capsys, caplog)
        secrets = [
            *tokens,
            a.tokens["refresh_token"],
            b.tokens["refresh_token"],
            PERSON_A.access_token(1),
            PERSON_B.access_token(1),
            PERSON_A.refresh_token,
            PERSON_B.refresh_token,
            CLIENT_SECRET,
            SERVER_KEY.decode(),
            "bearer-finto",
            "codice-sconosciuto",
            "stato-sconosciuto",
            PERSON_A.code,
        ]
        personal = [
            PERSON_A.email,
            PERSON_B.email,
            PERSON_A.name,
            PERSON_B.name,
            "Rossi",
            "Bianchi",
            PERSON_A.sub,
            PERSON_B.sub,
        ]
        for value in secrets + personal:
            assert value not in logs, value
        keys = ServerKeys.derive(SERVER_KEY)
        people = {line.get("person") for line in _access_lines(logs)}
        assert keys.opaque_id(PERSON_A.sub) in people
        assert keys.opaque_id(PERSON_B.sub) in people


def _writing_server(tmp_path: Path, caplog: pytest.LogCaptureFixture, **overrides: Any) -> Any:
    """Il server di rete con tutti i gruppi di scrittura e i log di ``serve()``."""
    net = network_server(
        tmp_path,
        enable_writes=["tasks,comments,posts,workflow"],
        write_communities=[str(ALLOWED)],
        max_writes=MIXED_WRITES_CAP,
        **overrides,
    )
    caplog.set_level(logging.DEBUG)
    setup_default_logging("DEBUG", json=True)
    server.quiet_third_party_loggers()
    return net


@pytest.mark.usefixtures("clean_logging")
class TestWriteTrace:
    # criterio: 18-C12
    @pytest.mark.asyncio
    @respx.mock
    async def test_trace_person_is_the_one_of_the_access_line(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        FakeInteracta().install()
        respx.route().mock(side_effect=WriteInteracta())
        net = _writing_server(tmp_path, caplog)
        async with http_client(net.app, PUBLIC_URL) as http:
            for person in (PERSON_A, PERSON_B):
                token = (await login(http, person, resource=RESOURCE)).tokens["access_token"]
                capsys.readouterr()
                async with net.bearer_client(token) as client:
                    await client.call_tool("add_comment", write_calls()["add_comment"])
                err = capsys.readouterr().err
                opaque = ServerKeys.derive(SERVER_KEY).opaque_id(person.sub)
                traced = log_lines(err, "mcp.write")
                assert [line["person"] for line in traced] == [opaque]
                assert traced[0]["outcome"] == "ok"
                accessed = {
                    line.get("person")
                    for line in log_lines(err, "mcp.http.request")
                    if line["path"] == "/mcp"
                }
                assert accessed == {opaque}

    # criterio: 18-C13
    @pytest.mark.asyncio
    @pytest.mark.parametrize("dry_run", [False, True], ids=["invio", "prova"])
    @respx.mock
    async def test_logs_carry_no_content_no_sub_and_no_token(
        self,
        tmp_path: Path,
        dry_run: bool,
        capsys: pytest.CaptureFixture[str],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        FakeInteracta().install()
        interacta = WriteInteracta()
        respx.route().mock(side_effect=interacta)
        net = _writing_server(tmp_path, caplog, dry_run_writes=dry_run)
        async with http_client(net.app, PUBLIC_URL) as http:
            signed = await login(http, PERSON_A, resource=RESOURCE)
            token = signed.tokens["access_token"]
            async with net.bearer_client(token) as client:

                async def call_tool(tool: str, arguments: dict[str, Any]) -> Any:
                    return await client.call_tool(tool, arguments, raise_on_error=False)

                if dry_run:
                    for tool, arguments in write_calls().items():
                        await call_tool(tool, arguments)
                else:
                    await mixed_writes(call_tool, interacta)
        captured = capsys.readouterr()
        logs = captured.err + captured.out + caplog.text
        lines = log_lines(captured.err, "mcp.write")
        assert {line["outcome"] for line in lines} == ({"dry_run"} if dry_run else MIXED_OUTCOMES)
        opaque = ServerKeys.derive(SERVER_KEY).opaque_id(PERSON_A.sub)
        assert {line["person"] for line in lines} == {opaque}
        content = (SECRET_TITLE, SECRET_TEXT, SECRET_COMMENT, SECRET_FIELD, "riservato")
        personal = (PERSON_A.sub, PERSON_A.email, PERSON_A.name, "Rossi")
        secrets = (
            token,
            signed.tokens["refresh_token"],
            PERSON_A.access_token(1),
            PERSON_A.refresh_token,
            CLIENT_SECRET,
            SERVER_KEY.decode(),
        )
        for value in (*content, *personal, *secrets):
            assert value not in logs, value
