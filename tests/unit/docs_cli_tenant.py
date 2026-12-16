# SPDX-License-Identifier: Apache-2.0
"""Tenant finto per gli esempi della CLI nella documentazione.

Gli esempi di ``docs/usage/cli/`` e ``docs/examples/cli-recipes.md`` mostrano l'output dei
comandi. ``test_docs_cli.py`` li esegue contro questo tenant e confronta l'output: i dati qui
sotto sono quindi quelli che il lettore vede nelle pagine. Nomi, indirizzi e id sono inventati.
"""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable
from typing import Any

import httpx
from api_helpers import load_payload

BASE_URL = "https://interacta.example.it"
API_ROOT = f"{BASE_URL}/portal/api/external/v2/"
STORAGE_URL = "https://storage.example.com/bucket"

_MARIA = {"id": 1042, "firstName": "Maria", "lastName": "Rossi", "caption": "Maria Rossi"}
_LUCA = {"id": 1099, "firstName": "Luca", "lastName": "Bianchi", "caption": "Luca Bianchi"}
_ANNA = {"id": 1107, "firstName": "Anna", "lastName": "Verdi", "caption": "Anna Verdi"}
_USERS = [
    {**_MARIA, "contactEmail": "m.rossi@example.it", "externalId": "HR-1042"},
    {**_LUCA, "contactEmail": "l.bianchi@example.it", "externalId": "HR-1099"},
    {**_ANNA, "contactEmail": "a.verdi@example.it", "externalId": None},
]
_STATES = {
    31: {"id": 31, "name": "Draft", "initState": True, "terminal": False},
    32: {"id": 32, "name": "In review", "initState": False, "terminal": False},
    33: {"id": 33, "name": "Approved", "initState": False, "terminal": True},
}
_TRANSITIONS = [
    {"id": 12, "name": "Approve", "fromState": _STATES[32], "toState": _STATES[33]},
    {"id": 13, "name": "Send back", "fromState": _STATES[32], "toState": _STATES[31]},
]
_COMMUNITIES = [
    {"id": 79, "name": "Safety and procedures", "description": "Procedures and drills."},
    {"id": 85, "name": "Company news", "description": None},
]
_DAY = 86_400_000
_OCTOBER_1 = 1_790_841_600_000  # 2026-10-01T08:00:00Z


def _post(post_id: int, title: str, creator: dict[str, Any], day: int, comments: int) -> dict:
    created = _OCTOBER_1 + day * _DAY
    return {
        "id": post_id,
        "communityId": 79,
        "customId": None,
        "title": title,
        "descriptionPlainText": "In force from January.",
        "descriptionDelta": json.dumps({"ops": [{"insert": "In force from January.\n"}]}),
        "visibility": 2,
        "announcement": False,
        "currentWorkflowState": _STATES[32],
        "customData": {"1411": 226, "1413": True},
        "creatorUser": creator,
        "creationTimestamp": created,
        "publicationTimestamp": created,
        "lastModifyTimestamp": created,
        "lastOperationTimestamp": created,
        "commentsCount": comments,
        "draft": False,
    }


_POSTS = [
    _post(21281, "New badge rules", _LUCA, 12, 0),
    _post(21275, "Evacuation drill: results", _LUCA, 6, 4),
    _post(21269, "Safety procedures Q4", _MARIA, 0, 2),
]
_FIELDS = [
    {
        "id": 1411,
        "name": "column_1411",
        "label": "Procedure type",
        "type": 7,
        "required": True,
        "searchable": True,
        "enumValues": [
            {"id": 226, "label": "Operating procedure", "parentIds": [], "deleted": False},
            {"id": 300, "label": "Emergency plan", "parentIds": [], "deleted": False},
        ],
        "metadata": {},
    },
    {
        "id": 1413,
        "name": "column_1413",
        "label": "Mandatory reading",
        "type": 10,
        "required": False,
        "searchable": True,
        "enumValues": [],
        "metadata": {},
    },
]
_ATTACHMENTS = [
    {
        "id": 9466,
        "name": "report.pdf",
        "contentMimeType": "application/pdf",
        "size": 204_800,
        "type": 1,
    },
    {
        "id": 9470,
        "name": "floor-plan.png",
        "contentMimeType": "image/png",
        "size": 512_000,
        "type": 1,
    },
]
_HASHTAGS = [
    {"id": 301, "name": "drill", "communityId": 79, "deleted": False},
    {"id": 302, "name": "fire-safety", "communityId": 79, "deleted": False},
]
_GROUPS = [
    {"id": 201, "name": "QA", "email": "qa@example.it", "membersCount": 2},
    {"id": 202, "name": "Safety team", "email": "safety@example.it", "membersCount": 5},
]
for _group in _GROUPS:
    _group.update(visible=True, deleted=False)
