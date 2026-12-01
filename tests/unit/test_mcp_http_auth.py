# SPDX-License-Identifier: Apache-2.0
"""Server MCP di rete: login, metadati, registrazione, consenso, stato (spec 14)."""

from __future__ import annotations

import logging
import time
import webbrowser
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import httpx2
import pytest
import respx
from fastmcp.server.auth import cimd
from fastmcp.server.auth.ssrf import SSRFFetchResponse
from fastmcp.utilities import token_cache
from mcp_http_helpers import (
    CLIENT_SECRET,
    EMAIL_SCOPE,
    OTHER_SERVER_KEY,
    PERSON_A,
    PUBLIC_URL,
    RESOURCE,
    FakeGoogle,
    FakeInteracta,
    _pkce,
    authorize,
    http_client,
    json_of,
    login,
    network_server,
    refresh,
    register,
)

from pynteracta import keychain, mcp_server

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


def _state_bytes(state_dir: Path) -> bytes:
    return b"".join(path.read_bytes() for path in state_dir.rglob("*") if path.is_file())


class TestState:
    # criterio: 14-C27
    @pytest.mark.asyncio
    async def test_state_files_hold_no_clear_secret(self, tmp_path: Path) -> None:
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            trace = await login(http, PERSON_A, resource=RESOURCE)
        content = _state_bytes(net.settings.state_dir)
        assert content, "the proxy wrote nothing to the state directory"
        for secret in (
            PERSON_A.refresh_token,
            PERSON_A.access_token(1),
            CLIENT_SECRET,
            trace.tokens["access_token"],
            trace.tokens["refresh_token"],
            PERSON_A.email,
        ):
            assert secret.encode() not in content, secret

    # criterio: 14-C28
    @pytest.mark.asyncio
    @respx.mock
    async def test_restart_with_the_same_key_keeps_the_login(self, tmp_path: Path) -> None:
        FakeInteracta().install()
        google = FakeGoogle()
        before = network_server(tmp_path, google=google)
        async with http_client(before.app, PUBLIC_URL) as http:
            trace = await login(http, PERSON_A, resource=RESOURCE)
        after = network_server(tmp_path, google=google)
        async with http_client(after.app, PUBLIC_URL) as http:
            renewed = await refresh(http, trace.client_id, trace.tokens["refresh_token"])
            assert renewed.status_code == 200, renewed.text  # noqa: PLR2004
            async with after.bearer_client(json_of(renewed)["access_token"]) as client:
                result = await client.call_tool("get_current_identity", {})
        assert result.structured_content["origin"] == "server_login"
        assert not any("authorize" in call for call in google.calls)

    # criterio: 14-C28
    @pytest.mark.asyncio
    @pytest.mark.parametrize("damage", ["other_key", "corrupted"])
    async def test_unreadable_state_means_signing_in_again(
        self, tmp_path: Path, damage: str, caplog: pytest.LogCaptureFixture
    ) -> None:
        google = FakeGoogle()
        before = network_server(tmp_path, google=google)
        async with http_client(before.app, PUBLIC_URL) as http:
            trace = await login(http, PERSON_A, resource=RESOURCE)
        overrides: dict[str, Any] = {}
        if damage == "other_key":
            overrides["server_key"] = OTHER_SERVER_KEY
        else:
            # Voci rovinate (scrittura interrotta, altro formato); i file ``-info.json`` sono i
            # metadati interni dell'archivio e restano intatti.
            for path in before.settings.state_dir.rglob("*.json"):
                if not path.name.endswith("-info.json"):
                    path.write_bytes(b'{"value": "rovinato"}')
        after = network_server(tmp_path, google=google, **overrides)
        async with http_client(after.app, PUBLIC_URL) as http:
            renewed = await refresh(http, trace.client_id, trace.tokens["refresh_token"])
            health = await http.get("/health")
            fresh = await login(http, PERSON_A, resource=RESOURCE)
        assert renewed.status_code in (400, 401)
        assert json_of(renewed)["error"] in ("invalid_grant", "invalid_client")
        assert health.status_code == 200  # noqa: PLR2004
        assert fresh.tokens["access_token"]
        assert not [
            r
            for r in caplog.records
            if r.name.startswith("pynteracta") and r.levelno >= logging.ERROR
        ]

    # criterio: 14-C29
    @pytest.mark.asyncio
    async def test_new_client_secret_keeps_the_state_readable(self, tmp_path: Path) -> None:
        google = FakeGoogle()
        before = network_server(tmp_path, google=google)
        async with http_client(before.app, PUBLIC_URL) as http:
            trace = await login(http, PERSON_A, resource=RESOURCE)
        after = network_server(tmp_path, google=google, client_secret="altro-segreto-finto")
        async with http_client(after.app, PUBLIC_URL) as http:
            renewed = await refresh(http, trace.client_id, trace.tokens["refresh_token"])
        assert renewed.status_code == 200, renewed.text  # noqa: PLR2004


_INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "prova", "version": "1"},
    },
}


async def _mcp_request(http: Any, token: str) -> Any:
    return await http.post(
        "/mcp",
        json=_INITIALIZE,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream",
        },
    )


def _shift_cache_clock(monkeypatch: pytest.MonkeyPatch, seconds: float) -> None:
    """Sposta in avanti l'orologio della cache delle verifiche di fastmcp, solo lì."""
    real = time.time
    clock = SimpleNamespace(time=lambda: real() + seconds, monotonic=time.monotonic)
    monkeypatch.setattr(token_cache, "time", clock)


