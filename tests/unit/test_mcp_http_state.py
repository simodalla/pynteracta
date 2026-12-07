# SPDX-License-Identifier: Apache-2.0
"""Stato su disco del server MCP di rete: registrazioni dei client e pulizia (spec 18)."""

from __future__ import annotations

from pathlib import Path

import pytest
import respx
from mcp_http_helpers import (
    PERSON_A,
    PUBLIC_URL,
    RESOURCE,
    FakeInteracta,
    _pkce,
    authorize,
    http_client,
    login,
    network_server,
    refresh,
    register,
    registration_files,
    shift_state_clock,
)

_FOUND = 302
_CREATED = 201
_OK = 200
_DAY = 24 * 3600
_UNKNOWN_CLIENT = "client-mai-registrato"


async def _registered_client(tmp_path: Path) -> str:
    net = network_server(tmp_path)
    async with http_client(net.app, PUBLIC_URL) as http:
        response = await register(http)
    assert response.status_code == _CREATED, response.text
    return response.json()["client_id"]


class TestRegistrationsOnDisk:
    """Caratterizzazione (18-T01): una registrazione sopravvive a un riavvio del server."""

    @pytest.mark.asyncio
    async def test_registration_is_read_again_after_a_restart(self, tmp_path: Path) -> None:
        client_id = await _registered_client(tmp_path)
        restarted = network_server(tmp_path)
        assert len(registration_files(restarted.settings.state_dir)) == 1
        async with http_client(restarted.app, PUBLIC_URL) as http:
            response = await authorize(http, client_id, _pkce()[1], RESOURCE)
        assert response.status_code == _FOUND, response.text


class TestRegistrationExpiry:
    # criterio: 18-C15
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("overrides", "lifetime"),
        [({}, 30 * _DAY), ({"client_registration_ttl": 600}, 600)],
        ids=["predefinita", "impostata"],
    )
    async def test_registration_without_tokens_expires(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        overrides: dict[str, int],
        lifetime: int,
    ) -> None:
        net = network_server(tmp_path, **overrides)
        async with http_client(net.app, PUBLIC_URL) as http:
            client_id = (await register(http)).json()["client_id"]
            shift_state_clock(monkeypatch, lifetime - 60)
            still_valid = await authorize(http, client_id, _pkce()[1], RESOURCE)
            shift_state_clock(monkeypatch, lifetime + 60)
            expired = await authorize(http, client_id, _pkce()[1], RESOURCE)
            unknown = await authorize(http, _UNKNOWN_CLIENT, _pkce()[1], RESOURCE)
        assert still_valid.status_code == _FOUND, still_valid.text
        assert expired.status_code == unknown.status_code != _FOUND
        assert expired.text.replace(client_id, _UNKNOWN_CLIENT) == unknown.text

    # criterio: 18-C16
    @pytest.mark.asyncio
    @pytest.mark.parametrize("renewal", ["scambio", "rinnovo"])
    @respx.mock
    async def test_tokens_obtained_postpone_the_expiry(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, renewal: str
    ) -> None:
        FakeInteracta().install()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            first = await login(http, PERSON_A, resource=RESOURCE)
            shift_state_clock(monkeypatch, 29 * _DAY)
            if renewal == "scambio":
                await login(http, PERSON_A, resource=RESOURCE, client_id=first.client_id)
            else:
                renewed = await refresh(http, first.client_id, first.tokens["refresh_token"])
                assert renewed.status_code == _OK, renewed.text
            shift_state_clock(monkeypatch, 40 * _DAY)
            response = await authorize(http, first.client_id, _pkce()[1], RESOURCE)
        assert response.status_code == _FOUND, response.text

    # criterio: 18-C16
    @pytest.mark.asyncio
    @respx.mock
    async def test_without_new_tokens_the_expiry_stays(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeInteracta().install()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            first = await login(http, PERSON_A, resource=RESOURCE)
            shift_state_clock(monkeypatch, 40 * _DAY)
            response = await authorize(http, first.client_id, _pkce()[1], RESOURCE)
        assert response.status_code != _FOUND