_ENTRIES = [
    {"id": 100, "catalogId": 5, "label": "Bologna", "externalId": "BO", "parentIds": []},
    {"id": 101, "catalogId": 5, "label": "Imola", "externalId": "IM", "parentIds": []},
]


def _page(items: list[Any]) -> dict[str, Any]:
    return {"items": items, "nextPageToken": None, "totalItemsCount": len(items)}


def _body(request: httpx.Request) -> dict[str, Any]:
    return json.loads(request.content) if request.content else {}


def _comment(comment_id: int, author: dict[str, Any], text: str, day: int) -> dict[str, Any]:
    return {
        "id": comment_id,
        "commentPlainText": text,
        "creatorUser": author,
        "creationTimestamp": _OCTOBER_1 + day * _DAY,
        "deleted": False,
    }


class MissingResourceError(Exception):
    """La risorsa chiesta non esiste nel tenant finto."""


class DocsTenant:
    """Le risposte di Interacta per una pagina: le scritture cambiano le letture successive."""

    def __init__(self) -> None:
        self._posts = {post["id"]: post for post in copy.deepcopy(_POSTS)}
        self._workspace_users = 25
        self._routes: list[tuple[str, str, Callable[..., dict[str, Any]]]] = [
            *self._read_routes(),
            *self._write_routes(),
        ]

    def respond(self, request: httpx.Request) -> httpx.Response:
        """Un percorso o una risorsa sconosciuti rispondono ``404``, come Interacta."""
        url = str(request.url)
        if url.startswith(STORAGE_URL):
            return httpx.Response(204)
        path = url.removeprefix(API_ROOT).split("?")[0]
        for method, pattern, handler in self._routes:
            if request.method == method and (match := re.fullmatch(pattern, path)):
                try:
                    return httpx.Response(200, json=handler(request, *match.groups()))
                except MissingResourceError:
                    break
        return httpx.Response(404, json={"message": "Not found"})

    # --- Letture --------------------------------------------------------------------------

    def _read_routes(self) -> list[tuple[str, str, Callable[..., dict[str, Any]]]]:
        posts = "communication/posts/data"
        manage = "communication/posts/manage"
        settings = "communication/settings"
        return [
            (
                "GET",
                "core/auth/current-user-data",
                lambda _: load_payload("current_user_data_response.json"),
            ),
            ("GET", f"{settings}/communities", lambda _: {"communities": _COMMUNITIES}),
            ("GET", f"{settings}/communities/79/post-definition", self._definition),
            (
                "POST",
                f"{settings}/post-definition/catalogs/5/entries",
                lambda _: _page(_ENTRIES),
            ),
            ("POST", "admin/data/communities/79/hashtags", lambda _: _page(_HASHTAGS)),
            ("POST", f"{posts}/list/community/79", self._list_posts),
            ("GET", rf"{posts}/post-detail-by-id/(\d+)", lambda _, post_id: self._post(post_id)),
            ("GET", rf"{posts}/post-capabilities/\d+", self._capabilities),
            (
                "POST",
                rf"{posts}/comments-list/\d+",
                lambda _: _page(
                    [
                        _comment(5501, _LUCA, "Clear, thank you!", 1),
                        _comment(5502, _MARIA, "The floor plan is attached.", 2),
                    ]
                ),
            ),
            ("GET", rf"{manage}/post-data-for-edit/(\d+)", self._post_form),
            ("GET", f"{manage}/event-post-data-for-edit/21290", self._event_form),
            (
                "POST",
                r"communication/attachments/data/posts/\d+/attachments-list",
                lambda _: _page(_ATTACHMENTS),
            ),
            ("GET", r"communication/tasks/data/task-detail-by-id/(\d+)", self._task),
            ("POST", "admin/data/users", self._list_users),
            ("GET", "admin/manage/users/1107/edit", self._user_form),
            ("POST", "admin/data/groups", lambda _: _page(_GROUPS)),
            ("POST", "admin/data/groups/201/members", lambda _: _page(_USERS[:2])),
            (
                "GET",
                "admin/manage/groups/201/edit",
                lambda _: {**_GROUPS[0], "occToken": 5, "members": _USERS[:2]},
            ),
            ("GET", "admin/manage/workspaces/88/edit", self._workspace),
        ]

    def _post(self, post_id: str) -> dict[str, Any]:
        if int(post_id) not in self._posts:
            raise MissingResourceError
        return self._posts[int(post_id)]

    def _list_posts(self, request: httpx.Request) -> dict[str, Any]:
        filters = _body(request)["communityPostFilters"]
        posts = list(self._posts.values())
        if title := filters.get("title"):
            posts = [post for post in posts if title in post["title"]]
        if states := filters.get("currentWorkflowStatusIds"):
            posts = [post for post in posts if post["currentWorkflowState"]["id"] in states]
        for wanted in filters.get("postFieldFilters") or []:
            key = str(wanted["columnId"])
            posts = [post for post in posts if post["customData"][key] in wanted["parameters"]]
        return _page(posts)

    def _post_form(self, _: httpx.Request, post_id: str) -> dict[str, Any]:
        post = self._post(post_id)
        keys = ("title", "descriptionDelta", "descriptionPlainText", "visibility", "customData")
        return {"contentData": {key: post[key] for key in keys}, "occToken": 5, "communityId": 79}

    def _event_form(self, _: httpx.Request) -> dict[str, Any]:
        form = load_payload("event_post_for_edit_response.json")
        form["customId"] = None
        form["contentData"]["title"] = "Quarterly review"
        form["contentData"]["event"]["location"] = "Room A"
        return form

    def _capabilities(self, _: httpx.Request) -> dict[str, Any]:
        return {
            **load_payload("get_post_capabilities_response.json"),
            "canModify": True,
            "canDelete": True,
            "canEditAttachments": True,
            "workflowPermittedOperations": _TRANSITIONS,
        }

    def _definition(self, _: httpx.Request) -> dict[str, Any]:
        return {
            "communityId": 79,
            "titleEnabled": 1,
            "descriptionEnabled": 1,
            "customFieldsEnabled": True,
            "fieldDefinitions": _FIELDS,
            "hashtags": [],
            "workflowDefinition": {
                "id": 3,
                "title": "Approval",
                "empty": False,
                "screenFieldMetadatas": [],
                "states": list(_STATES.values()),
                "transitions": _TRANSITIONS,
            },
        }

    def _task(self, _: httpx.Request, task_id: str) -> dict[str, Any]:
        return {
            **load_payload("get_task_detail_response.json"),
            "id": int(task_id),
            "title": "Update the floor plan",
            "descriptionPlainText": "The east stairs moved.",
            "descriptionDelta": json.dumps({"ops": [{"insert": "The east stairs moved.\n"}]}),
            "assigneeUser": {"id": 1099, "name": "Luca Bianchi"},
            "expiration": {
                "zonedDatetime": "2026-12-31T18:00:00+01:00",
                "localDatetime": "2026-12-31T18:00:00",
                "timezone": "Europe/Rome",
            },
            "state": 0,
            "attachmentsCount": 0,
            "creationTimestamp": _OCTOBER_1,
        }

    def _list_users(self, request: httpx.Request) -> dict[str, Any]:
        body = _body(request)
        users = _USERS
        if text := body.get("fullTextFilter"):
            users = [user for user in users if text in str(user["contactEmail"])]
        if body.get("lastAccessTimestampTo"):
            users = [user for user in users if user["id"] == _ANNA["id"]]
        return _page(users)

    def _user_form(self, _: httpx.Request) -> dict[str, Any]:
        form = load_payload("get_user_for_edit_response.json")
        return {**form, "firstname": "Anna", "lastname": "Verdi", "externalId": None}

    def _workspace(self, _: httpx.Request) -> dict[str, Any]:
        form = load_payload("get_workspace_for_edit_response.json")
        return {**form, "memberUsersCount": self._workspace_users}

    # --- Scritture ------------------------------------------------------------------------

    def _write_routes(self) -> list[tuple[str, str, Callable[..., dict[str, Any]]]]:
        manage = "communication/posts/manage"
        tasks = "communication/tasks/manage"
        return [
            (
                "POST",
                "core/auth/create-access-token-by-service-account",
                lambda _: {"accessToken": "eyJhbGciOiJub25lIn0.eyJleHAiOjQxMDI0NDQ4MDB9.fake"},
            ),
            ("GET", "core/storage/upload-new-attachment", self._upload_ticket),
            ("POST", "core/storage/upload-new-attachment", self._upload_ticket),
            ("POST", f"{manage}/create-post/79", self._create_post),
            ("PUT", rf"{manage}/edit-post(?:-custom-data)?/(\d+)/5", self._edit_post),
            ("POST", f"{manage}/create-event-post/79", self._create_post),
            ("PUT", rf"{manage}/edit-event-post/(21290)/5", self._edit_event),
            ("PUT", f"{manage}/post-event/21290/partecipate", lambda _: {}),
            (
                "POST",
                rf"{manage}/create-comment/\d+",
                lambda request: {
                    "comment": _comment(5503, _MARIA, _body(request)["comment"], 14),
                },
            ),
            ("DELETE", rf"{manage}/delete-post/(\d+)", self._delete_post),
            (
                "POST",
                rf"{manage}/execute-post-workflow-operation/(\d+)/12",
                self._approve,
            ),
            ("PUT", rf"{manage}/edit-post-attachments/(\d+)", self._edit_attachments),
            ("POST", rf"{tasks}/create-task/(\d+)", self._create_task),
            ("PUT", f"{tasks}/edit-task/7002/3", self._edit_task),
            ("DELETE", f"{tasks}/delete-task/7002", lambda _: {"postId": 21269}),
            (
                "POST",
                "admin/manage/users",
                lambda _: {**load_payload("create_user_response.json"), "userId": 1120},
            ),
            ("PUT", "admin/manage/users/1107", lambda _: {"nextOccToken": 43}),
            ("PUT", "admin/manage/groups/members", self._edit_members),
            (
                "POST",
                "admin/manage/catalogs/5/entries",
                lambda _: {
                    "entry": {"id": 102, "catalogId": 5, "label": "Faenza", "externalId": "FA"},
                    "occToken": 1,
                },
            ),
            ("PUT", r"admin/manage/workspaces/88/\d+", self._edit_workspace),
        ]

    def _upload_ticket(self, _: httpx.Request) -> dict[str, Any]:
        return {
            "contentRef": "4af991d23a3e0b5c",
            "uploadUrl": STORAGE_URL,
            "uploadMultipartRequestBodyParams": {"key": "temporary-uploads/4af991d23a3e0b5c"},
            "temporaryDownloadUrl": f"{STORAGE_URL}/4af991d23a3e0b5c?Signature=…",
        }

    def _create_post(self, request: httpx.Request) -> dict[str, Any]:
        post = {**_post(21290, "", _MARIA, 14, 0), "currentWorkflowState": _STATES[31]}
        self._posts[21290] = {**post, **self._sent(request, post)}
        return {"postId": 21290, "nextOccToken": 1, "postData": self._posts[21290]}

    def _edit_post(self, request: httpx.Request, post_id: str) -> dict[str, Any]:
        post = self._post(post_id)
        post.update(self._sent(request, post))
        return {"postId": int(post_id), "nextOccToken": 6, "postData": post}

    def _edit_event(self, request: httpx.Request, post_id: str) -> dict[str, Any]:
        post = {**_post(int(post_id), "", _MARIA, 14, 0), "currentWorkflowState": None}
        return {"nextOccToken": 6, "postData": {**post, **self._sent(request, post)}}

    @staticmethod
    def _sent(request: httpx.Request, post: dict[str, Any]) -> dict[str, Any]:
        sent = {key: value for key, value in _body(request).items() if key in post}
        if "customData" in sent:
            sent["customData"] = {**post["customData"], **sent["customData"]}
        return sent

    def _delete_post(self, _: httpx.Request, post_id: str) -> dict[str, Any]:
        del self._posts[int(post_id)]
        return {"postId": int(post_id)}

    def _approve(self, _: httpx.Request, post_id: str) -> dict[str, Any]:
        self._post(post_id)["currentWorkflowState"] = _STATES[33]
        return {
            "newCurrentState": _STATES[33],
            "newCurrentWorkflowPermittedOperations": [],
            "newCanEditWorkflowScreenData": False,
            "postDataHasChanged": True,
        }

    def _edit_attachments(self, request: httpx.Request, post_id: str) -> dict[str, Any]:
        body = _body(request)
        return {
            "postId": int(post_id),
            "addedAttachments": [
                {"id": 9481, "name": item["name"]} for item in body.get("addAttachments") or []
            ],
            "updatedAttachments": [
                {"id": item["attachmentId"], "name": item["name"]}
                for item in body.get("updateAttachments") or []
            ],
            "removedAttachmentIds": body.get("removeAttachmentIds") or [],
        }

    def _create_task(self, request: httpx.Request, post_id: str) -> dict[str, Any]:
        return {**self._edit_task(request, int(post_id)), "nextOccToken": 1}

    def _edit_task(self, request: httpx.Request, post_id: int = 21269) -> dict[str, Any]:
        body = _body(request)
        task = {**self._task(request, "7002"), "postId": post_id}
        task.update(title=body["title"], priority=body.get("priority"))
        return {"taskId": 7002, "nextOccToken": 4, "taskData": task}

    def _edit_members(self, request: httpx.Request) -> dict[str, Any]:
        change = _body(request)["groupMembers"][0]
        added, removed = change.get("addUserIds") or [], change.get("deleteUserIds") or []
        count = _GROUPS[0]["membersCount"] + len(added) - len(removed)
        group = {**_GROUPS[0], "membersCount": count, "occToken": change["occToken"] + 1}
        return {"successGroups": [group], "concurrencyErrorGroups": []}

    def _edit_workspace(self, request: httpx.Request) -> dict[str, Any]:
        self._workspace_users += 1
        return self._workspace(request)
