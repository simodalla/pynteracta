# SPDX-License-Identifier: Apache-2.0
"""Strumenti di lettura del server MCP (spec 11)."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import respx
from api_helpers import BASE_URL, load_payload
from google_fakes import MemoryKeychain
from mcp_helpers import (
    GOOGLE_PROFILE,
    PERSON_EMAIL,
    PERSON_NAME,
    SA_PROFILE,
    TENANT,
    call,
    connect,
    data_of,
    mock_google_session,
    mock_identity,
    mock_sa_token,
)

from pynteracta.mcp_server.server import (
    SERVICE_ACCOUNT_WARNING,
    SERVICE_ACCOUNT_WRITES_WARNING,
)

_COMMUNITIES = f"{BASE_URL}/communication/settings/communities"
_USER_ID = 1042
_COMMUNITY_ID = 10
_MEMBERS = 37
_CATALOG_ID = 55


class TestIdentity:
    # criterio: 11-C12
    @pytest.mark.asyncio
    @respx.mock
    async def test_personal_identity(self, tmp_path: Path, memory_keychain: MemoryKeychain) -> None:
        mock_google_session(memory_keychain)
        mock_identity()
        async with connect(tmp_path, GOOGLE_PROFILE) as client:
            data = data_of(await call(client, "get_current_identity"))
        assert data == {
            "user": {"id": _USER_ID, "name": PERSON_NAME, "email": PERSON_EMAIL},
            "identity_type": "google_oauth2",
            "profile": GOOGLE_PROFILE,
            "tenant": TENANT,
            "task_writes_enabled": False,
            "warnings": [],
        }

    # criterio: 11-C11
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("writes", "warnings"),
        [
            (False, [SERVICE_ACCOUNT_WARNING]),
            (True, [SERVICE_ACCOUNT_WARNING, SERVICE_ACCOUNT_WRITES_WARNING]),
        ],
    )
    @respx.mock
    async def test_service_account_identity_carries_warnings(
        self, tmp_path: Path, writes: bool, warnings: list[str]
    ) -> None:
        mock_sa_token()
        mock_identity()
        async with connect(tmp_path, SA_PROFILE, writes=writes) as client:
            data = data_of(await call(client, "get_current_identity"))
        assert data["identity_type"] == "service_account"
        assert data["profile"] == SA_PROFILE
        assert data["task_writes_enabled"] is writes
        assert data["warnings"] == warnings


class TestCommunities:
    # criterio: 11-C13
    @pytest.mark.asyncio
    @respx.mock
    async def test_list_uses_view_post_capability(self, tmp_path: Path) -> None:
        mock_sa_token()
        view_post = respx.get(f"{_COMMUNITIES}/view-post").mock(
            return_value=httpx.Response(200, json=load_payload("communities_list.json"))
        )
        settings = respx.get(_COMMUNITIES).mock(
            return_value=httpx.Response(200, json={"communities": []})
        )
        async with connect(tmp_path) as client:
            data = data_of(await call(client, "list_communities"))
        assert view_post.call_count == 1
        assert settings.call_count == 0
        assert data == {
            "items": [
                {"id": 10, "name": "Engineering", "web_url": f"{TENANT}/portal/community/10"},
                {"id": 20, "name": "Marketing", "web_url": f"{TENANT}/portal/community/20"},
            ]
        }

    # criterio: 11-C14
    @pytest.mark.asyncio
    @respx.mock
    async def test_get_community(self, tmp_path: Path) -> None:
        mock_sa_token()
        payload = load_payload("community_details.json")
        payload["community"]["membersCount"] = _MEMBERS
        payload["community"]["coverImageTemporaryContentViewLink"] = "https://cdn.example/x"
        respx.get(f"{_COMMUNITIES}/{_COMMUNITY_ID}/details").mock(
            return_value=httpx.Response(200, json=payload)
        )
        async with connect(tmp_path) as client:
            data = data_of(await call(client, "get_community", {"community_id": _COMMUNITY_ID}))
        assert data == {
            "id": _COMMUNITY_ID,
            "name": "Engineering",
            "description": "Engineering team community.",
            "members_count": _MEMBERS,
            "web_url": f"{TENANT}/portal/community/{_COMMUNITY_ID}",
        }

    # criterio: 11-C15
    @pytest.mark.asyncio
    @respx.mock
    async def test_get_post_definition(self, tmp_path: Path) -> None:
        mock_sa_token()
        payload = load_payload("post_definition.json")
        payload["fieldDefinitions"].append(
            {
                "id": 1500,
                "label": "Ufficio",
                "type": 15,
                "required": True,
                "metadata": {"catalog_id": str(_CATALOG_ID)},
            }
        )
        payload["workflowDefinition"] = {
            "id": 3,
            "title": "Iter",
            "states": [
                {"id": 31, "name": "Aperto", "initState": True},
                {"id": 32, "name": "Chiuso", "terminal": True},
            ],
        }
        respx.get(f"{_COMMUNITIES}/{_COMMUNITY_ID}/post-definition").mock(
            return_value=httpx.Response(200, json=payload)
        )
        async with connect(tmp_path) as client:
            data = data_of(
                await call(client, "get_post_definition", {"community_id": _COMMUNITY_ID})
            )
        assert data == {
            "community_id": _COMMUNITY_ID,
            "fields": [
                {
                    "id": 1459,
                    "label": "Rate the experience",
                    "type": "FEEDBACK",
                    "required": False,
                    "catalog_id": None,
                },
                {
                    "id": 1460,
                    "label": "Category",
                    "type": "ENUM",
                    "required": True,
                    "catalog_id": None,
                },
                {
                    "id": 1500,
                    "label": "Ufficio",
                    "type": "GENERIC_ENTITY_LIST",
                    "required": True,
                    "catalog_id": _CATALOG_ID,
                },
            ],
            "workflow_states": [{"id": 31, "name": "Aperto"}, {"id": 32, "name": "Chiuso"}],
        }

    @pytest.mark.asyncio
    @respx.mock
    async def test_get_post_definition_without_workflow(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(f"{_COMMUNITIES}/{_COMMUNITY_ID}/post-definition").mock(
            return_value=httpx.Response(200, json=load_payload("post_definition.json"))
        )
        async with connect(tmp_path) as client:
            data = data_of(
                await call(client, "get_post_definition", {"community_id": _COMMUNITY_ID})
            )
        assert data["workflow_states"] == []
