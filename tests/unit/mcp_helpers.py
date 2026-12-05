# SPDX-License-Identifier: Apache-2.0
"""Helper condivisi dai test del server MCP (spec 11).

Nessuna rete e nessun browser: Interacta è simulata con ``respx``, la sessione Google sta nel
``MemoryKeychain`` di ``google_fakes``, il server si esercita con il ``Client`` in memoria di
fastmcp.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import jwt
import respx
from api_helpers import BASE_URL, load_payload
from fastmcp import Client
from google_fakes import CLIENT_ID, MemoryKeychain, save_session, token_response

from pynteracta import google_oauth, mcp_server

TENANT = "https://api.example.com"
SA_KEY = Path(__file__).resolve().parent.parent / "fixtures" / "sa_key.json"
SA_PROFILE = "sa"
GOOGLE_PROFILE = "google"

SA_TOKEN_URL = f"{BASE_URL}/core/auth/create-access-token-by-service-account"
GOOGLE_EXCHANGE_URL = (
    f"{TENANT}/portal/api/core/auth/create-access-token-by-google-oauth2-access-token-credentials"
)
IDENTITY_URL = f"{BASE_URL}/core/auth/current-user-data"

# Valori finti e riconoscibili, cercati nei test dei log (11-C38).
PERSON_NAME = "Mario Rossi"
# La caption è la riga sotto il nome (spesso l'ufficio), mai il nome: diversa apposta.
PERSON_CAPTION = "Ufficio-riservato-uno"
PERSON_EMAIL = "mario.rossi@example.org"
TITLE = "Titolo-riservato-uno"
TEXT = "Testo-riservato-uno"


def write_config(tmp_path: Path, *, current: str = SA_PROFILE, extra: str = "") -> Path:
    """Scrive un ``config.toml`` con un profilo service account e uno ``google_oauth2``."""
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        f'current_profile = "{current}"\n\n'
        f"[profiles.{SA_PROFILE}]\n"
        f'base_url = "{TENANT}"\n'
        f'service_account_key = "{SA_KEY.as_posix()}"\n'
        'token_cache = "memory"\n\n'
        f"[profiles.{GOOGLE_PROFILE}]\n"
        f'base_url = "{TENANT}"\n'
        'auth_method = "google_oauth2"\n'
        f'google_client_id = "{CLIENT_ID}"\n'
        'token_cache = "memory"\n' + extra,
        encoding="utf-8",
    )
    return config_file


def fresh_jwt(seconds: int = 3600) -> str:
    """Un token Interacta finto, valido per ``seconds`` secondi."""
    exp = int((datetime.now(tz=UTC) + timedelta(seconds=seconds)).timestamp())
    return jwt.encode({"sub": "user", "exp": exp}, "not-a-secret", algorithm="HS256")


def mock_sa_token() -> respx.Route:
    """Rotta del token del service account."""
    return respx.post(SA_TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"accessToken": fresh_jwt()})
    )


def mock_google_exchange() -> respx.Route:
    """Rotta dello scambio del token Google con quello di Interacta."""
    return respx.post(GOOGLE_EXCHANGE_URL).mock(
        return_value=httpx.Response(200, json={"accessToken": fresh_jwt()})
    )


def identity_payload() -> dict[str, Any]:
    """Identità corrente con la persona riconoscibile dei fixture."""
    payload = load_payload("current_user_data_response.json")
    payload["userData"].update(
        {
            "firstName": "Mario",
            "lastName": "Rossi",
            "caption": PERSON_CAPTION,
            "contactEmail": PERSON_EMAIL,
        }
    )
    return payload


def mock_identity() -> respx.Route:
    """Rotta dell'identità corrente."""
    return respx.get(IDENTITY_URL).mock(return_value=httpx.Response(200, json=identity_payload()))


def text_of(result: Any) -> str:
    """Il testo di un risultato di strumento (i blocchi di testo concatenati)."""
    return "".join(getattr(block, "text", "") for block in result.content)


def data_of(result: Any) -> Any:
    """Il contenuto strutturato di un risultato riuscito; fallisce il test se è un errore."""
    assert result.is_error is False, text_of(result)
    return result.structured_content


