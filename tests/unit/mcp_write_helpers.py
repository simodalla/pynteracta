# SPDX-License-Identifier: Apache-2.0
"""Un Interacta simulato per gli strumenti di scrittura del server MCP (spec 15).

Condiviso dai test su stdio (``test_mcp_write_groups.py``) e in rete
(``test_mcp_http_writes.py``, ``test_mcp_http_tools.py``).
"""

from __future__ import annotations

import json
import re
from collections.abc import Awaitable, Callable
from typing import Any, cast

import httpx
from api_helpers import BASE_URL, load_payload
from mcp_helpers import identity_payload, post_list_item, task_payload

POST = 501
ALLOWED = 12
OTHER = 34
SCREEN_OP = 14
SECRET_TITLE = "Titolo-scrittura-riservato"
SECRET_TEXT = "Testo-scrittura-riservato"
SECRET_COMMENT = "Commento-scrittura-riservato"
SECRET_FIELD = "Campo-scrittura-riservato"
ISO = "2026-07-01T10:00:00+02:00"
EPOCH = 1782892800000
FORBIDDEN = ("delete-post", "mark-post-as-erasable")
MANAGE = "communication/posts/manage"
WRITE_PATHS = (
    re.compile(rf"^{MANAGE}/create-comment/\d+$"),
    re.compile(rf"^{MANAGE}/create-post/\d+$"),
    re.compile(rf"^{MANAGE}/edit-post/\d+/\d+$"),
    re.compile(rf"^{MANAGE}/execute-post-workflow-operation/\d+/\d+$"),
    re.compile(rf"^{MANAGE}/edit-post-workflow-screen-data/\d+/\d+$"),
    re.compile(r"^communication/tasks/manage/(create-task|edit-task|delete-task)/"),
)


def payload_for_edit(community_id: int) -> dict[str, Any]:
    return {
        "contentData": {
            "title": "Titolo letto",
            "descriptionDelta": '{"ops":[{"insert":"letta\\n"}]}',
            "visibility": 1,
            "customData": {"3006": "codice", "3015": [{"id": 5, "catalogId": 12}]},
            "draft": False,
        },
        "occToken": 9,
        "communityId": community_id,
    }


def capabilities_payload() -> dict[str, Any]:
    payload = load_payload("get_post_capabilities_response.json")
    payload["canEditWorkflowScreenData"] = True
    payload["workflowPermittedOperations"].append(
        {"id": SCREEN_OP, "name": "Assegna", "toState": {"id": 41}, "screen": {"id": 610}}
    )
    return payload


class WriteInteracta:
    """Un Interacta simulato: riletture riuscite, scritture riuscite o con il guasto dato."""

    def __init__(self, community_id: int = ALLOWED, failure: Any = None) -> None:
        self.community_id = community_id
        self.failure = failure
        self.requests: list[tuple[str, str]] = []

    def writes(self) -> list[tuple[str, str]]:
        return [
            (method, path)
            for method, path in self.requests
            if method != "GET" and any(pattern.match(path) for pattern in WRITE_PATHS)
        ]

    def _write(self, payload: dict[str, Any]) -> httpx.Response:
        if isinstance(self.failure, Exception):
            raise self.failure
        if self.failure is not None:
            return cast("httpx.Response", self.failure)
        return httpx.Response(200, json=payload)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = str(request.url).removeprefix(f"{BASE_URL}/").split("?")[0]
        self.requests.append((request.method, path))
        community = self.community_id
        reads = {
            f"communication/posts/data/post-detail-by-id/{POST}": post_list_item(POST, community),
            f"communication/posts/data/post-capabilities/{POST}": capabilities_payload(),
            f"{MANAGE}/post-workflow-screen-data-for-edit/{POST}": load_payload(
                "screen_with_fields_response.json"
            ),
            f"{MANAGE}/post-data-for-edit/{POST}": payload_for_edit(community),
            f"communication/settings/communities/{community}/post-definition": load_payload(
                "post_definition_all_types.json"
            ),
            "communication/tasks/data/task-detail-by-id/7001": task_payload(),
            "communication/posts/data/post-detail-by-client-uid/uid-1": post_list_item(
                POST, community
            ),
            "core/auth/current-user-data": identity_payload(),
        }
        if path in reads:
            return httpx.Response(200, json=reads[path])
        if match := re.match(r"^communication/settings/post-definition/catalogs/(\d+)/", path):
            entries = {"12": [5, 6], "22": [801, 802]}[match.group(1)]
            items = [{"id": entry, "catalogId": int(match.group(1))} for entry in entries]
            return httpx.Response(200, json={"items": items, "nextPageToken": None})
        writes = {
            "create-comment": "create_post_comment_response.json",
            "create-post/": "create_post_response.json",
            "edit-post/": "edit_post_response.json",
            "execute-post-workflow-operation": "execute_workflow_operation_response.json",
            "edit-post-workflow-screen-data": "edit_workflow_screen_response.json",
        }
        for key, fixture in writes.items():
            if path.startswith(f"{MANAGE}/{key}"):
                return self._write(load_payload(fixture))
        task = {"taskId": 7001, "nextOccToken": 4, "taskData": {"id": 7001, "postId": POST}}
        if path.startswith("communication/tasks/manage/delete-task"):
            return self._write({"postId": POST})
        if path.startswith("communication/tasks/manage/"):
            return self._write(task)
        return httpx.Response(500, json={})


