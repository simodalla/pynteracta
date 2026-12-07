# SPDX-License-Identifier: Apache-2.0
"""Ponte stdio verso il server MCP di rete (spec 14)."""

from __future__ import annotations

import asyncio
import json
import multiprocessing
import socket
import threading
import time
import webbrowser
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import keyring
import pytest
import respx
import structlog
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
    forget_registrations,
    http_client,
    network_server,
    registration_files,
    shift_state_clock,
)

from pynteracta import keychain, mcp_server
from pynteracta.exceptions import ConfigurationError
from pynteracta.mcp_server import http_server
from pynteracta.mcp_server.bridge_client import (
    KeychainTokenStore,
    bridge_entry,
    build_bridge_proxy,
    load_bridge_data,
    lock_path,
    logout_bridge,
)

_URL = "https://mcp.example.org/mcp"


@pytest.fixture
def isolated_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """La cartella cache utente (file di lock del ponte) dentro ``tmp_path``."""
    cache = tmp_path / "cache"
    monkeypatch.setattr("platformdirs.user_cache_dir", lambda *_a, **_k: str(cache))
    return cache


# Gestione credenziali di Windows: 2560 byte per voce, cioè 1280 caratteri in UTF-16
# (verificato sul campo il 2026-12-01: 1200 caratteri scritti, 1300 rifiutati).
_WINDOWS_MAX_CHARS = 1280


def _bridge_entries(kc: MemoryKeychain, url: str) -> dict[str, str]:
    """Le voci del ponte per ``url``: l'indice e le sue parti."""
    entry = bridge_entry(url)
    return {
        name: value
        for name, value in kc.entries.items()
        if name == entry or name.startswith(f"{entry}#")
    }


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
    async def test_collections_share_the_entries_of_the_url(self) -> None:
        kc = MemoryKeychain()
        store = KeychainTokenStore(kc, bridge_entry(_URL))
        await store.put("server", {"access_token": "a"}, collection="mcp-oauth-token")
        await store.put("server", {"client_id": "c"}, collection="mcp-oauth-client-info")
        assert kc.entries == _bridge_entries(kc, _URL)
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

    # criterio: 14-C35
    @pytest.mark.asyncio
    async def test_large_values_are_split_within_the_windows_limit(self) -> None:
        kc = MemoryKeychain(max_chars=_WINDOWS_MAX_CHARS)
        store = KeychainTokenStore(kc, bridge_entry(_URL))
        token = {"access_token": "eyJ" + "a" * 3000, "refresh_token": "eyJ" + "b" * 3000}
        await store.put("server", token, collection="mcp-oauth-token")
        entries = _bridge_entries(kc, _URL)
        assert len(entries) > 2  # noqa: PLR2004
        assert all(len(value) <= _WINDOWS_MAX_CHARS for value in entries.values())
        again = KeychainTokenStore(kc, bridge_entry(_URL))
        assert await again.get("server", collection="mcp-oauth-token") == token


class TestLogout:
    # criterio: 14-C39
    @pytest.mark.asyncio
    async def test_logout_removes_the_index_and_every_part(
        self, memory_keychain: MemoryKeychain
    ) -> None:
        store = KeychainTokenStore(memory_keychain, bridge_entry(_URL))
        await store.put("server", {"access_token": "x" * 3000}, collection="mcp-oauth-token")
        memory_keychain.set("altra-voce", "resta")
        assert len(_bridge_entries(memory_keychain, _URL)) > 1
        assert logout_bridge(_URL) is True
        assert list(memory_keychain.entries) == ["altra-voce"]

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
    return {key.split("::")[0] for key in load_bridge_data(kc, bridge_entry(url))}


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
            assert len(tools) == 13  # noqa: PLR2004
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


async def _split_store(kc: MemoryKeychain) -> KeychainTokenStore:
    """Un archivio con un valore grande, che occupa più parti."""
    store = KeychainTokenStore(kc, bridge_entry(_URL))
    await store.put("server", {"access_token": "x" * 2500}, collection="mcp-oauth-token")
    return store


