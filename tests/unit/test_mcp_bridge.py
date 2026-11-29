# SPDX-License-Identifier: Apache-2.0
"""Ponte stdio verso il server MCP di rete (spec 14)."""

from __future__ import annotations

import json
import multiprocessing
import socket
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any

import httpx
import keyring
import pytest
import respx
from bridge_child import run_child
from fastmcp import Client
from google_fakes import MemoryKeychain
from mcp.shared.exceptions import MCPError
from mcp_http_helpers import (
    OTHER_SERVER_KEY,
    PERSON_A,
    PUBLIC_URL,
    RESOURCE,
    USER_IDS,
    FakeGoogle,
    FakeInteracta,
    HeadlessBrowser,
    asgi_client_factory,
    http_client,
    network_server,
)

from pynteracta import keychain, mcp_server
from pynteracta.exceptions import ConfigurationError
from pynteracta.mcp_server import http_server
from pynteracta.mcp_server.bridge_client import (
    KeychainTokenStore,
    bridge_entry,
    build_bridge_proxy,
    logout_bridge,
)

_URL = "https://mcp.example.org/mcp"


@pytest.fixture
def isolated_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """La cartella cache utente (file di lock del ponte) dentro ``tmp_path``."""
    cache = tmp_path / "cache"
    monkeypatch.setattr("platformdirs.user_cache_dir", lambda *_a, **_k: str(cache))
    return cache


_WINDOWS_MAX_ENTRY = 2560


class TestStore:
    @pytest.mark.parametrize(
        ("url", "entry"),
        [
            ("https://MCP.example.org/mcp/", "mcp-bridge:https://mcp.example.org/mcp"),
            ("https://mcp.example.org/mcp?x=1#y", "mcp-bridge:https://mcp.example.org/mcp"),
            ("http://localhost:8765/mcp", "mcp-bridge:http://localhost:8765/mcp"),
        ],
    )
    def test_entry_is_bound_to_the_normalized_url(self, url: str, entry: str) -> None:
        assert bridge_entry(url) == entry

    @pytest.mark.asyncio
    async def test_collections_share_one_entry(self) -> None:
        kc = MemoryKeychain()
        store = KeychainTokenStore(kc, bridge_entry(_URL))
        await store.put("server", {"access_token": "a"}, collection="mcp-oauth-token")
        await store.put("server", {"client_id": "c"}, collection="mcp-oauth-client-info")
        assert list(kc.entries) == [bridge_entry(_URL)]
        again = KeychainTokenStore(kc, bridge_entry(_URL))
        assert await again.get("server", collection="mcp-oauth-token") == {"access_token": "a"}
        assert await again.delete("server", collection="mcp-oauth-token") is True
        assert await again.get("server", collection="mcp-oauth-token") is None
        await again.delete("server", collection="mcp-oauth-client-info")
        assert kc.entries == {}

    @pytest.mark.asyncio
    async def test_urls_have_separate_entries(self) -> None:
        kc = MemoryKeychain()
        await KeychainTokenStore(kc, bridge_entry(_URL)).put("k", {"v": 1}, collection="c")
        other = KeychainTokenStore(kc, bridge_entry("https://altro.example.org/mcp"))
        assert await other.get("k", collection="c") is None

    @pytest.mark.asyncio
    async def test_realistic_entry_fits_the_windows_limit(self) -> None:
        kc = MemoryKeychain()
        store = KeychainTokenStore(kc, bridge_entry(_URL))
        # I token emessi dal server misurano circa 450 caratteri (login simulato, 2026-11-29):
        # qui 512, con margine.
        jwt_like = "eyJ" + "a" * 300 + "." + "b" * 150 + "." + "c" * 57
        await store.put(
            "https://mcp.example.org/mcp",
            {
                "access_token": jwt_like,
                "refresh_token": jwt_like,
                "token_type": "Bearer",
                "expires_in": 3600,
                "scope": "openid https://www.googleapis.com/auth/userinfo.email",
            },
            collection="mcp-oauth-token",
        )
        await store.put(
            "https://mcp.example.org/mcp",
            {
                "client_id": "8f5d2c4e-0f0b-4a7e-9d63-2f1c3b5a7e90",
                "redirect_uris": ["http://localhost:51234/callback"],
                "client_name": "pynteracta bridge",
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
                "token_endpoint_auth_method": "none",
                "scope": "openid https://www.googleapis.com/auth/userinfo.email",
            },
            collection="mcp-oauth-client-info",
        )
        size = len(kc.entries[bridge_entry(_URL)].encode())
        # Rischio del piano: Gestione credenziali di Windows accetta al più 2560 byte per voce.
        assert size < _WINDOWS_MAX_ENTRY, size