def body_of(route: respx.Route, index: int = 0) -> Any:
    """Il corpo JSON della richiesta ``index`` ricevuta da una rotta."""
    return json.loads(route.calls[index].request.content)


@asynccontextmanager
async def connect(
    tmp_path: Path, profile: str = SA_PROFILE, *, writes: bool = False
) -> AsyncIterator[Client[Any]]:
    """Un ``Client`` in memoria collegato a un server costruito sul profilo indicato."""
    server = mcp_server.build_server(
        profile, enable_task_writes=writes, config_file=write_config(tmp_path)
    )
    async with Client(server) as client:
        yield client


async def call(client: Client[Any], name: str, arguments: dict[str, Any] | None = None) -> Any:
    """Chiama uno strumento senza sollevare sugli errori di strumento."""
    return await client.call_tool(name, arguments or {}, raise_on_error=False)


def mock_google_session(kc: MemoryKeychain) -> respx.Route:
    """Sessione salvata per il profilo ``google`` più rinnovo, scambio e identità riusciti."""
    save_session(kc, GOOGLE_PROFILE)
    route = respx.post(google_oauth.TOKEN_URL).mock(return_value=token_response(refresh_token=None))
    mock_google_exchange()
    return route


POSTS_DATA = f"{BASE_URL}/communication/posts/data"
COMMUNITIES = f"{BASE_URL}/communication/settings/communities"
CREATED_MS = 1748000000000  # 2025-05-23T13:33:20+02:00 a Roma
MODIFIED_MS = 1760000000000  # 2025-10-09T10:53:20+02:00 a Roma
CREATED_ISO = "2025-05-23T13:33:20+02:00"
MODIFIED_ISO = "2025-10-09T10:53:20+02:00"
PERSON = {"id": 7, "name": PERSON_NAME, "email": PERSON_EMAIL}


def person_payload(user_id: int = 7) -> dict[str, Any]:
    """Un ``UserDTO`` con la persona riconoscibile dei fixture."""
    return {
        "id": user_id,
        "firstName": "Mario",
        "lastName": "Rossi",
        "caption": PERSON_CAPTION,
        "contactEmail": PERSON_EMAIL,
        "accountPhotoUrl": "https://cdn.example/photo.png",
        "externalId": "EXT-7",
    }


def post_list_item(post_id: int = 501, community_id: int = 10) -> dict[str, Any]:
    """Un elemento di elenco dei post, con titolo e testo riconoscibili."""
    return {
        "id": post_id,
        "communityId": community_id,
        "title": TITLE,
        "descriptionPlainText": TEXT,
        "descriptionDelta": '{"ops":[{"insert":"' + TEXT + '"}]}',
        "currentWorkflowState": {"id": 31, "name": "Aperto", "initState": True},
        "creatorUser": person_payload(),
        "creationTimestamp": CREATED_MS,
        "lastModifyTimestamp": MODIFIED_MS,
        "mainAttachment": {"temporaryContentViewLink": "https://cdn.example/secret-link"},
        "attachmentsCount": 1,
        "commentsCount": 2,
        "tasksCount": 3,
    }


def post_summary_expected(post_id: int = 501, community_id: int = 10) -> dict[str, Any]:
    """La riduzione attesa di :func:`post_list_item`."""
    return {
        "id": post_id,
        "community_id": community_id,
        "title": TITLE,
        "author": PERSON,
        "created_at": CREATED_ISO,
        "modified_at": MODIFIED_ISO,
        "workflow_state": {"id": 31, "name": "Aperto"},
        "comments_count": 2,
        "tasks_count": 3,
        "attachments_count": 1,
        "web_url": f"{TENANT}/portal/post/{post_id}",
    }


TASKS = f"{BASE_URL}/communication/tasks"
CATALOG_ENTRIES = (
    f"{BASE_URL}/communication/settings/post-definition/catalogs/{{catalog_id}}/entries"
)
ATTACHMENTS = f"{BASE_URL}/communication/attachments/data/posts/{{post_id}}/attachments-list"
TASK_TITLE = "Titolo-riservato-task"
TASK_TEXT = "Testo-riservato-task"
COMMENT_TEXT = "Testo-riservato-commento"
EXPIRATION_ISO = "2026-06-30T23:59:59+02:00"


