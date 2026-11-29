# SPDX-License-Identifier: Apache-2.0
"""Log del server MCP di rete: chiavi derivate, identificativo opaco, accesso (spec 14)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import httpx
import pytest
import respx
from cryptography.fernet import Fernet
from mcp_http_helpers import PUBLIC_URL, http_client, network_server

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