class TestLogout:
    # criterio: 14-C39
    @respx.mock
    def test_logout_removes_the_entry_without_network(
        self, memory_keychain: MemoryKeychain
    ) -> None:
        network = respx.route().mock(return_value=httpx.Response(500))
        memory_keychain.set(bridge_entry(_URL), json.dumps({"x": "y"}))
        memory_keychain.set("altra-voce", "resta")
        assert logout_bridge(_URL) is True
        assert list(memory_keychain.entries) == ["altra-voce"]
        assert network.call_count == 0

    # criterio: 14-C39
    def test_logout_without_entry_reports_nothing_removed(
        self, memory_keychain: MemoryKeychain
    ) -> None:
        assert logout_bridge(_URL) is False

    # criterio: 14-C41
    def test_public_logout_has_the_same_effect(self, memory_keychain: MemoryKeychain) -> None:
        memory_keychain.set(bridge_entry(_URL), "{}")
        assert mcp_server.bridge_logout(_URL) is True
        assert memory_keychain.entries == {}


class _PlainFileBackend:
    """Un backend che conserva in chiaro su file (come ``keyrings.alt.file``)."""

    __module__ = "keyrings.alt.file"

    def get_password(self, *_args: Any) -> None:
        return None


class TestKeychainRequired:
    # criterio: 14-C37
    @pytest.mark.parametrize("backend", ["missing", "plaintext"])
    def test_bridge_refuses_to_start_without_a_system_keychain(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        backend: str,
    ) -> None:
        monkeypatch.setenv("HOME", str(tmp_path))
        if backend == "plaintext":
            monkeypatch.setattr(keyring, "get_keyring", _PlainFileBackend)
        started: list[Any] = []
        monkeypatch.setattr(
            "pynteracta.mcp_server.bridge_client._run_proxy", lambda *a, **k: started.append(a)
        )
        with pytest.raises(ConfigurationError, match="keychain"):
            mcp_server.bridge(_URL)
        assert started == []
        assert capsys.readouterr().out == ""
        assert [path for path in tmp_path.rglob("*") if path.is_file()] == []
        assert keychain.open_keychain  # il portachiavi è l'unico posto dei token


def _collections(kc: MemoryKeychain, url: str) -> set[str]:
    raw = kc.entries.get(bridge_entry(url))
    return {key.split("::")[0] for key in json.loads(raw)} if raw else set()


async def _use_bridge(
    kc: MemoryKeychain, url: str, app: Any, *, login_timeout: float = 20
) -> tuple[list[Any], Any]:
    store = KeychainTokenStore(kc, bridge_entry(url))
    factory = asgi_client_factory(app) if app is not None else None
    proxy = build_bridge_proxy(
        url, store, login_timeout=login_timeout, httpx_client_factory=factory
    )
    # Come Claude Desktop su stdio: stretta di mano ``initialize`` (era "legacy").
    async with Client(proxy, mode="legacy") as client:
        tools = await client.list_tools()
        result = await client.call_tool("get_current_identity", {})
    return tools, result


