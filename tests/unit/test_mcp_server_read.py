# SPDX-License-Identifier: Apache-2.0
"""Strumenti di lettura del server MCP (spec 11)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from api_helpers import BASE_URL, load_payload
from google_fakes import CLIENT_ID, MemoryKeychain, save_session
from mcp_helpers import (
    ATTACHMENTS,
    CATALOG_ENTRIES,
    COMMENT_TEXT,
    COMMUNITIES,
    CREATED_ISO,
    EXPIRATION_ISO,
    GOOGLE_PROFILE,
    MODIFIED_ISO,
    PERSON,
    PERSON_EMAIL,
    PERSON_NAME,
    POSTS_DATA,
    SA_KEY,
    SA_PROFILE,
    TASK_TEXT,
    TASK_TITLE,
    TASKS,
    TENANT,
    TEXT,
    TITLE,
    attachments_payload,
    body_of,
    call,
    catalog_entries_payload,
    comments_payload,
    connect,
    data_of,
    history_payload,
    mock_google_session,
    mock_identity,
    mock_sa_token,
    person_payload,
    post_list_item,
    post_summary_expected,
    task_payload,
    text_of,
)

from pynteracta import keychain
from pynteracta.config import Profile
from pynteracta.mcp_server import results
from pynteracta.mcp_server.server import (
    SERVICE_ACCOUNT_WARNING,
    ServerContext,
    service_account_writes_warning,
)

_COMMUNITIES = f"{BASE_URL}/communication/settings/communities"
_USER_ID = 1042
_COMMUNITY_ID = 10
_MEMBERS = 37
_CATALOG_ID = 55


class TestIdentity:
    # criterio: 11-C12
    # criterio: 15-C11
    # criterio: 17-C01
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
            "write_groups": [],
            "write_communities": [],
            "dry_run": False,
            "max_writes": 20,
            "writes_remaining": None,
            "warnings": [],
        }

    # criterio: 11-C11
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("writes", "warnings"),
        [
            (False, [SERVICE_ACCOUNT_WARNING]),
            (True, [SERVICE_ACCOUNT_WARNING, service_account_writes_warning(("tasks",))]),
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
        assert data["write_groups"] == (["tasks"] if writes else [])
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
    # criterio: 23-C09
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
                    "readonly": False,
                    "catalog_id": None,
                },
                {
                    "id": 1460,
                    "label": "Category",
                    "type": "ENUM",
                    "required": True,
                    "readonly": False,
                    "catalog_id": None,
                },
                {
                    "id": 1500,
                    "label": "Ufficio",
                    "type": "GENERIC_ENTITY_LIST",
                    "required": True,
                    "readonly": False,
                    "catalog_id": _CATALOG_ID,
                },
            ],
            "workflow_states": [{"id": 31, "name": "Aperto"}, {"id": 32, "name": "Chiuso"}],
            "workflow_screen_fields": [],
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

    # criterio: 20-C15
    @pytest.mark.asyncio
    @respx.mock
    async def test_get_post_definition_screen_fields(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(f"{_COMMUNITIES}/{_COMMUNITY_ID}/post-definition").mock(
            return_value=httpx.Response(200, json=load_payload("post_definition_workflow.json"))
        )
        async with connect(tmp_path) as client:
            data = data_of(
                await call(client, "get_post_definition", {"community_id": _COMMUNITY_ID})
            )
        assert data["workflow_screen_fields"] == [
            {"id": 2201, "label": "Esito", "type": "ENUM"},
            {"id": 2202, "label": "Codice di revisione", "type": "99"},
            {"id": 2203, "label": "Data di revisione", "type": "DATE"},
        ]
        assert data["community_id"] == load_payload("post_definition_workflow.json")["communityId"]
        assert data["fields"] == [
            {
                "id": 1101,
                "label": "Categoria",
                "type": "ENUM",
                "required": True,
                "readonly": False,
                "catalog_id": None,
            },
            {
                "id": 1102,
                "label": "Riferimento",
                "type": "STRING",
                "required": False,
                "readonly": False,
                "catalog_id": None,
            },
        ]
        assert data["workflow_states"] == [
            {"id": 31, "name": "Bozza"},
            {"id": 32, "name": "In revisione"},
            {"id": 33, "name": "Chiuso"},
        ]

    # criterio: 20-C16
    @pytest.mark.asyncio
    @respx.mock
    async def test_get_post_definition_without_workflow_screen_fields(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(f"{_COMMUNITIES}/{_COMMUNITY_ID}/post-definition").mock(
            return_value=httpx.Response(200, json=load_payload("post_definition.json"))
        )
        async with connect(tmp_path) as client:
            data = data_of(
                await call(client, "get_post_definition", {"community_id": _COMMUNITY_ID})
            )
            tools = {tool.name: tool for tool in await client.list_tools()}
        assert data["workflow_screen_fields"] == []
        assert data["workflow_states"] == []
        assert "screen field" in (tools["get_post_definition"].description or "")


_LIST_URL = f"{POSTS_DATA}/list/community/{_COMMUNITY_ID}"
_DEFINITION_URL = f"{COMMUNITIES}/{_COMMUNITY_ID}/post-definition"
_POST_ID = 501
_DEFAULT_PAGE = 20
_CREATED_FROM_MS = 1735686000000  # 2025-01-01T00:00:00+01:00
_CREATED_TO_MS = 1738364400000  # 2025-02-01T00:00:00+01:00


def _mock_post_list(next_token: str | None = "cursor-2") -> respx.Route:
    return respx.post(_LIST_URL).mock(
        return_value=httpx.Response(
            200, json={"items": [post_list_item(_POST_ID)], "nextPageToken": next_token}
        )
    )


@pytest.mark.usefixtures("tz_rome")
class TestSearchPosts:
    # criterio: 11-C16
    @pytest.mark.asyncio
    @respx.mock
    async def test_all_filters_in_one_request(self, tmp_path: Path) -> None:
        mock_sa_token()
        route = _mock_post_list()
        arguments = {
            "community_id": _COMMUNITY_ID,
            "text": "bilancio",
            "title": "Report",
            "created_by_user_ids": [7, 8],
            "created_from": "2025-01-01T00:00:00+01:00",
            "created_to": "2025-02-01T00:00:00+01:00",
            "modified_from": "2025-01-01T00:00:00+01:00",
            "modified_to": "2025-02-01T00:00:00+01:00",
            "workflow_status_ids": [31],
            "hashtag_ids": [11, 12],
            "followed_by_me": True,
            "mentioned": True,
            "to_manage": True,
            "to_manage_standard_tasks": True,
            "to_manage_processes": True,
            "order_by": "postTitle",
            "order_desc": False,
        }
        async with connect(tmp_path) as client:
            data = data_of(await call(client, "search_posts", arguments))

        assert route.call_count == 1
        body = body_of(route)
        assert body["pageSize"] == _DEFAULT_PAGE
        assert "pageToken" not in body
        assert body["orderBy"] == "postTitle"
        assert body["orderDesc"] is False
        filters = body["communityPostFilters"]
        assert filters["containsText"] == "bilancio"
        assert filters["title"] == "Report"
        assert filters["createdByUserIds"] == [7, 8]
        assert filters["creationTimestampFrom"] == _CREATED_FROM_MS
        assert filters["creationTimestampTo"] == _CREATED_TO_MS
        assert filters["modifiedTimestampFrom"] == _CREATED_FROM_MS
        assert filters["modifiedTimestampTo"] == _CREATED_TO_MS
        assert filters["currentWorkflowStatusIds"] == [31]
        assert filters["hashtagIds"] == [11, 12]
        assert filters["followedByMe"] is True
        assert filters["mentioned"] is True
        assert filters["toManage"] is True
        assert filters["toManageStandardTasks"] is True
        assert filters["toManageProcesses"] is True
        assert data == {"items": [post_summary_expected(_POST_ID)], "next_cursor": "cursor-2"}

    # criterio: 11-C16
    @pytest.mark.asyncio
    @respx.mock
    async def test_defaults_page_size_cursor_and_last_page(self, tmp_path: Path) -> None:
        mock_sa_token()
        route = _mock_post_list(next_token=None)
        async with connect(tmp_path) as client:
            data = data_of(
                await call(
                    client,
                    "search_posts",
                    {"community_id": _COMMUNITY_ID, "page_size": 5, "cursor": "cursor-2"},
                )
            )
        body = body_of(route)
        assert body["pageSize"] == 5  # noqa: PLR2004
        assert body["pageToken"] == "cursor-2"
        filters = body["communityPostFilters"]
        assert "toManageStandardTasks" not in filters
        assert "toManageProcesses" not in filters
        assert data["next_cursor"] is None

    # criterio: 11-C16
    @pytest.mark.asyncio
    @respx.mock
    async def test_field_filters_are_validated_then_sent(self, tmp_path: Path) -> None:
        mock_sa_token()
        definition = respx.get(_DEFINITION_URL).mock(
            return_value=httpx.Response(200, json=load_payload("post_definition.json"))
        )
        route = _mock_post_list()
        async with connect(tmp_path) as client:
            result = await call(
                client,
                "search_posts",
                {
                    "community_id": _COMMUNITY_ID,
                    "field_filters": [{"field_id": 1460, "type_id": 4, "parameters": [226]}],
                },
            )
        # Il campo 1460 è un ENUM senza valori nel fixture: l'id 226 non è tra i suoi valori.
        assert result.is_error is True
        assert text_of(result).startswith("[validation]")
        assert definition.call_count == 1
        assert route.call_count == 0

    # criterio: 11-C17
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("arguments", "expected"),
        [
            ({"page_size": 51}, "page_size"),
            ({"page_size": 0}, "page_size"),
            ({"page_size": -3}, "page_size"),
            ({"created_from": "2025-01-01T00:00:00"}, "created_from"),
            ({"modified_to": "2025-01-01"}, "modified_to"),
            ({"field_filters": [{"field_id": 9999, "type_id": 1, "parameters": [5]}]}, "9999"),
            ({"field_filters": [{"type_id": 1}]}, "field_filters"),
            ({"order_by": "notAField"}, "order_by"),
        ],
    )
    @respx.mock
    async def test_invalid_arguments_never_reach_the_search(
        self, tmp_path: Path, arguments: dict[str, Any], expected: str
    ) -> None:
        mock_sa_token()
        respx.get(_DEFINITION_URL).mock(
            return_value=httpx.Response(200, json=load_payload("post_definition.json"))
        )
        route = _mock_post_list()
        async with connect(tmp_path) as client:
            result = await call(
                client, "search_posts", {"community_id": _COMMUNITY_ID, **arguments}
            )
        assert result.is_error is True
        assert text_of(result).startswith("[validation]")
        assert expected in text_of(result)
        assert route.call_count == 0

    # criterio: 11-C17
    @pytest.mark.asyncio
    @respx.mock
    async def test_wrong_argument_type_is_a_validation_error(self, tmp_path: Path) -> None:
        route = _mock_post_list()
        async with connect(tmp_path) as client:
            result = await call(client, "search_posts", {"community_id": "Titolo-riservato"})
        assert result.is_error is True
        assert text_of(result).startswith("[validation] Invalid arguments: community_id")
        assert "Titolo-riservato" not in text_of(result)
        assert route.call_count == 0


@pytest.mark.usefixtures("tz_rome")
class TestStreamAndDetail:
    # criterio: 11-C18
    @pytest.mark.asyncio
    @respx.mock
    async def test_list_global_stream(self, tmp_path: Path) -> None:
        mock_sa_token()
        route = respx.post(f"{POSTS_DATA}/global-stream").mock(
            return_value=httpx.Response(
                200,
                json={
                    "items": [post_list_item(_POST_ID)],
                    "nextPageToken": "stream-2",
                    "nextSyncToken": "sync-1",
                },
            )
        )
        async with connect(tmp_path) as client:
            first = data_of(await call(client, "list_global_stream"))
            await call(client, "list_global_stream", {"cursor": "stream-2"})
        assert first == {"items": [post_summary_expected(_POST_ID)], "next_cursor": "stream-2"}
        assert route.call_count == 2  # noqa: PLR2004  una richiesta per chiamata
        assert "pageToken" not in route.calls[0].request.url.params
        assert route.calls[1].request.url.params["pageToken"] == "stream-2"

    # criterio: 11-C19
    # criterio: 17-C11
    @pytest.mark.asyncio
    @respx.mock
    async def test_get_post(self, tmp_path: Path) -> None:
        mock_sa_token()
        payload = {
            **post_list_item(_POST_ID),
            "draft": False,
            "hashtags": [{"id": 11, "name": "bilancio", "deleted": False}, {"id": 12, "name": "x"}],
            "customData": {
                "1460": 226,
                "1500": [
                    {
                        "id": 89,
                        "catalogId": 55,
                        "label": "Ufficio tecnico",
                        "temporaryContentViewLink": "https://cdn.example/secret-link",
                    }
                ],
                "1501": person_payload(8),
                "1502": [
                    {
                        "id": 14930,
                        "communityId": 21,
                        "customId": "SRV-190",
                        "type": 1,
                        "title": "ventogrigio",
                        "clientUid": None,
                        "currentWorkflowState": {
                            "id": 3067,
                            "name": "Attivo",
                            "metadata": {"wfDesigner_posX": "118.4", "style_color": "#3FC51E"},
                        },
                        "deleted": False,
                    }
                ],
                "1503": {
                    "id": 14931,
                    "title": "Ticket chiuso",
                    "currentWorkflowState": {
                        "id": 3068,
                        "name": "Chiuso",
                        "metadata": {"wfDesigner_posY": "79.1"},
                    },
                    "deleted": True,
                },
                "9999": "senza definizione",
            },
            "watchers": [person_payload(9)],
        }
        respx.get(f"{POSTS_DATA}/post-detail-by-id/{_POST_ID}").mock(
            return_value=httpx.Response(200, json=payload)
        )
        definition = load_payload("post_definition.json")
        definition["fieldDefinitions"] += [
            {"id": 1500, "label": "Ufficio", "type": 15},
            {"id": 1501, "label": "Referente", "type": 15},
            {"id": 1502, "label": "Server", "type": 15},
            {"id": 1503, "label": "Ticket collegato", "type": 15},
        ]
        respx.get(_DEFINITION_URL).mock(return_value=httpx.Response(200, json=definition))
        async with connect(tmp_path) as client:
            result = await call(client, "get_post", {"post_id": _POST_ID})
        assert data_of(result) == {
            "id": _POST_ID,
            "title": TITLE,
            "description": TEXT,
            "community_id": _COMMUNITY_ID,
            "author": PERSON,
            "created_at": CREATED_ISO,
            "modified_at": MODIFIED_ISO,
            "draft": False,
            "workflow_state": {"id": 31, "name": "Aperto"},
            "custom_fields": [
                {"field_id": 1460, "label": "Category", "value": 226},
                {
                    "field_id": 1500,
                    "label": "Ufficio",
                    "value": [{"id": 89, "label": "Ufficio tecnico"}],
                },
                {
                    "field_id": 1501,
                    "label": "Referente",
                    "value": {"id": 8, "name": PERSON_NAME, "email": PERSON_EMAIL},
                },
                {
                    "field_id": 1502,
                    "label": "Server",
                    "value": [
                        {
                            "id": 14930,
                            "title": "ventogrigio",
                            "custom_id": "SRV-190",
                            "state": {"id": 3067, "name": "Attivo"},
                        }
                    ],
                },
                {
                    "field_id": 1503,
                    "label": "Ticket collegato",
                    "value": {
                        "id": 14931,
                        "title": "Ticket chiuso",
                        "state": {"id": 3068, "name": "Chiuso"},
                        "deleted": True,
                    },
                },
                {"field_id": 9999, "label": None, "value": "senza definizione"},
            ],
            "hashtags": [{"id": 11, "name": "bilancio"}, {"id": 12, "name": "x"}],
            "tasks_count": 3,
            "attachments_count": 1,
            "web_url": f"{TENANT}/portal/post/{_POST_ID}",
        }
        assert "secret-link" not in text_of(result)
        assert "wfDesigner" not in text_of(result)

    # criterio: 11-C19
    @pytest.mark.asyncio
    @respx.mock
    async def test_get_post_without_custom_fields_skips_the_definition(
        self, tmp_path: Path
    ) -> None:
        mock_sa_token()
        respx.get(f"{POSTS_DATA}/post-detail-by-id/21269").mock(
            return_value=httpx.Response(200, json=load_payload("get_post_detail_response.json"))
        )
        definition = respx.get(f"{COMMUNITIES}/79/post-definition").mock(
            return_value=httpx.Response(200, json={})
        )
        async with connect(tmp_path) as client:
            data = data_of(await call(client, "get_post", {"post_id": 21269}))
        assert definition.call_count == 0
        assert data["custom_fields"] == []
        assert data["hashtags"] == []
        assert data["workflow_state"] is None
        assert data["modified_at"] is None
        assert data["author"] == {"id": 1042, "name": "Maria Rossi", "email": "m.rossi@example.it"}


_CATALOG = 55
_TASK_ID = 7001
_HISTORY_URL = f"{POSTS_DATA}/history-list/{_POST_ID}"
_COMMENTS_URL = f"{POSTS_DATA}/comments-list/{_POST_ID}"
_ATTACHMENTS_URL = ATTACHMENTS.format(post_id=_POST_ID)
_ENTRIES_URL = CATALOG_ENTRIES.format(catalog_id=_CATALOG)
_OTHER_PERSON = {"id": 8, "name": PERSON_NAME, "email": PERSON_EMAIL}


def _mock_page(url: str, payload: dict[str, Any]) -> respx.Route:
    return respx.post(url).mock(return_value=httpx.Response(200, json=payload))


@pytest.mark.usefixtures("tz_rome")
class TestPostLists:
    # criterio: 11-C20
    @pytest.mark.asyncio
    @respx.mock
    async def test_list_post_history(self, tmp_path: Path) -> None:
        mock_sa_token()
        route = _mock_page(_HISTORY_URL, history_payload())
        async with connect(tmp_path) as client:
            data = data_of(await call(client, "list_post_history", {"post_id": _POST_ID}))
        assert body_of(route)["pageSize"] == _DEFAULT_PAGE
        assert data == {
            "items": [
                {
                    "id": 1,
                    "type": "Modifica post",
                    "type_id": 2,
                    "date": CREATED_ISO,
                    "author": PERSON,
                    "target_user": None,
                    "tasks": [],
                },
                {
                    "id": 2,
                    "type": "Task creati",
                    "type_id": 30,
                    "date": MODIFIED_ISO,
                    "author": PERSON,
                    "target_user": _OTHER_PERSON,
                    "tasks": [
                        {"id": _TASK_ID, "title": TASK_TITLE},
                        {"id": 7002, "title": "Titolo-riservato-task-due"},
                    ],
                },
            ],
            "next_cursor": "cursor-2",
        }

    # criterio: 11-C21
    @pytest.mark.asyncio
    @respx.mock
    async def test_list_post_comments(self, tmp_path: Path) -> None:
        mock_sa_token()
        route = _mock_page(_COMMENTS_URL, comments_payload())
        async with connect(tmp_path) as client:
            result = await call(
                client, "list_post_comments", {"post_id": _POST_ID, "cursor": "cursor-1"}
            )
        assert body_of(route) == {"pageToken": "cursor-1", "pageSize": _DEFAULT_PAGE}
        assert data_of(result) == {
            "items": [{"id": 91, "author": PERSON, "date": CREATED_ISO, "text": COMMENT_TEXT}],
            "next_cursor": "cursor-2",
        }
        assert "secret-link" not in text_of(result)

    # criterio: 11-C22
    @pytest.mark.asyncio
    @respx.mock
    async def test_list_post_attachments_has_metadata_only(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_page(_ATTACHMENTS_URL, attachments_payload())
        async with connect(tmp_path) as client:
            result = await call(client, "list_post_attachments", {"post_id": _POST_ID})
        data = data_of(result)
        assert data == {
            "items": [
                {
                    "id": 61,
                    "name": "verbale.pdf",
                    "mime_type": "application/pdf",
                    "size": 2048,
                    "date": CREATED_ISO,
                    "author": PERSON,
                    "task_id": _TASK_ID,
                },
                {
                    "id": 62,
                    "name": "foto.png",
                    "mime_type": "image/png",
                    "size": 10,
                    "date": CREATED_ISO,
                    "author": None,
                    "task_id": None,
                },
            ],
            "next_cursor": "cursor-2",
        }
        assert "secret-link" not in text_of(result)
        assert not [key for item in data["items"] for key in item if "link" in key.lower()]

    # criterio: 11-C23
    @pytest.mark.asyncio
    @respx.mock
    async def test_list_catalog_entries(self, tmp_path: Path) -> None:
        mock_sa_token()
        route = _mock_page(_ENTRIES_URL, catalog_entries_payload())
        async with connect(tmp_path) as client:
            data = data_of(
                await call(client, "list_catalog_entries", {"catalog_id": _CATALOG, "label": "Uff"})
            )
        assert body_of(route) == {"pageSize": _DEFAULT_PAGE, "label": "Uff"}
        assert data == {
            "items": [
                {"id": 89, "label": "Ufficio tecnico", "external_id": "UT"},
                {"id": 90, "label": "Ufficio tributi", "external_id": None},
            ],
            "next_cursor": "cursor-2",
        }

    # criterio: 11-C24
    @pytest.mark.asyncio
    @respx.mock
    async def test_get_task(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(f"{TASKS}/data/task-detail-by-id/{_TASK_ID}").mock(
            return_value=httpx.Response(200, json=task_payload(_TASK_ID, _POST_ID))
        )
        async with connect(tmp_path) as client:
            data = data_of(await call(client, "get_task", {"task_id": _TASK_ID}))
        assert data == {
            "id": _TASK_ID,
            "title": TASK_TITLE,
            "description": TASK_TEXT,
            "state": 1,
            "expiration": EXPIRATION_ISO,
            "priority": 2,
            "assignee_user": PERSON,
            "assignee_group": None,
            "watchers": [_OTHER_PERSON],
            "post_id": _POST_ID,
            "post_web_url": f"{TENANT}/portal/post/{_POST_ID}",
            "occ_token": 3,
        }

    # criterio: 11-C24
    @pytest.mark.asyncio
    @respx.mock
    async def test_get_task_assigned_to_a_group(self, tmp_path: Path) -> None:
        mock_sa_token()
        payload = task_payload(_TASK_ID, _POST_ID)
        payload.update(
            assigneeUser=None,
            assigneeGroup={"id": 4, "name": "Ufficio tecnico", "email": "ut@example.org"},
            expiration=None,
            watcherUsers=None,
        )
        respx.get(f"{TASKS}/data/task-detail-by-id/{_TASK_ID}").mock(
            return_value=httpx.Response(200, json=payload)
        )
        async with connect(tmp_path) as client:
            data = data_of(await call(client, "get_task", {"task_id": _TASK_ID}))
        assert data["assignee_user"] is None
        assert data["assignee_group"] == {"id": 4, "name": "Ufficio tecnico"}
        assert data["expiration"] is None
        assert data["watchers"] == []

    # criterio: 11-C26
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("tool", "arguments", "url", "payload"),
        [
            ("search_posts", {"community_id": _COMMUNITY_ID}, _LIST_URL, None),
            ("list_post_history", {"post_id": _POST_ID}, _HISTORY_URL, history_payload()),
            ("list_post_comments", {"post_id": _POST_ID}, _COMMENTS_URL, comments_payload()),
            (
                "list_post_attachments",
                {"post_id": _POST_ID},
                _ATTACHMENTS_URL,
                attachments_payload(),
            ),
            (
                "list_catalog_entries",
                {"catalog_id": _CATALOG},
                _ENTRIES_URL,
                catalog_entries_payload(),
            ),
            ("list_global_stream", {}, f"{POSTS_DATA}/global-stream", None),
        ],
    )
    @respx.mock
    async def test_one_list_request_even_with_a_next_page(
        self,
        tmp_path: Path,
        tool: str,
        arguments: dict[str, Any],
        url: str,
        payload: dict[str, Any] | None,
    ) -> None:
        mock_sa_token()
        page = payload or {"items": [post_list_item(_POST_ID)], "nextPageToken": "cursor-2"}
        route = _mock_page(url, page)
        async with connect(tmp_path) as client:
            data = data_of(await call(client, tool, arguments))
        assert route.call_count == 1
        assert data["next_cursor"] == "cursor-2"

    # criterio: 11-C17
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("tool", "arguments", "url"),
        [
            ("list_post_history", {"post_id": _POST_ID}, _HISTORY_URL),
            ("list_post_comments", {"post_id": _POST_ID}, _COMMENTS_URL),
            ("list_post_attachments", {"post_id": _POST_ID}, _ATTACHMENTS_URL),
            ("list_catalog_entries", {"catalog_id": _CATALOG}, _ENTRIES_URL),
        ],
    )
    @pytest.mark.parametrize("page_size", [0, 51])
    @respx.mock
    async def test_page_size_out_of_range(
        self, tmp_path: Path, tool: str, arguments: dict[str, Any], url: str, page_size: int
    ) -> None:
        route = _mock_page(url, {"items": []})
        async with connect(tmp_path) as client:
            result = await call(client, tool, {**arguments, "page_size": page_size})
        assert result.is_error is True
        assert text_of(result).startswith("[validation] page_size")
        assert route.call_count == 0


class TestStdioCharacterization:
    """Comportamento su stdio che la spec 14 deve conservare (14-T01, caratterizzazione)."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("writes", [False, True])
    @respx.mock
    async def test_service_account_identity_exact(self, tmp_path: Path, writes: bool) -> None:
        mock_sa_token()
        mock_identity()
        async with connect(tmp_path, SA_PROFILE, writes=writes) as client:
            data = data_of(await call(client, "get_current_identity"))
        warnings = [SERVICE_ACCOUNT_WARNING]
        if writes:
            warnings.append(service_account_writes_warning(("tasks",)))
        assert data == {
            "user": {"id": _USER_ID, "name": PERSON_NAME, "email": PERSON_EMAIL},
            "identity_type": "service_account",
            "profile": SA_PROFILE,
            "tenant": TENANT,
            "write_groups": ["tasks"] if writes else [],
            "write_communities": [],
            "dry_run": False,
            "max_writes": 20,
            # ADR 0008 (18-C03): con i soli task il tetto ha effetto.
            "writes_remaining": 20 if writes else None,
            "warnings": warnings,
        }

    @pytest.mark.asyncio
    @respx.mock
    async def test_profile_client_is_built_once_and_reused(self, tmp_path: Path) -> None:
        # La cache del token è in memoria e per client: un client nuovo chiederebbe un token nuovo.
        token = mock_sa_token()
        mock_identity()
        async with connect(tmp_path, SA_PROFILE) as client:
            data_of(await call(client, "get_current_identity"))
            data_of(await call(client, "get_current_identity"))
        assert token.call_count == 1

    @pytest.mark.asyncio
    @respx.mock
    async def test_failed_client_build_is_retried_on_next_call(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Senza portachiavi la costruzione del client fallisce; con il portachiavi la chiamata
        # successiva riprova e riesce.
        mock_identity()
        async with connect(tmp_path, GOOGLE_PROFILE) as client:
            first = await call(client, "get_current_identity")
            kc = MemoryKeychain()
            monkeypatch.setattr(keychain, "open_keychain", lambda: kc)
            mock_google_session(kc)
            second = await call(client, "get_current_identity")
        assert first.is_error is True
        assert text_of(first).startswith("[configuration]")
        assert data_of(second)["identity_type"] == "google_oauth2"

    @pytest.mark.parametrize(
        ("profile", "opens_keychain"),
        [
            (Profile(base_url=TENANT, service_account_key=SA_KEY), False),
            (
                Profile(
                    base_url=TENANT, auth_method="google_oauth2", google_oauth2_token="statico"
                ),
                False,
            ),
            (
                Profile(base_url=TENANT, auth_method="google_oauth2", google_client_id=CLIENT_ID),
                True,
            ),
        ],
        ids=["service_account", "google_static_token", "google_session"],
    )
    def test_keychain_opened_only_for_google_session(
        self, monkeypatch: pytest.MonkeyPatch, profile: Profile, opens_keychain: bool
    ) -> None:
        # Il client si costruisce senza rete; con la sessione Google legge anche la sessione
        # salvata, quindi conta solo se il portachiavi viene aperto o no.
        kc = MemoryKeychain()
        save_session(kc, "p")
        opened: list[bool] = []

        def open_keychain() -> MemoryKeychain:
            opened.append(True)
            return kc

        monkeypatch.setattr(keychain, "open_keychain", open_keychain)
        context = ServerContext(
            profile=profile, profile_name="p", enable_task_writes=False, warnings=()
        )
        assert context.get_client() is context.get_client()
        assert bool(opened) is opens_keychain


class TestPostCapabilities:
    # criterio: 15-C29
    @pytest.mark.asyncio
    @respx.mock
    async def test_capabilities(self, tmp_path: Path) -> None:
        mock_sa_token()
        route = respx.get(f"{POSTS_DATA}/post-capabilities/501").mock(
            return_value=httpx.Response(
                200, json=load_payload("get_post_capabilities_response.json")
            )
        )
        async with connect(tmp_path) as client:
            data = data_of(await call(client, "get_post_capabilities", {"post_id": 501}))
        assert route.call_count == 1
        assert data == {
            "post_id": 501,
            "can_modify": False,
            "can_add_comment": True,
            "can_edit_workflow_screen_data": False,
            "workflow_operations": [
                {
                    "id": 12,
                    "name": "Approva",
                    "to_state": {"id": 33, "name": "Approvato"},
                    "has_screen": False,
                },
                {
                    "id": 13,
                    "name": "Rifiuta",
                    "to_state": {"id": 31, "name": "Bozza"},
                    "has_screen": False,
                },
            ],
        }

    # criterio: 15-C29
    @pytest.mark.asyncio
    @respx.mock
    async def test_capabilities_without_transitions(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(f"{POSTS_DATA}/post-capabilities/501").mock(
            return_value=httpx.Response(
                200,
                json={
                    "canModify": True,
                    "workflowPermittedOperations": [
                        {"id": 4, "name": "Chiudi", "toState": None, "screen": {"id": 9}}
                    ],
                },
            )
        )
        async with connect(tmp_path) as client:
            data = data_of(await call(client, "get_post_capabilities", {"post_id": 501}))
        assert data == {
            "post_id": 501,
            "can_modify": True,
            "can_add_comment": None,
            "can_edit_workflow_screen_data": None,
            "workflow_operations": [
                {"id": 4, "name": "Chiudi", "to_state": None, "has_screen": True}
            ],
        }

    # criterio: 21-C07
    # criterio: 21-C10
    @pytest.mark.asyncio
    @respx.mock
    async def test_capabilities_edge_states(self, tmp_path: Path) -> None:
        # Stati vuoti o mancanti e screen nullo come prima (21-T01); l'elemento non oggetto è
        # saltato (21-C10).
        mock_sa_token()
        respx.get(f"{POSTS_DATA}/post-capabilities/501").mock(
            return_value=httpx.Response(
                200,
                json={
                    "workflowPermittedOperations": [
                        {"id": 1, "name": "Vuoto", "toState": {}, "screen": None},
                        {"id": 2, "name": "Senza stato"},
                        None,
                        {"id": 3, "name": "Pieno", "toState": {"externalId": "x"}},
                    ],
                },
            )
        )
        async with connect(tmp_path) as client:
            data = data_of(await call(client, "get_post_capabilities", {"post_id": 501}))
        assert data["workflow_operations"] == [
            {"id": 1, "name": "Vuoto", "to_state": None, "has_screen": False},
            {"id": 2, "name": "Senza stato", "to_state": None, "has_screen": False},
            {
                "id": 3,
                "name": "Pieno",
                "to_state": {"id": None, "name": None},
                "has_screen": False,
            },
        ]


class TestPersonName:
    """Il nome di una persona viene da nome e cognome, mai dalla caption se ci sono."""

    # criterio: 17-C01
    def test_first_and_last_name_win_over_caption(self) -> None:
        user = {
            "id": 3872,
            "firstName": "Simone",
            "lastName": "Dalla",
            "caption": "Servizio Informativo Associato",
            "contactEmail": PERSON_EMAIL,
        }
        assert results.person(user) == {"id": 3872, "name": "Simone Dalla", "email": PERSON_EMAIL}

    # criterio: 17-C02
    def test_caption_only_when_name_is_missing(self) -> None:
        assert results.person({"id": 1042, "caption": "Maria Rossi"}) == {
            "id": 1042,
            "name": "Maria Rossi",
            "email": None,
        }

    # criterio: 17-C02
    def test_no_name_at_all(self) -> None:
        assert results.person({"id": 5}) == {"id": 5, "name": None, "email": None}


class TestCustomValue:
    """Riduzione dei valori dei campi custom che non sono persone, voci o post collegati."""

    # criterio: 17-C11
    def test_object_with_title_but_no_post_fields_is_reduced_as_before(self) -> None:
        value = {
            "id": 7,
            "title": "Voce senza post",
            "webLink": "https://example.test/7",
            "extra": {"note": "resta", "selfLink": "https://example.test/x"},
        }
        assert results.custom_fields({"1601": value}, None) == [
            {
                "field_id": 1601,
                "label": None,
                "value": {"id": 7, "title": "Voce senza post", "extra": {"note": "resta"}},
            }
        ]