class TestGoogleVerification:
    """Verifica del token presso Google: cache e Google che non risponde (task 14-T23)."""

    # criterio: 14-C42
    @pytest.mark.asyncio
    async def test_a_verification_is_remembered_for_five_minutes(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            token = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            first = await _mcp_request(http, token)
            before = net.google.verifications()
            again = await _mcp_request(http, token)
            assert net.google.verifications() == before
            _shift_cache_clock(monkeypatch, 301)
            later = await _mcp_request(http, token)
        assert (first.status_code, again.status_code, later.status_code) == (200, 200, 200)
        assert net.google.verifications() == before + 1

    # criterio: 14-C42
    @pytest.mark.asyncio
    async def test_a_token_expiring_sooner_is_verified_again_at_its_expiry(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        net = network_server(tmp_path, google=FakeGoogle(tokeninfo_expires_in=60))
        async with http_client(net.app, PUBLIC_URL) as http:
            token = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            await _mcp_request(http, token)
            before = net.google.verifications()
            _shift_cache_clock(monkeypatch, 61)
            response = await _mcp_request(http, token)
        assert response.status_code == 200  # noqa: PLR2004
        assert net.google.verifications() == before + 1

    # criterio: 14-C43
    @pytest.mark.asyncio
    @pytest.mark.parametrize("failure", ["timeout", "connect", "503", "body_timeout"])
    @respx.mock
    async def test_google_not_answering_gives_503_not_401(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
        failure: str,
    ) -> None:
        caplog.set_level(logging.DEBUG)
        interacta = respx.route().mock(return_value=httpx.Response(500))
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            token = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            # Verifica già ricordata scaduta: la richiesta deve tornare da Google.
            _shift_cache_clock(monkeypatch, 301)
            net.google.verify_failure = failure
            response = await _mcp_request(http, token)
        assert response.status_code == 503  # noqa: PLR2004
        assert response.headers["retry-after"] == "30"
        # Un errore JSON-RPC, che i client MCP mostrano così com'è.
        assert "cannot verify the sign-in with Google" in json_of(response)["error"]["message"]
        assert "www-authenticate" not in response.headers
        assert token not in response.text
        assert token not in caplog.text
        assert "ya29.finto" not in caplog.text
        assert interacta.call_count == 0

    # criterio: 14-C43
    @pytest.mark.asyncio
    async def test_token_rejected_by_google_still_gets_401(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            token = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            _shift_cache_clock(monkeypatch, 301)
            net.google.verify_failure = "400"
            response = await _mcp_request(http, token)
        assert response.status_code == 401  # noqa: PLR2004
        assert "resource_metadata" in response.headers["www-authenticate"]


class TestGoogleProxyAndRenewal:
    """Proxy dell'ambiente nella verifica e Google che non risponde al rinnovo (task 14-T26)."""

    # criterio: 14-C46
    def test_verification_goes_through_the_environment_proxy(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example.org:3128")
        for name in ("NO_PROXY", "no_proxy", "ALL_PROXY", "all_proxy"):
            monkeypatch.delenv(name, raising=False)
        net = network_server(tmp_path, direct_google=True)
        client = net.mcp.auth._token_validator._http_client
        tokeninfo = httpx2.URL("https://oauth2.googleapis.com/tokeninfo")
        # Il trasporto scelto per Google è quello del proxy, non quello diretto del client.
        assert client._transport_for_url(tokeninfo) is not client._transport

    # criterio: 14-C47
    @pytest.mark.asyncio
    @pytest.mark.parametrize("failure", ["timeout", "connect", "503"])
    async def test_google_not_answering_the_renewal_gives_503_and_keeps_the_refresh_token(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture, failure: str
    ) -> None:
        caplog.set_level(logging.DEBUG)
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            trace = await login(http, PERSON_A, resource=RESOURCE)
            refresh_token = trace.tokens["refresh_token"]
            net.google.refresh_failure = failure
            failed = await refresh(http, trace.client_id, refresh_token)
            net.google.refresh_failure = None
            again = await refresh(http, trace.client_id, refresh_token)
        assert failed.status_code == 503  # noqa: PLR2004
        assert failed.headers["retry-after"] == "30"
        assert json_of(failed)["error"] == "temporarily_unavailable"
        assert "cannot renew the sign-in" in json_of(failed)["error_description"]
        assert refresh_token not in failed.text
        assert refresh_token not in caplog.text
        assert "ya29.finto" not in caplog.text
        assert "1//finto" not in caplog.text
        # Il refresh token non è stato consumato dal tentativo fallito.
        assert again.status_code == 200  # noqa: PLR2004


class TestNoBrowser:
    # criterio: 14-C40
    @pytest.mark.asyncio
    @respx.mock
    async def test_server_never_opens_the_browser(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        opened: list[Any] = []
        monkeypatch.setattr(webbrowser, "open", lambda *a, **k: opened.append(a))
        exchange = FakeInteracta().install()["exchange"]
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            trace = await login(http, PERSON_A, resource=RESOURCE)
            async with net.bearer_client(trace.tokens["access_token"]) as client:
                await client.call_tool("get_current_identity", {})
                exchange.mock(return_value=httpx.Response(401, json={}))
                await client.call_tool("list_communities", {}, raise_on_error=False)
            await refresh(http, trace.client_id, trace.tokens["refresh_token"])
        assert opened == []

    # criterio: 14-C40
    def test_server_modules_do_not_use_the_browser(self) -> None:
        package = Path(mcp_server.__file__).parent
        for name in ("__init__", "server", "http_server", "sources", "tools_read", "errors"):
            assert "webbrowser" not in (package / f"{name}.py").read_text(encoding="utf-8")
