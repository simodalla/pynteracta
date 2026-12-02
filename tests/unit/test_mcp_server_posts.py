# SPDX-License-Identifier: Apache-2.0
"""Strumenti dei gruppi ``comments``, ``posts`` e ``workflow`` del server MCP (spec 15)."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from api_helpers import BASE_URL, load_payload
from fastmcp import Client
from mcp_helpers import (
    CATALOG_ENTRIES,
    COMMUNITIES,
    POSTS_DATA,
    SA_PROFILE,
    TASKS,
    TENANT,
    body_of,
    call,
    data_of,
    mock_identity,
    mock_sa_token,
    post_list_item,
    post_summary_expected,
    text_of,
    write_config,
)

from pynteracta import mcp_server

_POST_ID = 501
_ALLOWED = 12
_OTHER = 34
_MANAGE = f"{BASE_URL}/communication/posts/manage"
_POST_URL = f"{POSTS_DATA}/post-detail-by-id/{_POST_ID}"
_COMMENT_URL = f"{_MANAGE}/create-comment/{_POST_ID}"
_POST_LINK = f"{TENANT}/portal/post/{_POST_ID}"
_SECRET_TEXT = "Testo-riservato-commento"

_FAILURES = [
    httpx.ReadTimeout("timed out"),
    httpx.ReadError("connection reset"),
    httpx.Response(500, json={}),
    httpx.Response(200, text="<html>non è JSON</html>"),
]
_FAILURE_IDS = ["timeout", "rete", "500", "non-json"]


@asynccontextmanager
async def _connect(
    tmp_path: Path, groups: str = "comments", **kwargs: Any
) -> AsyncIterator[Client[Any]]:
    kwargs.setdefault("write_communities", [str(_ALLOWED)])
    server = mcp_server.build_server(
        SA_PROFILE, config_file=write_config(tmp_path), enable_writes=[groups], **kwargs
    )
    async with Client(server) as client:
        yield client


def _mock_post(community_id: int = _ALLOWED) -> respx.Route:
    return respx.get(_POST_URL).mock(
        return_value=httpx.Response(200, json=post_list_item(_POST_ID, community_id))
    )


def _mock_comment(response: Any = None) -> respx.Route:
    route = respx.post(_COMMENT_URL)
    if isinstance(response, Exception):
        return route.mock(side_effect=response)
    return route.mock(
        return_value=response
        if response is not None
        else httpx.Response(200, json=load_payload("create_post_comment_response.json"))
    )


def _mock(route: respx.Route, failure: Any) -> respx.Route:
    if isinstance(failure, Exception):
        return route.mock(side_effect=failure)
    return route.mock(return_value=failure)


# --- comments ---------------------------------------------------------------------------------


class TestAddComment:
    # criterio: 15-C22
    @pytest.mark.asyncio
    @respx.mock
    async def test_body_and_result(self, tmp_path: Path) -> None:
        mock_sa_token()
        post = _mock_post()
        route = _mock_comment()
        async with _connect(tmp_path) as client:
            data = data_of(
                await call(
                    client,
                    "add_comment",
                    {"post_id": _POST_ID, "text": "**Ciao**", "parent_comment_id": 5},
                )
            )
        assert post.call_count == 1
        assert route.call_count == 1
        body = body_of(route)
        assert json.loads(body["comment"]) == {
            "ops": [{"insert": "Ciao", "attributes": {"bold": True}}, {"insert": "\n"}]
        }
        assert body["commentFormat"] == 1
        assert body["parentCommentId"] == 5  # noqa: PLR2004
        assert str(uuid.UUID(body["clientUid"])) == body["clientUid"]
        assert data == {
            "comment_id": 5601,
            "post_id": _POST_ID,
            "client_uid": body["clientUid"],
            "post_web_url": _POST_LINK,
        }

    # criterio: 15-C22
    @pytest.mark.asyncio
    @pytest.mark.parametrize("text", ["", "   \n  "])
    @respx.mock
    async def test_empty_text_is_refused(self, tmp_path: Path, text: str) -> None:
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        async with _connect(tmp_path) as client:
            result = await call(client, "add_comment", {"post_id": _POST_ID, "text": text})
        assert text_of(result).startswith("[validation] ")
        assert catch_all.call_count == 0

    # criterio: 15-C13
    @pytest.mark.asyncio
    @respx.mock
    async def test_community_outside_the_allowlist(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_post(_OTHER)
        route = _mock_comment()
        async with _connect(tmp_path) as client:
            result = await call(client, "add_comment", {"post_id": _POST_ID, "text": "x"})
        assert text_of(result).startswith("[write_not_allowed] ")
        assert route.call_count == 0

    # criterio: 15-C17
    @pytest.mark.asyncio
    @respx.mock
    async def test_dry_run(self, tmp_path: Path) -> None:
        mock_sa_token()
        mock_identity()
        _mock_post()
        route = _mock_comment()
        async with _connect(tmp_path, dry_run_writes=True, max_writes=3) as client:
            data = data_of(
                await call(client, "add_comment", {"post_id": _POST_ID, "text": _SECRET_TEXT})
            )
            identity = data_of(await call(client, "get_current_identity"))
        assert route.call_count == 0
        assert data["dry_run"] is True
        assert data["method"] == "POST"
        assert data["path"] == f"communication/posts/manage/create-comment/{_POST_ID}"
        assert data["body"]["commentFormat"] == 1
        assert _SECRET_TEXT in data["body"]["comment"]
        assert identity["writes_remaining"] == 3  # noqa: PLR2004


class TestWriteLimit:
    # criterio: 15-C15
    # criterio: 15-C11
    @pytest.mark.asyncio
    @respx.mock
    async def test_limit_counts_sent_writes(self, tmp_path: Path) -> None:
        mock_sa_token()
        mock_identity()
        _mock_post()
        route = respx.post(_COMMENT_URL).mock(
            side_effect=[
                httpx.Response(200, json=load_payload("create_post_comment_response.json")),
                httpx.Response(409, json={}),
            ]
        )
        task = respx.post(f"{TASKS}/manage/create-task/{_POST_ID}").mock(
            return_value=httpx.Response(
                200, json={"taskId": 1, "nextOccToken": 1, "taskData": {"id": 1}}
            )
        )
        arguments = {"post_id": _POST_ID, "text": "x"}
        async with _connect(tmp_path, groups="tasks,comments", max_writes=2) as client:
            refused = await call(client, "add_comment", {"post_id": _POST_ID, "text": " "})
            first = await call(client, "add_comment", arguments)
            second = await call(client, "add_comment", arguments)
            identity = data_of(await call(client, "get_current_identity"))
            third = await call(client, "add_comment", arguments)
            created = await call(
                client,
                "create_task",
                {
                    "post_id": _POST_ID,
                    "title": "t",
                    "expiration": "2026-12-31T18:00:00+01:00",
                    "assignee_user_id": 7,
                },
            )
        assert text_of(refused).startswith("[validation] ")
        assert first.is_error is False
        assert text_of(second).startswith("[conflict] ")
        assert identity["writes_remaining"] == 0
        assert text_of(third).startswith("[write_limit_reached] ")
        assert "2 writes" in text_of(third)
        assert route.call_count == 2  # noqa: PLR2004
        assert created.is_error is False, text_of(created)
        assert task.call_count == 1

    # criterio: 15-C15
    @pytest.mark.asyncio
    @respx.mock
    async def test_allowlist_refusal_does_not_count(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(_POST_URL).mock(
            side_effect=[
                httpx.Response(200, json=post_list_item(_POST_ID, _OTHER)),
                httpx.Response(200, json=post_list_item(_POST_ID, _ALLOWED)),
            ]
        )
        route = _mock_comment()
        async with _connect(tmp_path, max_writes=1) as client:
            refused = await call(client, "add_comment", {"post_id": _POST_ID, "text": "x"})
            sent = await call(client, "add_comment", {"post_id": _POST_ID, "text": "x"})
        assert text_of(refused).startswith("[write_not_allowed] ")
        assert sent.is_error is False
        assert route.call_count == 1


class TestUnknownOutcome:
    # criterio: 15-C35
    @pytest.mark.asyncio
    @pytest.mark.parametrize("failure", _FAILURES, ids=_FAILURE_IDS)
    @respx.mock
    async def test_failed_comment_write(self, tmp_path: Path, failure: Any) -> None:
        mock_sa_token()
        _mock_post()
        route = _mock(respx.post(_COMMENT_URL), failure)
        async with _connect(tmp_path) as client:
            result = await call(client, "add_comment", {"post_id": _POST_ID, "text": "x"})
        text = text_of(result)
        assert text.startswith("[unknown_outcome] ")
        assert "list_post_comments" in text
        assert route.call_count == 1
        sent = body_of(route)["clientUid"]
        assert sent in text

    # criterio: 15-C35
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("failure", "category"),
        [
            (httpx.ReadTimeout("timed out"), "network"),
            (httpx.Response(500, json={}), "server_error"),
            (httpx.Response(404, json={}), "not_found"),
        ],
        ids=["timeout", "500", "404"],
    )
    @respx.mock
    async def test_failed_reread_keeps_its_category(
        self, tmp_path: Path, failure: Any, category: str
    ) -> None:
        mock_sa_token()
        _mock(respx.get(_POST_URL), failure)
        route = _mock_comment()
        async with _connect(tmp_path) as client:
            result = await call(client, "add_comment", {"post_id": _POST_ID, "text": "x"})
        assert text_of(result).startswith(f"[{category}] ")
        assert route.call_count == 0


# --- posts: creazione -------------------------------------------------------------------------

_CREATE_URL = f"{_MANAGE}/create-post/{_ALLOWED}"
_DEFINITION_URL = f"{COMMUNITIES}/{_ALLOWED}/post-definition"
_SECRET_TITLE = "Titolo-riservato-uno"


def _mock_definition(community_id: int = _ALLOWED) -> respx.Route:
    return respx.get(f"{COMMUNITIES}/{community_id}/post-definition").mock(
        return_value=httpx.Response(200, json=load_payload("post_definition_all_types.json"))
    )


def _mock_catalog(entries: list[int]) -> respx.Route:
    return respx.post(CATALOG_ENTRIES.format(catalog_id=12)).mock(
        return_value=httpx.Response(
            200,
            json={
                "items": [{"id": entry, "catalogId": 12, "label": "x"} for entry in entries],
                "nextPageToken": None,
            },
        )
    )


def _mock_create() -> respx.Route:
    return respx.post(_CREATE_URL).mock(
        return_value=httpx.Response(200, json=load_payload("create_post_response.json"))
    )


_VALID_FIELDS = {"3006": "codice", "3015": [5]}


class TestCreatePost:
    # criterio: 15-C23
    # criterio: 15-C18
    @pytest.mark.asyncio
    @respx.mock
    async def test_body_and_result(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_definition()
        _mock_catalog([5, 6])
        route = _mock_create()
        arguments = {
            "community_id": _ALLOWED,
            "title": _SECRET_TITLE,
            "description": "*ciao*",
            "custom_fields": {**_VALID_FIELDS, "3011": "**nota**"},
        }
        async with _connect(tmp_path, groups="posts") as client:
            data = data_of(await call(client, "create_post", arguments))
        assert route.call_count == 1
        body = body_of(route)
        assert body["title"] == _SECRET_TITLE
        assert json.loads(body["description"]) == {
            "ops": [{"insert": "ciao", "attributes": {"italic": True}}, {"insert": "\n"}]
        }
        assert body["descriptionFormat"] == 1
        assert body["customData"]["3006"] == "codice"
        assert body["customData"]["3015"] == [5]
        assert json.loads(body["customData"]["3011"])["ops"][0]["insert"] == "nota"
        assert body["deltaAreaFormat"] == 1
        assert body["draft"] is False
        # Visibilità e stato iniziale restano quelli di Interacta; l'annuncio è quello predefinito.
        assert "visibility" not in body
        assert "workflowInitStateId" not in body
        assert body["announcement"] is False
        assert str(uuid.UUID(body["clientUid"])) == body["clientUid"]
        assert data == {
            "post_id": 21270,
            "occ_token": 1,
            "title": "Procedura di prova",
            "draft": False,
            "web_url": f"{TENANT}/portal/post/21270",
            "client_uid": body["clientUid"],
        }

    # criterio: 15-C23
    @pytest.mark.asyncio
    @pytest.mark.parametrize("title", ["", "  "])
    @respx.mock
    async def test_empty_title(self, tmp_path: Path, title: str) -> None:
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        async with _connect(tmp_path, groups="posts") as client:
            result = await call(client, "create_post", {"community_id": _ALLOWED, "title": title})
        assert text_of(result).startswith("[validation] ")
        assert catch_all.call_count == 0

    # criterio: 15-C18
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("fields", "reason"),
        [
            ({**_VALID_FIELDS, "9999": _SECRET_TITLE}, "unknown field"),
            ({**_VALID_FIELDS, "3001": _SECRET_TITLE}, "expected an integer"),
            ({**_VALID_FIELDS, "3007": 79}, "not one of the field's values"),
            ({**_VALID_FIELDS, "3015": [7]}, "not in catalog 12"),
            ({**_VALID_FIELDS, "3012": 3}, "cannot be written"),
            ({"3006": "codice"}, "required"),
            ({}, "required"),
        ],
    )
    @respx.mock
    async def test_invalid_fields_send_nothing(
        self, tmp_path: Path, fields: dict[str, Any], reason: str
    ) -> None:
        mock_sa_token()
        _mock_definition()
        _mock_catalog([5, 6])
        route = _mock_create()
        async with _connect(tmp_path, groups="posts") as client:
            result = await call(
                client,
                "create_post",
                {"community_id": _ALLOWED, "title": "t", "custom_fields": fields},
            )
        text = text_of(result)
        assert text.startswith("[validation] ")
        assert reason in text
        assert _SECRET_TITLE not in text
        assert route.call_count == 0

    # criterio: 15-C46
    @pytest.mark.asyncio
    @respx.mock
    async def test_draft_skips_required_fields_only(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_definition()
        route = _mock_create()
        async with _connect(tmp_path, groups="posts") as client:
            created = await call(
                client, "create_post", {"community_id": _ALLOWED, "title": "t", "draft": True}
            )
            wrong = await call(
                client,
                "create_post",
                {
                    "community_id": _ALLOWED,
                    "title": "t",
                    "draft": True,
                    "custom_fields": {"3001": "x"},
                },
            )
        assert created.is_error is False, text_of(created)
        assert body_of(route)["draft"] is True
        assert text_of(wrong).startswith("[validation] ")
        assert route.call_count == 1

    # criterio: 15-C13
    @pytest.mark.asyncio
    @respx.mock
    async def test_community_outside_the_allowlist(self, tmp_path: Path) -> None:
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        async with _connect(tmp_path, groups="posts") as client:
            result = await call(client, "create_post", {"community_id": _OTHER, "title": "t"})
        assert text_of(result).startswith("[write_not_allowed] ")
        assert catch_all.call_count == 0

    # criterio: 15-C17
    @pytest.mark.asyncio
    @respx.mock
    async def test_dry_run(self, tmp_path: Path) -> None:
        mock_sa_token()
        definition = _mock_definition()
        _mock_catalog([5])
        route = _mock_create()
        async with _connect(tmp_path, groups="posts", dry_run_writes=True) as client:
            data = data_of(
                await call(
                    client,
                    "create_post",
                    {"community_id": _ALLOWED, "title": "t", "custom_fields": _VALID_FIELDS},
                )
            )
        assert definition.call_count == 1
        assert route.call_count == 0
        assert data["dry_run"] is True
        assert data["path"] == f"communication/posts/manage/create-post/{_ALLOWED}"
        assert data["body"]["customData"] == {"3006": "codice", "3015": [5]}

    # criterio: 15-C35
    @pytest.mark.asyncio
    @pytest.mark.parametrize("failure", _FAILURES, ids=_FAILURE_IDS)
    @respx.mock
    async def test_unknown_outcome(self, tmp_path: Path, failure: Any) -> None:
        mock_sa_token()
        _mock_definition()
        _mock_catalog([5])
        route = _mock(respx.post(_CREATE_URL), failure)
        async with _connect(tmp_path, groups="posts") as client:
            result = await call(
                client,
                "create_post",
                {"community_id": _ALLOWED, "title": "t", "custom_fields": _VALID_FIELDS},
            )
        text = text_of(result)
        assert text.startswith("[unknown_outcome] ")
        assert "find_post_by_client_uid" in text
        assert body_of(route)["clientUid"] in text
        assert route.call_count == 1


class TestFindPostByClientUid:
    # criterio: 15-C24
    @pytest.mark.asyncio
    @respx.mock
    async def test_found(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(f"{POSTS_DATA}/post-detail-by-client-uid/uid-1").mock(
            return_value=httpx.Response(200, json=post_list_item(_POST_ID, _ALLOWED))
        )
        async with _connect(tmp_path, groups="posts") as client:
            data = data_of(await call(client, "find_post_by_client_uid", {"client_uid": "uid-1"}))
        assert data == {"post": post_summary_expected(_POST_ID, _ALLOWED)}

    # criterio: 15-C24
    @pytest.mark.asyncio
    @respx.mock
    async def test_not_found(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(f"{POSTS_DATA}/post-detail-by-client-uid/uid-2").mock(
            return_value=httpx.Response(404, json=None)
        )
        async with _connect(tmp_path, groups="posts") as client:
            data = data_of(await call(client, "find_post_by_client_uid", {"client_uid": "uid-2"}))
        assert data == {"post": None}


# --- posts: modifica come patch -------------------------------------------------------------

_EDIT_URL = f"{_MANAGE}/edit-post/{_POST_ID}"
_FOR_EDIT_URL = f"{_MANAGE}/post-data-for-edit/{_POST_ID}"
_READ_DELTA = json.dumps(
    {
        "ops": [
            {"insert": "Letta "},
            {"insert": "sottolineata", "attributes": {"underline": True}},
            {"insert": "\n"},
        ]
    }
)
_READ_NOTE = json.dumps([{"insert": "nota letta\n"}])
_READ_EPOCH = 1748000000000
_READ_OCC = 9
_MODEL_OCC = 5


def _for_edit(*, draft: bool = False, community_id: int = _ALLOWED) -> dict[str, Any]:
    return {
        "contentData": {
            "title": "Titolo letto",
            "descriptionDelta": _READ_DELTA,
            "visibility": 1,
            "customData": {
                "3006": "codice letto",
                "3007": {"id": 71, "label": "Aperto"},
                "3005": _READ_EPOCH,
                "3011": _READ_NOTE,
                "3014": {"url": "https://esempio.it", "label": "Sito"},
                "3015": [{"id": 5, "catalogId": 12, "label": "x"}],
                "3017": [{"id": 1042, "caption": "Maria Rossi"}],
            },
            "draft": draft,
        },
        "occToken": _READ_OCC,
        "communityId": community_id,
    }


def _mock_for_edit(**kwargs: Any) -> respx.Route:
    return respx.get(_FOR_EDIT_URL).mock(return_value=httpx.Response(200, json=_for_edit(**kwargs)))


def _mock_edit(response: Any = None) -> respx.Route:
    route = respx.put(f"{_EDIT_URL}/{_MODEL_OCC}")
    if response is None:
        response = httpx.Response(200, json=load_payload("edit_post_response.json"))
    return _mock(route, response)


async def _edit(tmp_path: Path, arguments: dict[str, Any], **kwargs: Any) -> Any:
    async with _connect(tmp_path, groups="posts", **kwargs) as client:
        return await call(
            client, "edit_post", {"post_id": _POST_ID, "occ_token": _MODEL_OCC, **arguments}
        )


def _field(fields: list[dict[str, Any]], field_id: int) -> dict[str, Any]:
    return next(field for field in fields if field["id"] == field_id)


class TestGetPostForEdit:
    # criterio: 15-C25
    # criterio: 15-C48
    # criterio: 15-C45
    @pytest.mark.asyncio
    @respx.mock
    async def test_editable_data(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_for_edit(draft=True)
        _mock_definition()
        async with _connect(tmp_path, groups="posts") as client:
            data = data_of(await call(client, "get_post_for_edit", {"post_id": _POST_ID}))
        assert data["post_id"] == _POST_ID
        assert data["community_id"] == _ALLOWED
        assert data["title"] == "Titolo letto"
        assert data["description"].startswith("Letta sottolineata")
        assert data["formatting_lost"] is True
        assert data["draft"] is True
        assert data["visibility"] == 1
        assert data["occ_token"] == _READ_OCC
        fields = data["custom_fields"]
        assert _field(fields, 3006) == {
            "id": 3006,
            "label": "Codice",
            "type": "STRING",
            "required": True,
            "catalog_id": None,
            "notifies": False,
            "value": "codice letto",
        }
        assert _field(fields, 3007)["value"] == 71  # noqa: PLR2004
        assert _field(fields, 3015)["value"] == [5]
        assert _field(fields, 3015)["catalog_id"] == 12  # noqa: PLR2004
        assert _field(fields, 3017)["value"] == [1042]
        assert _field(fields, 3017)["notifies"] is True
        assert _field(fields, 3018)["notifies"] is False
        assert _field(fields, 3011)["value"] == "nota letta"
        assert _field(fields, 3014)["value"] == {"url": "https://esempio.it", "label": "Sito"}
        moment = datetime.fromisoformat(_field(fields, 3005)["value"])
        assert moment.utcoffset() is not None
        assert int(moment.timestamp() * 1000) == _READ_EPOCH
        assert _field(fields, 3001)["value"] is None

    # criterio: 15-C25
    @pytest.mark.asyncio
    @respx.mock
    async def test_published_without_lost_formatting(self, tmp_path: Path) -> None:
        mock_sa_token()
        payload = _for_edit()
        payload["contentData"]["descriptionDelta"] = json.dumps({"ops": [{"insert": "x\n"}]})
        respx.get(_FOR_EDIT_URL).mock(return_value=httpx.Response(200, json=payload))
        _mock_definition()
        async with _connect(tmp_path, groups="posts") as client:
            data = data_of(await call(client, "get_post_for_edit", {"post_id": _POST_ID}))
        assert data["draft"] is False
        assert data["formatting_lost"] is False
        assert data["description"] == "x"


class TestEditPost:
    # criterio: 15-C26
    @pytest.mark.asyncio
    @respx.mock
    async def test_title_only_published(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_for_edit()
        _mock_definition()
        route = _mock_edit()
        data = data_of(await _edit(tmp_path, {"title": "Titolo nuovo"}))
        assert route.call_count == 1
        body = body_of(route)
        assert body["title"] == "Titolo nuovo"
        assert body["description"] == _READ_DELTA
        assert body["descriptionFormat"] == 1
        assert body["visibility"] == 1
        assert body["customData"] == {
            "3006": "codice letto",
            "3007": 71,
            "3005": _READ_EPOCH,
            "3011": _READ_NOTE,
            "3014": {"url": "https://esempio.it", "label": "Sito"},
            "3015": [5],
            "3017": [1042],
        }
        assert "draft" not in body
        assert data == {
            "post_id": _POST_ID,
            "occ_token": 6,
            "web_url": _POST_LINK,
        }

    # criterio: 15-C26
    # criterio: 15-C46
    @pytest.mark.asyncio
    @respx.mock
    async def test_draft_stays_draft_and_skips_required(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_for_edit(draft=True)
        _mock_definition()
        route = _mock_edit()
        await _edit(tmp_path, {"custom_fields": {"3006": None}})
        assert route.call_count == 1
        body = body_of(route)
        assert body["draft"] is True
        assert body["customData"]["3006"] is None

    # criterio: 15-C46
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "fields", [{"9999": "x"}, {"3001": "non è un numero"}, {"3015": [999]}]
    )
    @respx.mock
    async def test_draft_still_validates(self, tmp_path: Path, fields: dict[str, Any]) -> None:
        mock_sa_token()
        _mock_for_edit(draft=True)
        _mock_definition()
        _mock_catalog([5, 6])
        route = _mock_edit()
        result = await _edit(tmp_path, {"custom_fields": fields})
        assert text_of(result).startswith("[validation] ")
        assert route.call_count == 0

    # criterio: 15-C27
    @pytest.mark.asyncio
    @respx.mock
    async def test_new_description(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_for_edit()
        _mock_definition()
        route = _mock_edit()
        await _edit(tmp_path, {"description": "**nuova**"})
        body = body_of(route)
        assert json.loads(body["description"]) == {
            "ops": [{"insert": "nuova", "attributes": {"bold": True}}, {"insert": "\n"}]
        }
        assert "Letta" not in body["description"]
        assert body["descriptionFormat"] == 1
        assert body["title"] == "Titolo letto"

    # criterio: 15-C27
    @pytest.mark.asyncio
    @pytest.mark.parametrize("arguments", [{}, {"custom_fields": {}}])
    @respx.mock
    async def test_nothing_to_change(self, tmp_path: Path, arguments: dict[str, Any]) -> None:
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        result = await _edit(tmp_path, arguments)
        assert text_of(result).startswith("[validation] ")
        assert catch_all.call_count == 0

    # criterio: 15-C28
    # criterio: 15-C18
    # criterio: 15-C38
    @pytest.mark.asyncio
    @respx.mock
    async def test_custom_fields_merged_key_by_key(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_for_edit()
        _mock_definition()
        _mock_catalog([5, 6])
        route = _mock_edit()
        await _edit(
            tmp_path,
            {"custom_fields": {"3015": [6], "3014": None, "3009": "*nota*", "3011": "nuova"}},
        )
        body = body_of(route)
        custom = body["customData"]
        assert custom["3015"] == [6]
        assert "3014" in custom
        assert custom["3014"] is None
        assert custom["3009"] == "*nota*"
        assert json.loads(custom["3011"])["ops"][0]["insert"].startswith("nuova")
        assert custom["3006"] == "codice letto"
        assert custom["3007"] == 71  # noqa: PLR2004
        assert body["deltaAreaFormat"] == 1
        assert body["description"] == _READ_DELTA

    # criterio: 15-C28
    # criterio: 15-C18
    @pytest.mark.asyncio
    @respx.mock
    async def test_null_on_required_of_published_post(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_for_edit()
        _mock_definition()
        route = _mock_edit()
        result = await _edit(tmp_path, {"custom_fields": {"3015": None}})
        text = text_of(result)
        assert text.startswith("[validation] ")
        assert "3015" in text
        assert route.call_count == 0

    # criterio: 15-C13
    @pytest.mark.asyncio
    @respx.mock
    async def test_community_outside_the_allowlist(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_for_edit(community_id=_OTHER)
        _mock_definition(_OTHER)
        route = _mock_edit()
        result = await _edit(tmp_path, {"title": "x"})
        assert text_of(result).startswith("[write_not_allowed] ")
        assert route.call_count == 0

    # criterio: 15-C35
    @pytest.mark.asyncio
    @respx.mock
    async def test_dry_run(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_for_edit()
        _mock_definition()
        route = _mock_edit()
        data = data_of(await _edit(tmp_path, {"title": "Nuovo"}, dry_run_writes=True))
        assert route.call_count == 0
        assert data["dry_run"] is True
        assert data["method"] == "PUT"
        assert data["path"].endswith(f"edit-post/{_POST_ID}/{_MODEL_OCC}")
        assert data["body"]["title"] == "Nuovo"

    # criterio: 15-C34
    @pytest.mark.asyncio
    @respx.mock
    async def test_conflict(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_for_edit()
        _mock_definition()
        route = _mock_edit(httpx.Response(409, json={}))
        result = await _edit(tmp_path, {"title": "Nuovo"})
        text = text_of(result)
        assert text.startswith("[conflict] ")
        assert "get_post_for_edit" in text
        assert route.call_count == 1

    # criterio: 15-C34
    @pytest.mark.asyncio
    @pytest.mark.parametrize("failure", _FAILURES, ids=_FAILURE_IDS)
    @respx.mock
    async def test_unknown_outcome(self, tmp_path: Path, failure: Any) -> None:
        mock_sa_token()
        _mock_for_edit()
        _mock_definition()
        route = _mock_edit(failure)
        result = await _edit(tmp_path, {"title": "Nuovo"})
        text = text_of(result)
        assert text.startswith("[unknown_outcome] ")
        assert "get_post_for_edit" in text
        assert route.call_count == 1
