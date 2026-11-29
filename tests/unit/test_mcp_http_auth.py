# SPDX-License-Identifier: Apache-2.0
"""Server MCP di rete: login, metadati, registrazione, consenso, stato (spec 14)."""

from __future__ import annotations

import webbrowser
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from fastmcp.server.auth import cimd
from fastmcp.server.auth.ssrf import SSRFFetchResponse
from mcp_http_helpers import (
    EMAIL_SCOPE,
    PERSON_A,
    PUBLIC_URL,
    RESOURCE,
    _pkce,
    authorize,
    http_client,
    json_of,
    login,
    network_server,
    register,
)

from pynteracta import keychain

_CLAUDE_CODE_METADATA = "https://claude.ai/oauth/claude-code-client-metadata"


class TestStartup:
    # criterio: 14-C15
    @pytest.mark.asyncio
    @respx.mock
    async def test_no_request_and_no_browser_until_the_first_request(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        interacta = respx.route().mock(return_value=httpx.Response(500))
        opened: list[Any] = []
        monkeypatch.setattr(webbrowser, "open", lambda *a, **k: opened.append(a))
        monkeypatch.setattr(keychain, "open_keychain", lambda: pytest.fail("no keychain"))
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL):
            pass
        assert net.google.calls == []
        assert interacta.call_count == 0
        assert opened == []


class TestProtectedResource:
    # criterio: 14-C16
    @pytest.mark.asyncio
    @pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer non-valido"}])
    @respx.mock
    async def test_request_without_valid_bearer_gets_401(
        self, tmp_path: Path, headers: dict[str, str]
    ) -> None:
        interacta = respx.route().mock(return_value=httpx.Response(500))
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            response = await http.post(
                "/mcp",
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                headers={**headers, "Accept": "application/json, text/event-stream"},
            )
        assert response.status_code == 401  # noqa: PLR2004
        assert "resource_metadata" in response.headers["www-authenticate"]
        assert interacta.call_count == 0

    # criterio: 14-C16
    @pytest.mark.asyncio
    async def test_metadata_declare_openid_and_email(self, tmp_path: Path) -> None:
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            response = await http.get("/.well-known/oauth-protected-resource/mcp")
        scopes = set(json_of(response)["scopes_supported"])
        assert "openid" in scopes
        assert EMAIL_SCOPE in scopes


class TestRegistration:
    # criterio: 14-C25
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("redirect_uri", "accepted"),
        [
            ("http://localhost:5555/callback", True),
            ("http://127.0.0.1:5555/callback", True),
            ("http://evil.example/callback", False),
            ("https://evil.example/callback", False),
        ],
    )
    async def test_only_loopback_redirects_register(
        self, tmp_path: Path, redirect_uri: str, accepted: bool
    ) -> None:
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            response = await register(http, redirect_uri)
        assert (response.status_code == 201) is accepted  # noqa: PLR2004

    # criterio: 14-C25
    @pytest.mark.asyncio
    async def test_claude_code_metadata_document_is_accepted(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        document = {
            "client_id": _CLAUDE_CODE_METADATA,
            "client_name": "Claude Code",
            "redirect_uris": ["http://localhost:5555/callback"],
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",
        }

        async def fake_fetch(url: str, **_kwargs: Any) -> SSRFFetchResponse:
            assert url == _CLAUDE_CODE_METADATA
            return SSRFFetchResponse(content=json_dumps(document), status_code=200, headers={})

        monkeypatch.setattr(cimd, "ssrf_safe_fetch_response", fake_fetch)
        net = network_server(tmp_path)
        _verifier, challenge = _pkce()
        async with http_client(net.app, PUBLIC_URL) as http:
            response = await authorize(http, _CLAUDE_CODE_METADATA, challenge, RESOURCE)
        assert response.status_code == 302  # noqa: PLR2004
        assert "/consent?txn_id=" in response.headers["location"]


class TestConsent:
    # criterio: 14-C26
    @pytest.mark.asyncio
    async def test_consent_page_first_then_remembered(self, tmp_path: Path) -> None:
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            first = await login(http, PERSON_A, resource=RESOURCE)
            second = await login(http, PERSON_A, resource=RESOURCE, client_id=first.client_id)
        assert first.consent_page_shown is True
        assert second.consent_page_shown is False


def json_dumps(value: Any) -> bytes:
    import json  # noqa: PLC0415

    return json.dumps(value).encode()
