# SPDX-License-Identifier: Apache-2.0
"""Stato su disco del server MCP di rete: registrazioni dei client e pulizia (spec 18)."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp_http_helpers import (
    PUBLIC_URL,
    RESOURCE,
    _pkce,
    authorize,
    http_client,
    network_server,
    register,
    registration_files,
)

_FOUND = 302
_CREATED = 201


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
