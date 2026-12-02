# SPDX-License-Identifier: Apache-2.0
"""Strumenti dei gruppi ``comments``, ``posts`` e ``workflow`` del server MCP (spec 15)."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from api_helpers import BASE_URL, load_payload
from fastmcp import Client
from mcp_helpers import (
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