class TestWindowsLimit:
    """Voci entro il limite di Gestione credenziali di Windows (task 14-T22)."""

    # criterio: 14-C35
    @pytest.mark.asyncio
    @respx.mock
    @pytest.mark.usefixtures("isolated_cache")
    async def test_login_is_kept_across_starts_within_the_windows_limit(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeInteracta().install()
        kc = MemoryKeychain(max_chars=_WINDOWS_MAX_CHARS)
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            browser = HeadlessBrowser(http, PERSON_A)
            monkeypatch.setattr(webbrowser, "open", browser)
            await _use_bridge(kc, RESOURCE, net.app)
            _tools, again = await _use_bridge(kc, RESOURCE, net.app)
        assert len(browser.opened) == 1
        assert again.structured_content["user"]["id"] == USER_IDS["A"]
        assert "mcp-oauth-token" in _collections(kc, RESOURCE)
        entries = _bridge_entries(kc, RESOURCE)
        assert all(len(value) <= _WINDOWS_MAX_CHARS for value in entries.values())

    # criterio: 14-C35
    @pytest.mark.asyncio
    async def test_previous_single_entry_format_is_still_read(self) -> None:
        source = MemoryKeychain()
        await KeychainTokenStore(source, "sorgente").put(
            "server", {"client_id": "c"}, collection="mcp-oauth-client-info"
        )
        kc = MemoryKeychain()
        kc.set(bridge_entry(_URL), json.dumps(load_bridge_data(source, "sorgente")))
        store = KeychainTokenStore(kc, bridge_entry(_URL))
        assert await store.get("server", collection="mcp-oauth-client-info") == {"client_id": "c"}

    # criterio: 14-C35
    @pytest.mark.asyncio
    @pytest.mark.parametrize("damage", ["missing", "altered"])
    async def test_damaged_part_reads_as_no_saved_sign_in(self, damage: str) -> None:
        kc = MemoryKeychain()
        await _split_store(kc)
        part = f"{bridge_entry(_URL)}#2"
        assert part in kc.entries
        if damage == "missing":
            kc.delete(part)
        else:
            kc.set(part, "y" * len(kc.entries[part]))
        store = KeychainTokenStore(kc, bridge_entry(_URL))
        assert await store.get("server", collection="mcp-oauth-token") is None

    # criterio: 14-C35
    @pytest.mark.asyncio
    async def test_shorter_write_removes_the_extra_parts(self) -> None:
        kc = MemoryKeychain()
        store = await _split_store(kc)
        await store.put("server", {"client_id": "c"}, collection="mcp-oauth-client-info")
        await store.delete("server", collection="mcp-oauth-token")
        assert sorted(_bridge_entries(kc, _URL)) == [bridge_entry(_URL), f"{bridge_entry(_URL)}#1"]

    # criterio: 14-C35
    @pytest.mark.asyncio
    @respx.mock
    @pytest.mark.usefixtures("isolated_cache", "fresh_loggers")
    async def test_rejected_write_warns_and_the_bridge_keeps_working(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeInteracta().install()
        kc = MemoryKeychain(max_chars=10)
        net = network_server(tmp_path)
        with structlog.testing.capture_logs() as logs:
            async with http_client(net.app, PUBLIC_URL) as http:
                browser = HeadlessBrowser(http, PERSON_A)
                monkeypatch.setattr(webbrowser, "open", browser)
                _tools, result = await _use_bridge(kc, RESOURCE, net.app)
        assert result.structured_content["user"]["id"] == USER_IDS["A"]
        assert kc.entries == {}
        warnings = [log for log in logs if log["event"] == "mcp.bridge_keychain_write_failed"]
        assert warnings
        assert all(log["log_level"] == "warning" for log in warnings)
        assert "eyJ" not in repr(warnings)
        assert "client_id" not in repr(warnings)


def _live_bridge(kc: MemoryKeychain, url: str, app: Any) -> Any:
    """Un ponte che resta in vita tra le chiamate: il suo ``OAuth`` tiene i token in memoria,
    come un processo del ponte avviato da Claude Desktop."""
    store = KeychainTokenStore(kc, bridge_entry(url))
    return build_bridge_proxy(
        url, store, login_timeout=20, httpx_client_factory=asgi_client_factory(app)
    )


async def _call(proxy: Any) -> Any:
    async with Client(proxy, mode="legacy") as client:
        return await client.call_tool("get_current_identity", {})


# Durata dei token nei test dei ponti vivi, e attesa perché scadano.
_SHORT_LIFE = 3
_UNTIL_EXPIRED = _SHORT_LIFE + 0.3


@pytest.mark.usefixtures("isolated_cache")
class TestLiveBridges:
    """Più ponti vivi e rinnovo dei token (task 14-T25)."""

    # criterio: 14-C45
    @pytest.mark.asyncio
    @respx.mock
    async def test_second_live_bridge_uses_the_tokens_renewed_by_the_first(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeInteracta().install()
        kc = MemoryKeychain()
        google = FakeGoogle(token_expires_in=_SHORT_LIFE)
        net = network_server(tmp_path, google=google)
        async with http_client(net.app, PUBLIC_URL) as http:
            browser = HeadlessBrowser(http, PERSON_A)
            monkeypatch.setattr(webbrowser, "open", browser)
            first = _live_bridge(kc, RESOURCE, net.app)
            second = _live_bridge(kc, RESOURCE, net.app)
            await _call(first)
            await _call(second)
            assert len(browser.opened) == 1
            await asyncio.sleep(_UNTIL_EXPIRED)
            before = google.refreshes()
            # Il primo rinnova: il server consuma il refresh token che anche il secondo ha
            # in memoria.
            one = await _call(first)
            two = await _call(second)
        assert google.refreshes() > before
        assert len(browser.opened) == 1
        assert one.structured_content["user"]["id"] == USER_IDS["A"]
        assert two.structured_content["user"]["id"] == USER_IDS["A"]

    # criterio: 14-C47
    @pytest.mark.asyncio
    @respx.mock
    async def test_failed_renewal_on_the_server_keeps_the_tokens_and_the_browser_closed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeInteracta().install()
        kc = MemoryKeychain()
        google = FakeGoogle(token_expires_in=_SHORT_LIFE)
        net = network_server(tmp_path, google=google)
        async with http_client(net.app, PUBLIC_URL) as http:
            browser = HeadlessBrowser(http, PERSON_A)
            monkeypatch.setattr(webbrowser, "open", browser)
            bridge = _live_bridge(kc, RESOURCE, net.app)
            await _call(bridge)
            await asyncio.sleep(_UNTIL_EXPIRED)
            google.refresh_failure = "timeout"
            with pytest.raises(MCPError, match="cannot renew the sign-in"):
                await _call(bridge)
            assert len(browser.opened) == 1
            assert "mcp-oauth-token" in _collections(kc, RESOURCE)
            google.refresh_failure = None
            result = await _call(bridge)
        assert len(browser.opened) == 1
        assert result.structured_content["user"]["id"] == USER_IDS["A"]


@pytest.mark.usefixtures("isolated_cache")
class TestRegistrationGone:
    """Il ponte con una registrazione che il server non ha più (caratterizzazione, 18-T01)."""

    @pytest.mark.asyncio
    @respx.mock
    async def test_bridge_registers_and_signs_in_again(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeInteracta().install()
        kc = MemoryKeychain()
        google = FakeGoogle(token_expires_in=_SHORT_LIFE)
        net = network_server(tmp_path, google=google)
        async with http_client(net.app, PUBLIC_URL) as http:
            browser = HeadlessBrowser(http, PERSON_A)
            monkeypatch.setattr(webbrowser, "open", browser)
            await _use_bridge(kc, RESOURCE, net.app)
            assert len(browser.opened) == 1
            # Il token del ponte scade e il server non ha più la sua registrazione.
            await asyncio.sleep(_UNTIL_EXPIRED)
            assert forget_registrations(net.settings.state_dir) == 1
            _tools, result = await _use_bridge(kc, RESOURCE, net.app)
        assert len(browser.opened) == 2  # noqa: PLR2004
        assert result.structured_content["user"]["id"] == USER_IDS["A"]


class TestRegistrationExpired:
    # criterio: 18-C22
    @pytest.mark.asyncio
    @respx.mock
    async def test_bridge_registers_and_signs_in_again(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeInteracta().install()
        kc = MemoryKeychain()
        google = FakeGoogle(token_expires_in=_SHORT_LIFE)
        net = network_server(tmp_path, google=google, client_registration_ttl=600)
        async with http_client(net.app, PUBLIC_URL) as http:
            browser = HeadlessBrowser(http, PERSON_A)
            monkeypatch.setattr(webbrowser, "open", browser)
            await _use_bridge(kc, RESOURCE, net.app)
            assert len(browser.opened) == 1
            before = registration_files(net.settings.state_dir)
            # Il token del ponte scade e la registrazione supera la sua durata.
            await asyncio.sleep(_UNTIL_EXPIRED)
            shift_state_clock(monkeypatch, 601)
            _tools, result = await _use_bridge(kc, RESOURCE, net.app)
            after = registration_files(net.settings.state_dir)
        assert len(browser.opened) == 2  # noqa: PLR2004
        assert result.is_error is False
        assert result.structured_content["user"]["id"] == USER_IDS["A"]
        # Una registrazione nuova, non quella scaduta.
        assert set(after) - set(before)


class TestLockHeldElsewhere:
    # criterio: 14-C51
    @pytest.mark.asyncio
    @respx.mock
    @pytest.mark.usefixtures("isolated_cache")
    async def test_lock_held_by_another_bridge_gives_a_readable_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from filelock import FileLock  # noqa: PLC0415

        FakeInteracta().install()
        kc = MemoryKeychain()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            browser = HeadlessBrowser(http, PERSON_A)
            monkeypatch.setattr(webbrowser, "open", browser)
            await _use_bridge(kc, RESOURCE, net.app)
            store = KeychainTokenStore(kc, bridge_entry(RESOURCE))
            proxy = build_bridge_proxy(
                RESOURCE,
                store,
                login_timeout=0.3,
                httpx_client_factory=asgi_client_factory(net.app),
            )
            # Un altro oggetto sullo stesso file: per il lock è come un altro processo.
            other = FileLock(lock_path(RESOURCE), thread_local=False)
            async with Client(proxy, mode="legacy") as client:
                other.acquire()
                try:
                    with pytest.raises(MCPError, match="Another MCP bridge is still signing in"):
                        await client.list_tools()
                finally:
                    other.release()
        assert len(browser.opened) == 1


class TestGoogleUnavailable:
    # criterio: 14-C43
    @pytest.mark.asyncio
    @respx.mock
    @pytest.mark.usefixtures("isolated_cache")
    async def test_bridge_reports_503_without_opening_the_browser(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from fastmcp.utilities import token_cache  # noqa: PLC0415

        FakeInteracta().install()
        kc = MemoryKeychain()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            browser = HeadlessBrowser(http, PERSON_A)
            monkeypatch.setattr(webbrowser, "open", browser)
            await _use_bridge(kc, RESOURCE, net.app)
            real = time.time
            clock = SimpleNamespace(time=lambda: real() + 301, monotonic=time.monotonic)
            monkeypatch.setattr(token_cache, "time", clock)
            net.google.verify_failure = "timeout"
            with pytest.raises(MCPError, match="cannot verify the sign-in with Google"):
                await _use_bridge(kc, RESOURCE, net.app)
        assert len(browser.opened) == 1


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