def task_payload(task_id: int = 7001, post_id: int = 501, occ_token: int = 3) -> dict[str, Any]:
    """Il dettaglio di un task, con titolo, testo e persone riconoscibili."""
    return {
        "id": task_id,
        "postId": post_id,
        "title": TASK_TITLE,
        "descriptionDelta": '{"ops":[{"insert":"' + TASK_TEXT + '"}]}',
        "descriptionPlainText": TASK_TEXT,
        "expiration": {
            "zonedDatetime": EXPIRATION_ISO,
            "localDatetime": "2026-06-30T23:59:59",
            "timezone": "Europe/Rome",
        },
        "priority": 2,
        "state": 1,
        "assigneeUser": person_payload(7),
        "assigneeGroup": None,
        "subTasks": [{"id": 801, "description": "Testo-riservato-sottotask", "state": 1}],
        "watcherUsers": [person_payload(8)],
        "watcherGroups": [],
        "occToken": occ_token,
    }


def history_payload(next_token: str | None = "cursor-2") -> dict[str, Any]:
    """Una pagina di storia: un evento di modifica e uno che coinvolge due task."""
    return {
        "items": [
            {
                "id": 1,
                "timestamp": CREATED_MS,
                "typeId": 2,
                "typeDescription": "Modifica post",
                "postCurrentTitle": TITLE,
                "authorUser": person_payload(7),
                "targetUser": None,
                "notes": TEXT,
            },
            {
                "id": 2,
                "timestamp": MODIFIED_MS,
                "typeId": 30,
                "typeDescription": "Task creati",
                "authorUser": person_payload(7),
                "targetUser": person_payload(8),
                "tasks": [
                    {"id": 7001, "title": TASK_TITLE, "description": TASK_TEXT, "state": 1},
                    {"id": 7002, "title": "Titolo-riservato-task-due", "state": 2},
                ],
            },
        ],
        "nextPageToken": next_token,
    }


def comments_payload(next_token: str | None = "cursor-2") -> dict[str, Any]:
    """Una pagina di commenti."""
    return {
        "items": [
            {
                "id": 91,
                "commentPlainText": COMMENT_TEXT,
                "commentDelta": '{"ops":[{"insert":"' + COMMENT_TEXT + '"}]}',
                "creatorUser": person_payload(7),
                "creationTimestamp": CREATED_MS,
                "attachments": [{"temporaryContentViewLink": "https://cdn.example/secret-link"}],
            }
        ],
        "nextPageToken": next_token,
    }


def attachments_payload(next_token: str | None = "cursor-2") -> dict[str, Any]:
    """Una pagina di allegati, con i link temporanei che non devono uscire."""
    links = {
        f"temporaryContent{suffix}Link": "https://cdn.example/secret-link"
        for suffix in ("View", "Download", "PreviewImage", "PreviewImageHiRes")
    }
    return {
        "items": [
            {
                **links,
                "contentRef": "storage/ref/secret-link",
                "id": 61,
                "name": "verbale.pdf",
                "contentMimeType": "application/pdf",
                "size": 2048,
                "creatorUser": person_payload(7),
                "creationTimestamp": CREATED_MS,
                "attachmentEntityType": 2,
                "taskId": 7001,
                "drive": {"webViewLink": "https://drive.example/secret-link"},
            },
            {
                "id": 62,
                "name": "foto.png",
                "contentMimeType": "image/png",
                "size": 10,
                "creationTimestamp": CREATED_MS,
                "attachmentEntityType": 1,
            },
        ],
        "nextPageToken": next_token,
    }


def catalog_entries_payload(next_token: str | None = "cursor-2") -> dict[str, Any]:
    """Una pagina di voci di catalogo."""
    return {
        "items": [
            {"id": 89, "catalogId": 55, "label": "Ufficio tecnico", "externalId": "UT"},
            {"id": 90, "catalogId": 55, "label": "Ufficio tributi", "externalId": None},
        ],
        "nextPageToken": next_token,
    }


