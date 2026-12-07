# SPDX-License-Identifier: Apache-2.0
"""Scritture dei task del server MCP, solo con ``enable_task_writes`` (spec 11)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from fastmcp import Client
from mcp_helpers import (
    POSTS_DATA,
    SA_PROFILE,
    SA_TOKEN_URL,
    TASK_TEXT,
    TASK_TITLE,
    TASKS,
    TENANT,
    body_of,
    call,
    connect,
    data_of,
    fresh_jwt,
    mock_sa_token,
    post_list_item,
    task_payload,
    text_of,
    write_config,
)

from pynteracta import mcp_server
from pynteracta.mcp_server.errors import unknown_outcome_error
from pynteracta.mcp_server.tools_write import LIMIT

_POST_ID = 501
_TASK_ID = 7001
_NEW_TASK_ID = 7002
_READ_TOKEN = 3
_MODEL_TOKEN = 2  # il token che il modello ha letto prima: diverso da quello della rilettura
_NEXT_TOKEN = 4
_CREATE_URL = f"{TASKS}/manage/create-task/{_POST_ID}"
_GET_URL = f"{TASKS}/data/task-detail-by-id/{_TASK_ID}"
_EDIT_URL = f"{TASKS}/manage/edit-task/{_TASK_ID}/{_MODEL_TOKEN}"
_DELETE_URL = f"{TASKS}/manage/delete-task/{_TASK_ID}"
_POST_LINK = f"{TENANT}/portal/post/{_POST_ID}"

_VALID_CREATE: dict[str, Any] = {
    "post_id": _POST_ID,
    "title": TASK_TITLE,
    "expiration": "2026-12-31T18:00:00+01:00",
    "assignee_user_id": 7,
}


def _write_response(task_id: int, title: str, token: int) -> dict[str, Any]:
    return {
        "taskId": task_id,
        "nextOccToken": token,
        "taskData": {"id": task_id, "postId": _POST_ID, "title": title, "state": 0},
    }


def _mock_create() -> respx.Route:
    return respx.post(_CREATE_URL).mock(
        return_value=httpx.Response(200, json=_write_response(_NEW_TASK_ID, TASK_TITLE, 1))
    )


def _mock_get() -> respx.Route:
    return respx.get(_GET_URL).mock(
        return_value=httpx.Response(200, json=task_payload(_TASK_ID, _POST_ID, _READ_TOKEN))
    )


def _mock_edit(title: str = "Titolo nuovo") -> respx.Route:
    response = _write_response(_TASK_ID, title, _NEXT_TOKEN)
    del response["taskId"]
    return respx.put(_EDIT_URL).mock(return_value=httpx.Response(200, json=response))


class TestWritesDisabled:
    # criterio: 11-C06
    @pytest.mark.asyncio
    @pytest.mark.parametrize("tool", ["create_task", "edit_task", "delete_task"])
    @respx.mock
    async def test_write_tools_do_not_exist_without_the_flag(
        self, tmp_path: Path, tool: str
    ) -> None:
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        async with connect(tmp_path, writes=False) as client:
            names = {listed.name for listed in await client.list_tools()}
            result = await call(client, tool, {**_VALID_CREATE, "task_id": _TASK_ID})
        assert tool not in names
        assert result.is_error is True
        assert "Unknown tool" in text_of(result)
        assert catch_all.call_count == 0


class TestCreateTask:
    # criterio: 11-C27
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("change", "expected"),
        [
            ({"title": None}, "title"),
            ({"title": "   "}, "title"),
            ({"expiration": None}, "expiration"),
            ({"expiration": "2026-12-31T18:00:00"}, "expiration"),
            ({"expiration": "domani"}, "expiration"),
            ({"assignee_user_id": None}, "assignee"),
            ({"assignee_group_id": 4}, "assignee"),
        ],
        ids=[
            "senza-titolo",
            "titolo-vuoto",
            "senza-scadenza",
            "scadenza-senza-fuso",
            "scadenza-non-iso",
            "senza-assegnatario",
            "due-assegnatari",
        ],
    )
    @respx.mock
    async def test_invalid_arguments_send_nothing(
        self, tmp_path: Path, change: dict[str, Any], expected: str
    ) -> None:
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        arguments = {
            key: value for key, value in {**_VALID_CREATE, **change}.items() if value is not None
        }
        async with connect(tmp_path, writes=True) as client:
            result = await call(client, "create_task", arguments)
        assert result.is_error is True
        assert text_of(result).startswith("[validation] ")
        assert expected in text_of(result)
        assert catch_all.call_count == 0

    # criterio: 11-C27
    @pytest.mark.asyncio
    @respx.mock
    async def test_minimal_body_has_only_the_given_fields(self, tmp_path: Path) -> None:
        mock_sa_token()
        route = _mock_create()
        async with connect(tmp_path, writes=True) as client:
            data = data_of(await call(client, "create_task", _VALID_CREATE))
        assert route.call_count == 1
        # Un offset fisso non ha un nome IANA: la libreria invia l'ora in UTC con il fuso "UTC".
        assert body_of(route) == {
            "title": TASK_TITLE,
            "expiration": {"datetime": "2026-12-31T17:00:00", "timezone": "UTC"},
            "assigneeUserId": 7,
        }
        assert data == {
            "task_id": _NEW_TASK_ID,
            "occ_token": 1,
            "title": TASK_TITLE,
            "post_web_url": _POST_LINK,
        }

    # criterio: 11-C27
    @pytest.mark.asyncio
    @respx.mock
    async def test_all_fields_with_a_group_assignee(self, tmp_path: Path) -> None:
        mock_sa_token()
        route = _mock_create()
        arguments = {
            "post_id": _POST_ID,
            "title": TASK_TITLE,
            "expiration": "2026-12-31T17:00:00Z",
            "assignee_group_id": 4,
            "description": TASK_TEXT,
            "priority": 2,
            "watcher_user_ids": [8, 9],
        }
        async with connect(tmp_path, writes=True) as client:
            data_of(await call(client, "create_task", arguments))
        assert body_of(route) == {
            "title": TASK_TITLE,
            "descriptionPlainText": TASK_TEXT,
            "expiration": {"datetime": "2026-12-31T17:00:00", "timezone": "UTC"},
            "priority": 2,
            "assigneeGroupId": 4,
            "watcherUserIds": [8, 9],
        }


class TestEditTask:
    # criterio: 11-C28
    @pytest.mark.asyncio
    @respx.mock
    async def test_title_only_resends_the_rest_as_read(self, tmp_path: Path) -> None:
        mock_sa_token()
        get_route = _mock_get()
        edit_route = _mock_edit()
        async with connect(tmp_path, writes=True) as client:
            data = data_of(
                await call(
                    client,
                    "edit_task",
                    {"task_id": _TASK_ID, "occ_token": _MODEL_TOKEN, "title": "Titolo nuovo"},
                )
            )
        assert get_route.call_count == 1
        # La rotta porta il token del modello (2), non quello della rilettura (3).
        assert edit_route.call_count == 1
        assert body_of(edit_route) == {
            "title": "Titolo nuovo",
            "descriptionDelta": '{"ops":[{"insert":"' + TASK_TEXT + '"}]}',
            "expiration": {"datetime": "2026-06-30T23:59:59", "timezone": "Europe/Rome"},
            "priority": 2,
            "assigneeUserId": 7,
            "subTasks": [{"id": 801, "description": "Testo-riservato-sottotask", "state": 1}],
        }
        assert data == {
            "task_id": _TASK_ID,
            "occ_token": _NEXT_TOKEN,
            "title": "Titolo nuovo",
            "post_web_url": _POST_LINK,
        }

    # criterio: 11-C28
    @pytest.mark.asyncio
    @respx.mock
    async def test_watchers_description_and_group_assignee(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_get()
        edit_route = _mock_edit(TASK_TITLE)
        arguments = {
            "task_id": _TASK_ID,
            "occ_token": _MODEL_TOKEN,
            "description": "Testo nuovo",
            "expiration": "2027-01-15T09:00:00+01:00",
            "priority": 1,
            "assignee_group_id": 4,
            "add_watcher_user_ids": [9],
            "remove_watcher_user_ids": [8],
        }
        async with connect(tmp_path, writes=True) as client:
            data_of(await call(client, "edit_task", arguments))
        assert body_of(edit_route) == {
            "title": TASK_TITLE,
            # Il testo semplice sostituisce la descrizione: il delta riletto non si rimanda.
            "descriptionPlainText": "Testo nuovo",
            "expiration": {"datetime": "2027-01-15T08:00:00", "timezone": "UTC"},
            "priority": 1,
            # Il gruppo sostituisce l'utente riletto: un task ha un solo assegnatario.
            "assigneeGroupId": 4,
            "subTasks": [{"id": 801, "description": "Testo-riservato-sottotask", "state": 1}],
            "addWatcherUserIds": [9],
            "removeWatcherUserIds": [8],
        }

    # criterio: 11-C28
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("change", "expected"),
        [
            ({}, "at least one"),
            ({"assignee_user_id": 7, "assignee_group_id": 4}, "assignee"),
            ({"expiration": "2027-01-15T09:00:00"}, "expiration"),
            ({"title": " "}, "title"),
        ],
        ids=["nessun-campo", "due-assegnatari", "scadenza-senza-fuso", "titolo-vuoto"],
    )
    @respx.mock
    async def test_invalid_arguments_send_nothing(
        self, tmp_path: Path, change: dict[str, Any], expected: str
    ) -> None:
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        async with connect(tmp_path, writes=True) as client:
            result = await call(
                client, "edit_task", {"task_id": _TASK_ID, "occ_token": _MODEL_TOKEN, **change}
            )
        assert result.is_error is True
        assert text_of(result).startswith("[validation] ")
        assert expected in text_of(result)
        assert catch_all.call_count == 0

    # criterio: 11-C29
    @pytest.mark.asyncio
    @respx.mock
    async def test_conflict_is_reported_without_rereading(self, tmp_path: Path) -> None:
        mock_sa_token()
        get_route = _mock_get()
        edit_route = respx.put(_EDIT_URL).mock(
            return_value=httpx.Response(409, json={}, headers={"x-request-id": "req-9"})
        )
        async with connect(tmp_path, writes=True) as client:
            result = await call(
                client,
                "edit_task",
                {"task_id": _TASK_ID, "occ_token": _MODEL_TOKEN, "title": "Titolo nuovo"},
            )
        text = text_of(result)
        assert result.is_error is True
        assert text.startswith("[conflict] ")
        assert "get_task" in text
        assert text.endswith("(HTTP 409, request id req-9)")
        assert edit_route.call_count == 1
        assert get_route.call_count == 1

    # criterio: 11-C32
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("answer", "category"),
        [(httpx.Response(404, json={}), "not_found"), (httpx.ReadTimeout("timed out"), "network")],
        ids=["task-inesistente", "timeout-in-rilettura"],
    )
    @respx.mock
    async def test_failed_reread_is_a_read_error_and_nothing_is_written(
        self, tmp_path: Path, answer: Any, category: str
    ) -> None:
        mock_sa_token()
        if isinstance(answer, Exception):
            respx.get(_GET_URL).mock(side_effect=answer)
        else:
            respx.get(_GET_URL).mock(return_value=answer)
        edit_route = _mock_edit()
        async with connect(tmp_path, writes=True) as client:
            result = await call(
                client,
                "edit_task",
                {"task_id": _TASK_ID, "occ_token": _MODEL_TOKEN, "title": "Titolo nuovo"},
            )
        assert text_of(result).startswith(f"[{category}] ")
        assert edit_route.call_count == 0


class TestDeleteTask:
    # criterio: 11-C31
    @pytest.mark.asyncio
    @respx.mock
    async def test_one_delete_request(self, tmp_path: Path) -> None:
        mock_sa_token()
        route = respx.delete(_DELETE_URL).mock(
            return_value=httpx.Response(200, json={"postId": _POST_ID})
        )
        async with connect(tmp_path, writes=True) as client:
            data = data_of(await call(client, "delete_task", {"task_id": _TASK_ID}))
        assert route.call_count == 1
        assert data == {"deleted_task_id": _TASK_ID, "post_id": _POST_ID}


_WRITES: list[tuple[str, dict[str, Any], str, str]] = [
    ("create_task", _VALID_CREATE, "POST", _CREATE_URL),
    (
        "edit_task",
        {"task_id": _TASK_ID, "occ_token": _MODEL_TOKEN, "title": "Titolo nuovo"},
        "PUT",
        _EDIT_URL,
    ),
    ("delete_task", {"task_id": _TASK_ID}, "DELETE", _DELETE_URL),
]


class TestUnknownOutcome:
    # criterio: 11-C30
    @pytest.mark.asyncio
    @pytest.mark.parametrize(("tool", "arguments", "method", "url"), _WRITES)
    @pytest.mark.parametrize(
        "failure",
        [
            httpx.ReadTimeout("timed out"),
            httpx.ReadError("connection reset"),
            httpx.Response(500, json={}),
            httpx.Response(503, json={}),
        ],
        ids=["timeout", "rete", "500", "503"],
    )
    @respx.mock
    async def test_failed_write_request_is_never_repeated(  # noqa: PLR0913, PLR0917
        self,
        tmp_path: Path,
        tool: str,
        arguments: dict[str, Any],
        method: str,
        url: str,
        failure: Any,
    ) -> None:
        mock_sa_token()
        _mock_get()
        route = respx.request(method, url)
        if isinstance(failure, Exception):
            route.mock(side_effect=failure)
        else:
            route.mock(return_value=failure)
        async with connect(tmp_path, writes=True) as client:
            result = await call(client, tool, arguments)
        text = text_of(result)
        assert result.is_error is True
        assert text.startswith("[unknown_outcome] ")
        assert "Do not repeat" in text
        assert route.call_count == 1

    # criterio: 14-C54
    @pytest.mark.asyncio
    @pytest.mark.parametrize(("tool", "arguments", "method", "url"), _WRITES)
    @pytest.mark.parametrize(
        "response",
        [
            httpx.Response(200, text="<html>non è JSON</html>"),
            httpx.Response(200, json=[1, 2]),
        ],
        ids=["non-json", "lista"],
    )
    @respx.mock
    async def test_unreadable_response_to_a_write_is_an_unknown_outcome(  # noqa: PLR0913, PLR0917
        self,
        tmp_path: Path,
        tool: str,
        arguments: dict[str, Any],
        method: str,
        url: str,
        response: httpx.Response,
    ) -> None:
        mock_sa_token()
        _mock_get()
        route = respx.request(method, url).mock(return_value=response)
        async with connect(tmp_path, writes=True) as client:
            result = await call(client, tool, arguments)
        text = text_of(result)
        assert result.is_error is True
        assert text.startswith("[unknown_outcome] ")
        assert "Do not repeat" in text
        assert "html" not in text
        assert route.call_count == 1

    # criterio: 11-C30
    @pytest.mark.asyncio
    @pytest.mark.parametrize(("tool", "arguments", "method", "url"), _WRITES)
    @respx.mock
    async def test_token_failure_before_the_write_is_a_network_error(
        self, tmp_path: Path, tool: str, arguments: dict[str, Any], method: str, url: str
    ) -> None:
        # Il token scade tra la rilettura e la scrittura: il rinnovo fallisce prima dell'invio.
        tokens = iter([httpx.Response(200, json={"accessToken": fresh_jwt(seconds=1)})])

        def token_side_effect(_request: httpx.Request) -> httpx.Response:
            try:
                return next(tokens)
            except StopIteration:
                raise httpx.ConnectTimeout("timed out") from None

        respx.post(SA_TOKEN_URL).mock(side_effect=token_side_effect)
        if tool == "edit_task":
            _mock_get()
        else:
            # Senza rilettura il primo token non viene mai chiesto: il rinnovo fallisce subito.
            next(tokens)
        route = respx.request(method, url).mock(return_value=httpx.Response(200, json={}))
        async with connect(tmp_path, writes=True) as client:
            result = await call(client, tool, arguments)
        text = text_of(result)
        assert result.is_error is True
        assert text.startswith("[network] ")
        assert "unknown_outcome" not in text
        assert route.call_count == 0


_CONFLICT_TEXT = (
    "[conflict] Conflict — What to do: The task changed after it was read: read it again with "
    "get_task and decide again. Nothing was retried. (HTTP 409, request id req-9)"
)
_UNKNOWN_HINT = (
    "What to do: The write may or may not have been applied. Do not repeat it without first "
    "checking the state of the task."
)


class TestTaskErrorTextCharacterization:
    """Caratterizzazione: i testi degli errori dei task che 15-C34 e 15-C35 devono conservare."""

    # criterio: 11-C29
    @pytest.mark.asyncio
    @respx.mock
    async def test_conflict_text_of_edit_task(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_get()
        respx.put(_EDIT_URL).mock(
            return_value=httpx.Response(409, json={}, headers={"x-request-id": "req-9"})
        )
        async with connect(tmp_path, writes=True) as client:
            result = await call(
                client,
                "edit_task",
                {"task_id": _TASK_ID, "occ_token": _MODEL_TOKEN, "title": "Titolo nuovo"},
            )
        assert text_of(result) == _CONFLICT_TEXT

    # criterio: 11-C30
    @pytest.mark.asyncio
    @respx.mock
    async def test_timeout_text_of_edit_task(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_get()
        respx.put(_EDIT_URL).mock(side_effect=httpx.ReadTimeout("timed out"))
        async with connect(tmp_path, writes=True) as client:
            result = await call(
                client,
                "edit_task",
                {"task_id": _TASK_ID, "occ_token": _MODEL_TOKEN, "title": "Titolo nuovo"},
            )
        assert text_of(result) == f"[unknown_outcome] timed out — {_UNKNOWN_HINT}"

    # criterio: 11-C30
    @pytest.mark.asyncio
    @respx.mock
    async def test_server_error_text_of_create_task(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.post(_CREATE_URL).mock(
            return_value=httpx.Response(500, json={}, headers={"x-request-id": "req-5"})
        )
        async with connect(tmp_path, writes=True) as client:
            result = await call(client, "create_task", _VALID_CREATE)
        assert text_of(result) == (
            f"[unknown_outcome] Server error 500 — {_UNKNOWN_HINT} (HTTP 500, request id req-5)"
        )

    # criterio: 14-C54
    def test_text_of_unknown_outcome_error(self) -> None:
        assert str(unknown_outcome_error()) == (
            "[unknown_outcome] The write request was sent but its response could not be read "
            f"— {_UNKNOWN_HINT}"
        )


_POST_URL = f"{POSTS_DATA}/post-detail-by-id/{_POST_ID}"
_EDIT_ARGS = {"task_id": _TASK_ID, "occ_token": _MODEL_TOKEN, "title": "Titolo nuovo"}
_TASK_CALLS: list[tuple[str, dict[str, Any]]] = [
    ("create_task", _VALID_CREATE),
    ("edit_task", _EDIT_ARGS),
    ("delete_task", {"task_id": _TASK_ID}),
]


async def _connect_with(tmp_path: Path, **kwargs: Any) -> Any:
    server = mcp_server.build_server(SA_PROFILE, config_file=write_config(tmp_path), **kwargs)
    return Client(server)


def _mock_post(community_id: int) -> respx.Route:
    return respx.get(_POST_URL).mock(
        return_value=httpx.Response(200, json=post_list_item(_POST_ID, community_id))
    )


def _write_routes() -> list[respx.Route]:
    return [
        _mock_create(),
        _mock_edit(),
        respx.delete(_DELETE_URL).mock(return_value=httpx.Response(200, json={"postId": _POST_ID})),
    ]


class TestTaskAllowlist:
    # criterio: 15-C14
    @pytest.mark.asyncio
    @pytest.mark.parametrize(("tool", "arguments"), _TASK_CALLS)
    @respx.mock
    async def test_post_outside_the_allowlist_is_refused(
        self, tmp_path: Path, tool: str, arguments: dict[str, Any]
    ) -> None:
        mock_sa_token()
        _mock_get()
        _mock_post(34)
        writes = _write_routes()
        async with await _connect_with(
            tmp_path, enable_writes=["tasks"], write_communities=["12"]
        ) as client:
            result = await call(client, tool, arguments)
        assert result.is_error is True
        assert text_of(result).startswith("[write_not_allowed] ")
        assert "34" in text_of(result)
        assert all(route.call_count == 0 for route in writes)

    # criterio: 15-C14
    @pytest.mark.asyncio
    @pytest.mark.parametrize(("tool", "arguments"), _TASK_CALLS)
    @respx.mock
    async def test_post_inside_the_allowlist_is_written(
        self, tmp_path: Path, tool: str, arguments: dict[str, Any]
    ) -> None:
        mock_sa_token()
        _mock_get()
        post = _mock_post(12)
        writes = _write_routes()
        async with await _connect_with(
            tmp_path, enable_writes=["tasks"], write_communities=["12"]
        ) as client:
            result = await call(client, tool, arguments)
        assert result.is_error is False, text_of(result)
        assert post.call_count == 1
        assert sum(route.call_count for route in writes) == 1

    # criterio: 15-C14
    @pytest.mark.asyncio
    @pytest.mark.parametrize(("tool", "arguments"), _TASK_CALLS)
    @respx.mock
    async def test_without_allowlist_the_post_is_not_read(
        self, tmp_path: Path, tool: str, arguments: dict[str, Any]
    ) -> None:
        mock_sa_token()
        _mock_get()
        post = _mock_post(34)
        writes = _write_routes()
        async with connect(tmp_path, writes=True) as client:
            result = await call(client, tool, arguments)
        assert result.is_error is False, text_of(result)
        assert post.call_count == 0
        assert sum(route.call_count for route in writes) == 1

    # criterio: 15-C14
    @pytest.mark.asyncio
    @respx.mock
    async def test_missing_post_is_a_read_error(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(_POST_URL).mock(return_value=httpx.Response(404, json={}))
        writes = _write_routes()
        async with await _connect_with(
            tmp_path, enable_writes=["tasks"], write_communities=["12"]
        ) as client:
            result = await call(client, "create_task", _VALID_CREATE)
        assert text_of(result).startswith("[not_found] ")
        assert all(route.call_count == 0 for route in writes)

    # criterio: 15-C14
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("tool", "arguments"),
        [(tool, arguments) for tool, arguments in _TASK_CALLS if tool != "create_task"],
    )
    @respx.mock
    async def test_task_without_post_is_refused(
        self, tmp_path: Path, tool: str, arguments: dict[str, Any]
    ) -> None:
        # Senza il post del task la community non si conosce: con l'allowlist si rifiuta.
        mock_sa_token()
        payload = task_payload(_TASK_ID, _POST_ID, _READ_TOKEN)
        del payload["postId"]
        respx.get(_GET_URL).mock(return_value=httpx.Response(200, json=payload))
        writes = _write_routes()
        async with await _connect_with(
            tmp_path, enable_writes=["tasks"], write_communities=["12"]
        ) as client:
            result = await call(client, tool, arguments)
        assert result.is_error is True
        assert text_of(result).startswith("[write_not_allowed] ")
        assert all(route.call_count == 0 for route in writes)


class TestTaskDryRun:
    # criterio: 15-C17
    @pytest.mark.asyncio
    @respx.mock
    async def test_create_task(self, tmp_path: Path) -> None:
        mock_sa_token()
        writes = _write_routes()
        async with await _connect_with(
            tmp_path, enable_writes=["tasks"], dry_run_writes=True
        ) as client:
            data = data_of(await call(client, "create_task", _VALID_CREATE))
        assert data == {
            "dry_run": True,
            "method": "POST",
            "path": f"communication/tasks/manage/create-task/{_POST_ID}",
            "body": {
                "title": TASK_TITLE,
                "expiration": {"datetime": "2026-12-31T17:00:00", "timezone": "UTC"},
                "assigneeUserId": 7,
            },
        }
        assert all(route.call_count == 0 for route in writes)

    # criterio: 15-C17
    @pytest.mark.asyncio
    @respx.mock
    async def test_edit_task_reads_but_does_not_write(self, tmp_path: Path) -> None:
        mock_sa_token()
        read = _mock_get()
        writes = _write_routes()
        async with await _connect_with(
            tmp_path, enable_writes=["tasks"], dry_run_writes=True
        ) as client:
            data = data_of(await call(client, "edit_task", _EDIT_ARGS))
        assert read.call_count == 1
        assert all(route.call_count == 0 for route in writes)
        assert data["dry_run"] is True
        assert data["method"] == "PUT"
        assert data["path"] == (f"communication/tasks/manage/edit-task/{_TASK_ID}/{_MODEL_TOKEN}")
        assert data["body"]["title"] == "Titolo nuovo"

    # criterio: 15-C17
    @pytest.mark.asyncio
    @respx.mock
    async def test_delete_task(self, tmp_path: Path) -> None:
        mock_sa_token()
        writes = _write_routes()
        async with await _connect_with(
            tmp_path, enable_writes=["tasks"], dry_run_writes=True
        ) as client:
            data = data_of(await call(client, "delete_task", {"task_id": _TASK_ID}))
        assert data == {
            "dry_run": True,
            "method": "DELETE",
            "path": f"communication/tasks/manage/delete-task/{_TASK_ID}",
            "body": None,
        }
        assert all(route.call_count == 0 for route in writes)

    # criterio: 15-C17
    @pytest.mark.asyncio
    @respx.mock
    async def test_allowlist_still_refuses_in_dry_run(self, tmp_path: Path) -> None:
        mock_sa_token()
        _mock_post(34)
        async with await _connect_with(
            tmp_path, enable_writes=["tasks"], write_communities=["12"], dry_run_writes=True
        ) as client:
            result = await call(client, "create_task", _VALID_CREATE)
        assert text_of(result).startswith("[write_not_allowed] ")


class TestTaskDescriptions:
    # criterio: 18-C06
    @pytest.mark.asyncio
    async def test_task_tools_name_the_session_limit(self, tmp_path: Path) -> None:
        async with connect(tmp_path, writes=True) as client:
            tools = {tool.name: tool.description or "" for tool in await client.list_tools()}
        for name in ("create_task", "edit_task", "delete_task"):
            assert LIMIT in tools[name], name

    # criterio: 15-C20
    # criterio: 15-C21
    @pytest.mark.asyncio
    async def test_people_sources(self, tmp_path: Path) -> None:
        async with connect(tmp_path, writes=True) as client:
            tools = {tool.name: tool.description or "" for tool in await client.list_tools()}
        for name in ("create_task", "edit_task"):
            assert "get_task" in tools[name]
            assert "assignees and watchers" in tools[name]
            assert "cannot search or list users or groups" in tools[name]
            assert "confirm" in tools[name]
