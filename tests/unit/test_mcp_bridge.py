# SPDX-License-Identifier: Apache-2.0
"""Ponte stdio verso il server MCP di rete (spec 14)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import keyring
import pytest
import respx
from google_fakes import MemoryKeychain

from pynteracta import keychain, mcp_server
from pynteracta.exceptions import ConfigurationError
from pynteracta.mcp_server.bridge_client import KeychainTokenStore, bridge_entry, logout_bridge

_URL = "https://mcp.example.org/mcp"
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