def write_calls(community_id: int = ALLOWED) -> dict[str, dict[str, Any]]:
    return {
        "add_comment": {"post_id": POST, "text": SECRET_COMMENT},
        "create_post": {
            "community_id": community_id,
            "title": SECRET_TITLE,
            "description": SECRET_TEXT,
            "custom_fields": {"3006": SECRET_FIELD, "3015": [5]},
        },
        "edit_post": {
            "post_id": POST,
            "occ_token": 5,
            "title": SECRET_TITLE,
            "description": SECRET_TEXT,
            "custom_fields": {"3009": SECRET_FIELD},
        },
        "execute_workflow_operation": {
            "post_id": POST,
            "operation_id": SCREEN_OP,
            "screen_occ_token": 777,
            "screen_fields": {"6103": SECRET_FIELD},
        },
        "edit_workflow_screen": {
            "post_id": POST,
            "screen_occ_token": 777,
            "screen_fields": {"6103": SECRET_FIELD},
        },
        "create_task": {
            "post_id": POST,
            "title": SECRET_TITLE,
            "description": SECRET_TEXT,
            "expiration": "2026-12-31T18:00:00+01:00",
            "assignee_user_id": 7,
        },
        "edit_task": {"task_id": 7001, "occ_token": 3, "title": SECRET_TITLE},
        "delete_task": {"task_id": 7001},
    }


WRITE_TOOLS = tuple(write_calls())


# La sequenza di ``mixed_writes`` invia undici scritture: con questo tetto la dodicesima è
# rifiutata.
MIXED_WRITES_CAP = 11
MIXED_OUTCOMES = {
    "ok",
    "conflict",
    "unknown_outcome",
    "error",
    "write_not_allowed",
    "write_limit_reached",
}


async def mixed_writes(
    call_tool: Callable[[str, dict[str, Any]], Awaitable[Any]], interacta: WriteInteracta
) -> None:
    """Scritture riuscite, rifiutate e fallite su tutti gli strumenti (18-C13).

    Il server deve avere tutti i gruppi, l'allowlist ``ALLOWED`` e il tetto
    ``MIXED_WRITES_CAP``. Gli argomenti portano i valori riconoscibili ``SECRET_*``.
    """
    await call_tool("get_current_identity", {})
    for tool, arguments in write_calls().items():
        result = await call_tool(tool, arguments)
        assert result.is_error is False, (tool, result.content)
    # I rifiuti dell'allowlist prima di raggiungere il tetto, che è controllato per primo.
    interacta.community_id = OTHER
    for tool, arguments in write_calls(OTHER).items():
        assert (await call_tool(tool, arguments)).is_error is True, tool
    interacta.community_id = ALLOWED
    failures = (
        (httpx.Response(409, json={}), "edit_post"),
        (httpx.ReadTimeout("timed out"), "add_comment"),
        (httpx.Response(403, json={}), "create_task"),
    )
    for failure, tool in failures:
        interacta.failure = failure
        assert (await call_tool(tool, write_calls()[tool])).is_error is True, tool
    interacta.failure = None
    for tool, arguments in write_calls().items():
        assert (await call_tool(tool, arguments)).is_error is True, tool


def log_lines(logs: str, event: str) -> list[dict[str, Any]]:
    """Le righe di log JSON di un evento, dallo standard error catturato."""
    lines = []
    for line in logs.splitlines():
        if f'"{event}"' not in line or not line.lstrip().startswith("{"):
            continue
        lines.append(json.loads(line))
    return lines