@pytest.mark.usefixtures("isolated_cache")
class TestForwarding:
    # criterio: 14-C35
    @pytest.mark.asyncio
    @respx.mock
    async def test_first_start_signs_in_and_later_starts_reuse_the_tokens(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeInteracta().install()
        kc = MemoryKeychain()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            browser = HeadlessBrowser(http, PERSON_A)
            monkeypatch.setattr(webbrowser, "open", browser)
            tools, result = await _use_bridge(kc, RESOURCE, net.app)
            assert len(browser.opened) == 1
            assert browser.opened[0].startswith(f"{PUBLIC_URL}/authorize?")
            assert "mcp-oauth-token" in _collections(kc, RESOURCE)
            assert len(tools) == 12  # noqa: PLR2004
            assert result.structured_content["user"]["id"] == USER_IDS["A"]
            _tools, again = await _use_bridge(kc, RESOURCE, net.app)
            assert len(browser.opened) == 1
            assert again.structured_content["user"]["id"] == USER_IDS["A"]

    # criterio: 14-C35
    @pytest.mark.asyncio
    @respx.mock
    async def test_rejected_renewal_opens_the_browser_again(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeInteracta().install()
        kc = MemoryKeychain()
        google = FakeGoogle()
        first = network_server(tmp_path, google=google)
        async with http_client(first.app, PUBLIC_URL) as http:
            browser = HeadlessBrowser(http, PERSON_A)
            monkeypatch.setattr(webbrowser, "open", browser)
            await _use_bridge(kc, RESOURCE, first.app)
        # Il gestore cambia la chiave del server: token e rinnovo del ponte non valgono più.
        second = network_server(tmp_path, google=google, server_key=OTHER_SERVER_KEY)
        async with http_client(second.app, PUBLIC_URL) as http:
            browser = HeadlessBrowser(http, PERSON_A)
            monkeypatch.setattr(webbrowser, "open", browser)
            _tools, result = await _use_bridge(kc, RESOURCE, second.app)
        assert len(browser.opened) == 1
        assert result.structured_content["user"]["id"] == USER_IDS["A"]


@pytest.mark.usefixtures("isolated_cache")
class TestBridgeErrors:
    # criterio: 14-C38
    @pytest.mark.asyncio
    async def test_unreachable_server(self) -> None:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        url = f"http://127.0.0.1:{port}/mcp"
        kc = MemoryKeychain()
        with pytest.raises(MCPError, match="not reachable"):
            await _use_bridge(kc, url, None)
        assert kc.entries == {}

    # criterio: 14-C38
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("outcome", "message"), [("deny", "cancelled"), ("ignore", "did not complete")]
    )
    async def test_sign_in_cancelled_or_expired(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, outcome: str, message: str
    ) -> None:
        kc = MemoryKeychain()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            monkeypatch.setattr(webbrowser, "open", HeadlessBrowser(http, PERSON_A, outcome))
            with pytest.raises(MCPError, match=message):
                await _use_bridge(kc, RESOURCE, net.app, login_timeout=1)
        # Nessun token salvato: resta al più la registrazione del client.
        assert "mcp-oauth-token" not in _collections(kc, RESOURCE)


class TestPublicBridge:
    # criterio: 14-C41
    def test_bridge_opens_the_keychain_then_starts_the_proxy(
        self, memory_keychain: MemoryKeychain, monkeypatch: pytest.MonkeyPatch, clean_logging: None
    ) -> None:
        started: list[tuple[str, Any, float]] = []
        monkeypatch.setattr(
            "pynteracta.mcp_server.bridge_client._run_proxy",
            lambda url, store, *, login_timeout: started.append((url, store, login_timeout)),
        )
        mcp_server.bridge(_URL, login_timeout=42)
        ((url, store, timeout),) = started
        assert url == _URL
        assert isinstance(store, KeychainTokenStore)
        assert timeout == 42  # noqa: PLR2004


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class TestTwoBridges:
    # criterio: 14-C36
    @respx.mock
    def test_two_bridges_started_together_sign_in_once(self, tmp_path: Path) -> None:
        FakeInteracta().install()
        respx.route(host="127.0.0.1").pass_through()
        port = _free_port()
        public_url = f"http://127.0.0.1:{port}"
        net = network_server(tmp_path / "server", public_url=public_url, port=port)
        server = http_server.make_uvicorn_server(net.app, net.settings)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        deadline = time.monotonic() + 10
        while not server.started:
            assert time.monotonic() < deadline, "uvicorn did not start"
            time.sleep(0.02)
        workdir = tmp_path / "ponti"
        workdir.mkdir()
        context = multiprocessing.get_context("spawn")
        children = [
            context.Process(target=run_child, args=(f"{public_url}/mcp", str(workdir), "A"))
            for _ in range(2)
        ]
        try:
            for child in children:
                child.start()
            for child in children:
                child.join(60)
                assert child.exitcode == 0, child.exitcode
        finally:
            server.should_exit = True
            thread.join(10)
        results = [json.loads(path.read_text()) for path in workdir.glob("result-*.json")]
        assert results == [{"user": USER_IDS["A"]}, {"user": USER_IDS["A"]}]
        assert len((workdir / "browser.log").read_text().split()) == 1