# Una chiamata valida per ciascuno dei 15 strumenti, sulle rotte di ``mock_all_tools``.
ALL_TOOL_CALLS: list[tuple[str, dict[str, Any]]] = [
    ("get_current_identity", {}),
    ("list_communities", {}),
    ("get_community", {"community_id": 10}),
    ("get_post_definition", {"community_id": 10}),
    (
        "search_posts",
        {
            "community_id": 10,
            "text": TEXT,
            "title": TITLE,
            "field_filters": [{"field_id": 1459, "type_id": 1, "parameters": [5]}],
        },
    ),
    ("list_global_stream", {}),
    ("get_post", {"post_id": 501}),
    ("list_post_history", {"post_id": 501}),
    ("list_post_comments", {"post_id": 501}),
    ("list_post_attachments", {"post_id": 501}),
    ("list_catalog_entries", {"catalog_id": 55, "label": "Ufficio"}),
    ("get_task", {"task_id": 7001}),
    ("get_post_capabilities", {"post_id": 501}),
    (
        "create_task",
        {
            "post_id": 501,
            "title": TASK_TITLE,
            "description": TASK_TEXT,
            "expiration": "2026-12-31T18:00:00+01:00",
            "assignee_user_id": 7,
        },
    ),
    ("edit_task", {"task_id": 7001, "occ_token": 3, "title": TASK_TITLE, "description": TASK_TEXT}),
    ("delete_task", {"task_id": 7001}),
]


def mock_all_tools() -> dict[str, respx.Route]:
    """Le rotte di Interacta che servono a ``ALL_TOOL_CALLS``, tutte con risposte riuscite."""

    def ok(payload: dict[str, Any]) -> httpx.Response:
        return httpx.Response(200, json=payload)

    posts = {"items": [post_list_item(501)], "nextPageToken": "cursor-2"}
    detail = {**post_list_item(501), "customData": {"1459": TEXT}, "hashtags": []}
    written = {
        "taskId": 7001,
        "nextOccToken": 4,
        "taskData": {"id": 7001, "postId": 501, "title": TASK_TITLE, "description": TASK_TEXT},
    }
    communities = {"communities": [{"id": 10, "name": "Engineering"}]}
    community = {"community": {"id": 10, "name": "Engineering", "creatorUser": person_payload()}}
    return {
        "identity": mock_identity(),
        "communities": respx.get(f"{COMMUNITIES}/view-post").mock(return_value=ok(communities)),
        "community": respx.get(f"{COMMUNITIES}/10/details").mock(return_value=ok(community)),
        "definition": respx.get(f"{COMMUNITIES}/10/post-definition").mock(
            return_value=ok(load_payload("post_definition.json"))
        ),
        "search": respx.post(f"{POSTS_DATA}/list/community/10").mock(return_value=ok(posts)),
        "stream": respx.post(f"{POSTS_DATA}/global-stream").mock(return_value=ok(posts)),
        "post": respx.get(f"{POSTS_DATA}/post-detail-by-id/501").mock(return_value=ok(detail)),
        "history": respx.post(f"{POSTS_DATA}/history-list/501").mock(
            return_value=ok(history_payload())
        ),
        "comments": respx.post(f"{POSTS_DATA}/comments-list/501").mock(
            return_value=ok(comments_payload())
        ),
        "attachments": respx.post(ATTACHMENTS.format(post_id=501)).mock(
            return_value=ok(attachments_payload())
        ),
        "entries": respx.post(CATALOG_ENTRIES.format(catalog_id=55)).mock(
            return_value=ok(catalog_entries_payload())
        ),
        "capabilities": respx.get(f"{POSTS_DATA}/post-capabilities/501").mock(
            return_value=ok(load_payload("get_post_capabilities_response.json"))
        ),
        "task": respx.get(f"{TASKS}/data/task-detail-by-id/7001").mock(
            return_value=ok(task_payload())
        ),
        "create": respx.post(f"{TASKS}/manage/create-task/501").mock(return_value=ok(written)),
        "edit": respx.put(f"{TASKS}/manage/edit-task/7001/3").mock(return_value=ok(written)),
        "delete": respx.delete(f"{TASKS}/manage/delete-task/7001").mock(
            return_value=ok({"postId": 501})
        ),
    }
