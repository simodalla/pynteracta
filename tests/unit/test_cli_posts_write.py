# SPDX-License-Identifier: Apache-2.0
"""CLI: comandi di scrittura dei post (spec 03)."""

from __future__ import annotations

import json
import pathlib
from typing import NamedTuple

import httpx
import pytest
import respx
from api_helpers import load_payload, mock_json
from typer.testing import CliRunner

from pynteracta.cli import app
from pynteracta.cli.posts_write import (
    copy_base,
    edit_base,
    merge_custom_data,
    screen_base,
    to_write_value,
    to_write_values,
)
from pynteracta.models.facade.posts_write import PostForCopy, PostForEdit, WorkflowScreen

_COMMUNITY_ID = 79
_POST_ID = 21269
_OCC_TOKEN = 5
_EXIT_CONFIG = 2
_EXIT_VALIDATION = 6
_HTTP_400 = 400

BASE_ENV = {"PYNTERACTA_BASE_URL": "https://api.example.com"}

_MANAGE = "communication/posts/manage"
_CREATE_PATH = f"{_MANAGE}/create-post/{_COMMUNITY_ID}"
_COMMENT_PATH = f"{_MANAGE}/create-comment/{_POST_ID}"
_FOR_CREATE_PATH = f"{_MANAGE}/post-data-for-create/{_COMMUNITY_ID}"
_FOR_EDIT_PATH = f"{_MANAGE}/post-data-for-edit/{_POST_ID}"
_FOR_COPY_PATH = f"{_MANAGE}/post-data-for-copy/{_POST_ID}"
_EDIT_PATH = f"{_MANAGE}/edit-post/{_POST_ID}/{_OCC_TOKEN}"
_CUSTOM_DATA_PATH = f"{_MANAGE}/edit-post-custom-data/{_POST_ID}/{_OCC_TOKEN}"
_COPY_PATH = f"{_MANAGE}/copy-post/{_POST_ID}/{_OCC_TOKEN}"
_EXIT_GENERIC = 1
_SCREEN_PATH = f"{_MANAGE}/post-workflow-screen-data-for-edit/{_POST_ID}"
_EXECUTE_PATH = f"{_MANAGE}/execute-post-workflow-operation/{_POST_ID}/12"
_EDIT_SCREEN_PATH = f"{_MANAGE}/edit-post-workflow-screen-data/{_POST_ID}/3"
_API_ROOT = "https://api.example.com/portal/api/external/v2"
_SCREEN_WRITE = {"5": "a", "6": 1, "5233": [8341], "5237": [3872]}
_WATCHERS_PATH = f"{_MANAGE}/edit-post-watchers/{_POST_ID}"
_DETAIL_PATH = f"communication/posts/data/post-detail-by-id/{_POST_ID}"
_DEFINITION_PATH = f"communication/settings/communities/{_COMMUNITY_ID}/post-definition"
_EXIT_PERMISSION = 4
_EXIT_SERVER = 8
_HTTP_403 = 403
_HTTP_500 = 500
_POST_TITLE = "Aggiornamento procedure sicurezza Q2 2026"
_EXIT_NOT_FOUND = 5
_EXIT_CONFLICT = 9
_HTTP_404 = 404
_HTTP_409 = 409
_CONFLICT_MESSAGE = f"Post {_POST_ID} changed since it was read: fetch it again and retry"
_READ_CONTENT = load_payload("post_for_edit_response.json")["contentData"]
_READ_BASE = {
    "title": _READ_CONTENT["title"],
    "description": _READ_CONTENT["descriptionDelta"],
    "descriptionFormat": 1,
    "customData": {"1411": 226, "1413": True, "2003": [89]},
    "visibility": 1,
}


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def _sent_body(route: respx.Route, index: int = 0) -> dict:  # type: ignore[type-arg]
    return json.loads(route.calls[index].request.content)  # type: ignore[no-any-return]


def _mock_definition(*readonly: int, status: int = 200) -> respx.Route:
    """La definizione della community del post, con i campi ``readonly`` indicati."""
    fields = [
        {"id": field_id, "label": label, "type": 6, "readonly": field_id in readonly}
        for field_id, label in ((1411, "Tipologia"), (1412, "Ticket"), (1413, "Urgente"))
    ]
    payload = {"communityId": _COMMUNITY_ID, "fieldDefinitions": fields}
    return mock_json("GET", _DEFINITION_PATH, payload, status=status)


def _mock_detail(community_id: int | None = _COMMUNITY_ID, *, status: int = 200) -> respx.Route:
    """Il dettaglio del post, da cui la copia ricava la community."""
    payload = {"id": _POST_ID, "communityId": community_id, "title": _POST_TITLE}
    return mock_json("GET", _DETAIL_PATH, payload, status=status)


def _mock_read(path: str, payload: dict, *readonly: int) -> respx.Route:  # type: ignore[type-arg]
    """La rilettura del post e la definizione della sua community."""
    _mock_definition(*readonly)
    if path == _FOR_COPY_PATH:
        _mock_detail()
    return mock_json("GET", path, payload)


# criterio: 03-C18
@pytest.mark.parametrize(
    "command",
    [
        "create",
        "comment",
        "get-for-create",
        "get-for-edit",
        "get-for-copy",
        "edit",
        "edit-custom-data",
        "copy",
        "edit-watchers",
        "edit-attachments",
        "delete",
        "mark-erasable",
        "workflow-screen",
        "workflow-execute",
        "workflow-edit-screen",
    ],
)
def test_posts_help_lists_write_commands(runner: CliRunner, command: str) -> None:
    result = runner.invoke(app, ["posts", "--help"], env=BASE_ENV)
    assert result.exit_code == 0
    assert command in result.output


class TestPostsCreate:
    # criterio: 03-C18
    @respx.mock
    def test_flags_and_json_merge_flags_win(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        route = mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        body_file = tmp_path / "body.json"
        body_file.write_text(json.dumps({"title": "X", "visibility": 1}), encoding="utf-8")
        result = runner.invoke(
            app,
            [
                "posts", "create", str(_COMMUNITY_ID),
                "--title", "T",
                "--description", "D",
                "--custom-data", "1411=226",
                "--watcher-user", "7",
                "--announcement",
                "--json", str(body_file),
            ],
            env=BASE_ENV,
        )  # fmt: skip
        assert result.exit_code == 0, result.output
        assert route.call_count == 1
        assert _sent_body(route) == {
            "announcement": True,
            "title": "T",
            "description": "D",
            "descriptionFormat": 2,
            "customData": {"1411": 226},
            "watcherUserIds": [7],
            "visibility": 1,
        }

    # criterio: 03-C18
    @respx.mock
    def test_announcement_false_by_default(self, runner: CliRunner) -> None:
        route = mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        result = runner.invoke(
            app, ["posts", "create", str(_COMMUNITY_ID), "--title", "T"], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        assert _sent_body(route) == {"announcement": False, "title": "T"}

    # criterio: 03-C18
    @respx.mock
    def test_json_custom_data_merged_with_flags(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        route = mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        body_file = tmp_path / "body.json"
        body_file.write_text(json.dumps({"customData": {"1411": 1, "1412": "a"}}), "utf-8")
        result = runner.invoke(
            app,
            [
                "posts", "create", str(_COMMUNITY_ID),
                "--custom-data", "1411=226",
                "--json", str(body_file),
            ],
            env=BASE_ENV,
        )  # fmt: skip
        assert result.exit_code == 0, result.output
        assert _sent_body(route)["customData"] == {"1411": 226, "1412": "a"}

    # criterio: 03-C18
    @respx.mock
    def test_scheduled_publication_default_timezone(self, runner: CliRunner) -> None:
        route = mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        result = runner.invoke(
            app,
            [
                "posts", "create", str(_COMMUNITY_ID),
                "--draft",
                "--scheduled-publication", "2026-12-31T18:00",
                "--workflow-init-state", "31",
                "--client-uid", "uid-1",
            ],
            env=BASE_ENV,
        )  # fmt: skip
        assert result.exit_code == 0, result.output
        assert _sent_body(route) == {
            "announcement": False,
            "draft": True,
            "scheduledPublication": {"datetime": "2026-12-31T18:00:00", "timezone": "Europe/Rome"},
            "workflowInitStateId": 31,
            "clientUid": "uid-1",
        }

    # criterio: 03-C18
    @respx.mock
    def test_custom_data_bad_token_exits_2(self, runner: CliRunner) -> None:
        route = mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        result = runner.invoke(
            app,
            ["posts", "create", str(_COMMUNITY_ID), "--custom-data", "1411"],
            env=BASE_ENV,
        )
        assert result.exit_code == _EXIT_CONFIG
        assert route.call_count == 0

    # Caratterizzazione (04-T02): un corpo --json non valido esce con 2 prima di ogni richiesta.
    # criterio: 04-C11
    @respx.mock
    def test_invalid_json_body_exits_2_without_requests(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        route = mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        body_file = tmp_path / "body.json"
        body_file.write_text(json.dumps({"bogus": 1}), encoding="utf-8")
        result = runner.invoke(
            app,
            ["posts", "create", str(_COMMUNITY_ID), "--json", str(body_file)],
            env=BASE_ENV,
        )
        assert result.exit_code == _EXIT_CONFIG
        assert "bogus" in result.output
        assert route.call_count == 0
        assert len(respx.calls) == 0

    # criterio: 03-C16
    @respx.mock
    def test_validation_error_exits_6_with_body(self, runner: CliRunner) -> None:
        route = mock_json(
            "POST",
            _CREATE_PATH,
            load_payload("custom_field_validation_error_response.json"),
            status=_HTTP_400,
        )
        result = runner.invoke(
            app,
            ["posts", "create", str(_COMMUNITY_ID), "--custom-data", "1411=bad"],
            env=BASE_ENV,
        )
        assert result.exit_code == _EXIT_VALIDATION
        assert "INVALID_VALUE" in result.output
        assert route.call_count == 1

    # criterio: 03-C18
    @respx.mock
    def test_table_output(self, runner: CliRunner, snapshot: object) -> None:
        mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        result = runner.invoke(
            app, ["posts", "create", str(_COMMUNITY_ID), "--title", "T"], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        assert result.output == snapshot

    # criterio: 03-C18
    @respx.mock
    def test_json_output(self, runner: CliRunner, snapshot: object) -> None:
        mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        result = runner.invoke(
            app,
            ["--output", "json", "posts", "create", str(_COMMUNITY_ID), "--title", "T"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert result.output == snapshot


class TestPostsComment:
    # criterio: 03-C25
    @respx.mock
    def test_text_and_parent_body(self, runner: CliRunner) -> None:
        route = mock_json("POST", _COMMENT_PATH, load_payload("create_post_comment_response.json"))
        result = runner.invoke(
            app,
            ["posts", "comment", str(_POST_ID), "--text", "Ciao", "--parent", "5"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert route.call_count == 1
        assert _sent_body(route) == {"comment": "Ciao", "commentFormat": 2, "parentCommentId": 5}

    # criterio: 03-C25
    @respx.mock
    def test_json_body_with_client_uid(self, runner: CliRunner, tmp_path: pathlib.Path) -> None:
        route = mock_json("POST", _COMMENT_PATH, load_payload("create_post_comment_response.json"))
        body_file = tmp_path / "c.json"
        body_file.write_text(json.dumps({"comment": '{"ops":[]}', "commentFormat": 1}), "utf-8")
        result = runner.invoke(
            app,
            ["posts", "comment", str(_POST_ID), "--json", str(body_file), "--client-uid", "u"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert _sent_body(route) == {
            "comment": '{"ops":[]}',
            "commentFormat": 1,
            "clientUid": "u",
        }

    # criterio: 03-C25
    # criterio: 17-C03
    @respx.mock
    def test_table_output(self, runner: CliRunner, snapshot: object) -> None:
        mock_json("POST", _COMMENT_PATH, load_payload("create_post_comment_response.json"))
        result = runner.invoke(
            app, ["posts", "comment", str(_POST_ID), "--text", "Ciao"], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        assert result.output == snapshot

    # criterio: 03-C25
    @respx.mock
    def test_json_output(self, runner: CliRunner) -> None:
        mock_json("POST", _COMMENT_PATH, load_payload("create_post_comment_response.json"))
        result = runner.invoke(
            app,
            ["--output", "json", "posts", "comment", str(_POST_ID), "--text", "Ciao"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert json.loads(result.output)["id"] == 5601  # noqa: PLR2004

    # criterio: 03-C25
    @respx.mock
    def test_without_text_exits_2(self, runner: CliRunner) -> None:
        route = mock_json("POST", _COMMENT_PATH, load_payload("create_post_comment_response.json"))
        result = runner.invoke(app, ["posts", "comment", str(_POST_ID)], env=BASE_ENV)
        assert result.exit_code == _EXIT_CONFIG
        assert route.call_count == 0


class TestPostsPrep:
    # criterio: 03-C26
    @respx.mock
    def test_get_for_edit_table_starts_with_occ_token(
        self, runner: CliRunner, snapshot: object
    ) -> None:
        mock_json("GET", _FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        result = runner.invoke(app, ["posts", "get-for-edit", str(_POST_ID)], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        lines = [line for line in result.output.splitlines() if "│" in line]
        assert "occ_token" in lines[0]
        assert result.output == snapshot

    # criterio: 03-C26
    @respx.mock
    def test_get_for_copy_table(self, runner: CliRunner) -> None:
        _mock_read(_FOR_COPY_PATH, load_payload("post_for_copy_response.json"))
        result = runner.invoke(app, ["posts", "get-for-copy", str(_POST_ID)], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert "occ_token" in result.output
        assert "Procedura di prova" in result.output

    # criterio: 03-C26
    @respx.mock
    def test_get_for_create_table(self, runner: CliRunner) -> None:
        mock_json("GET", _FOR_CREATE_PATH, load_payload("post_for_create_response.json"))
        result = runner.invoke(app, ["posts", "get-for-create", str(_COMMUNITY_ID)], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert "visibility" in result.output
        assert "announcement" in result.output

    # criterio: 03-C26
    @respx.mock
    def test_no_attachments_sends_query(self, runner: CliRunner) -> None:
        route = mock_json("GET", _FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        result = runner.invoke(
            app, ["posts", "get-for-edit", str(_POST_ID), "--no-attachments"], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        assert route.calls[0].request.url.params["loadAttachments"] == "false"

    # criterio: 03-C26
    @respx.mock
    def test_full_json(self, runner: CliRunner) -> None:
        mock_json("GET", _FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        result = runner.invoke(
            app,
            ["--output", "json", "posts", "get-for-edit", str(_POST_ID), "--full"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        data = json.loads(result.output)
        assert data["occToken"] == _OCC_TOKEN
        assert data["contentData"]["customData"] == _READ_CONTENT["customData"]


class TestPostsEdit:
    # criterio: 03-C32
    def test_edit_base_from_fixture(self) -> None:
        form = PostForEdit.from_dict(load_payload("post_for_edit_response.json"))
        assert edit_base(form) == _READ_BASE

    # criterio: 03-C32
    def test_edit_base_skips_missing_fields(self) -> None:
        payload = load_payload("post_for_edit_response.json")
        for key in ("descriptionDelta", "customData", "visibility"):
            payload["contentData"][key] = None
        assert edit_base(PostForEdit.from_dict(payload)) == {"title": _READ_CONTENT["title"]}
        assert edit_base(PostForEdit.from_dict({"occToken": 1})) == {}

    # criterio: 03-C32
    @respx.mock
    def test_edit_reads_for_edit_then_puts_patched_body(self, runner: CliRunner) -> None:
        get_route = _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(app, ["posts", "edit", str(_POST_ID), "--title", "T2"], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert get_route.call_count == 1
        assert put_route.call_count == 1
        assert _sent_body(put_route) == {**_READ_BASE, "title": "T2"}

    # criterio: 03-C32
    @respx.mock
    def test_edit_with_occ_token_still_reads_base(self, runner: CliRunner) -> None:
        get_route = _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        put_route = mock_json(
            "PUT", f"{_MANAGE}/edit-post/{_POST_ID}/3", load_payload("edit_post_response.json")
        )
        result = runner.invoke(
            app,
            ["posts", "edit", str(_POST_ID), "--title", "T2", "--occ-token", "3"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert get_route.call_count == 1
        assert _sent_body(put_route) == {**_READ_BASE, "title": "T2"}

    # criterio: 03-C32
    @respx.mock
    def test_edit_base_skips_missing_fields_in_request(self, runner: CliRunner) -> None:
        payload = load_payload("post_for_edit_response.json")
        payload["contentData"]["descriptionDelta"] = None
        payload["contentData"]["customData"] = None
        _mock_read(_FOR_EDIT_PATH, payload)
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(app, ["posts", "edit", str(_POST_ID), "--title", "T2"], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert _sent_body(put_route) == {"title": "T2", "visibility": 1}

    # criterio: 03-C32
    @respx.mock
    def test_edit_without_occ_token_in_response_exits_1(self, runner: CliRunner) -> None:
        payload = load_payload("post_for_edit_response.json")
        payload["occToken"] = None
        _mock_read(_FOR_EDIT_PATH, payload)
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(app, ["posts", "edit", str(_POST_ID), "--title", "T2"], env=BASE_ENV)
        assert result.exit_code == _EXIT_GENERIC
        assert "--occ-token" in result.output
        assert put_route.call_count == 0

    # criterio: 03-C32
    @respx.mock
    def test_edit_post_not_found_exits_5_without_put(self, runner: CliRunner) -> None:
        mock_json("GET", _FOR_EDIT_PATH, {"message": "not found"}, status=_HTTP_404)
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(
            app,
            ["posts", "edit", str(_POST_ID), "--title", "T2", "--occ-token", "5"],
            env=BASE_ENV,
        )
        assert result.exit_code == _EXIT_NOT_FOUND
        assert put_route.call_count == 0

    # criterio: 03-C33
    @respx.mock
    def test_edit_description_flag_sets_plain_format(self, runner: CliRunner) -> None:
        _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(
            app, ["posts", "edit", str(_POST_ID), "--description", "X"], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        body = _sent_body(put_route)
        assert body["description"] == "X"
        assert body["descriptionFormat"] == 2  # noqa: PLR2004

    # criterio: 03-C33
    @respx.mock
    def test_edit_flags_win_over_json_over_read(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        body_file = tmp_path / "body.json"
        body_file.write_text(
            json.dumps({"visibility": 2, "customData": {"1412": "a", "2002": [7]}}), "utf-8"
        )
        result = runner.invoke(
            app,
            [
                "posts", "edit", str(_POST_ID),
                "--description", "X",
                "--custom-data", "1411=300",
                "--json", str(body_file),
            ],
            env=BASE_ENV,
        )  # fmt: skip
        assert result.exit_code == 0, result.output
        assert _sent_body(put_route) == {
            "title": _READ_CONTENT["title"],
            "description": "X",
            "descriptionFormat": 2,
            "visibility": 2,
            "customData": {"1411": 300, "1412": "a", "1413": True, "2002": [7], "2003": [89]},
        }

    # criterio: 03-C33
    @respx.mock
    def test_edit_json_description_keeps_read_format(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        body_file = tmp_path / "body.json"
        body_file.write_text(json.dumps({"description": '{"ops":[]}'}), "utf-8")
        result = runner.invoke(
            app, ["posts", "edit", str(_POST_ID), "--json", str(body_file)], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        body = _sent_body(put_route)
        assert body["description"] == '{"ops":[]}'
        assert body["descriptionFormat"] == 1

    # criterio: 03-C33
    @respx.mock
    def test_edit_watcher_flags_map_to_add_and_remove(self, runner: CliRunner) -> None:
        _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(
            app,
            [
                "posts", "edit", str(_POST_ID),
                "--watcher-user", "7",
                "--remove-watcher-user", "8",
                "--draft",
            ],
            env=BASE_ENV,
        )  # fmt: skip
        assert result.exit_code == 0, result.output
        assert _sent_body(put_route) == {
            **_READ_BASE,
            "addWatcherUserIds": [7],
            "removeWatcherUserIds": [8],
            "draft": True,
        }

    # criterio: 03-C32
    @respx.mock
    def test_edit_of_draft_keeps_it_draft(self, runner: CliRunner) -> None:
        # Senza ``draft`` nel corpo Interacta pubblica la bozza (verificato sul tenant).
        payload = load_payload("post_for_edit_response.json")
        payload["contentData"]["draft"] = True
        _mock_read(_FOR_EDIT_PATH, payload)
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(app, ["posts", "edit", str(_POST_ID), "--title", "T2"], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert _sent_body(put_route) == {**_READ_BASE, "title": "T2", "draft": True}

    # criterio: 03-C32
    @respx.mock
    def test_edit_of_published_post_sends_no_draft(self, runner: CliRunner) -> None:
        # ``draft: true`` su un post pubblicato è ``400 ALREADY_PUBLISHED``: non si manda.
        payload = load_payload("post_for_edit_response.json")
        assert payload["contentData"]["draft"] is False
        _mock_read(_FOR_EDIT_PATH, payload)
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(app, ["posts", "edit", str(_POST_ID), "--title", "T2"], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert "draft" not in _sent_body(put_route)

    # criterio: 03-C32
    @respx.mock
    def test_edit_of_draft_json_draft_false_publishes(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        payload = load_payload("post_for_edit_response.json")
        payload["contentData"]["draft"] = True
        _mock_read(_FOR_EDIT_PATH, payload)
        put_route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        body_file = tmp_path / "body.json"
        body_file.write_text(json.dumps({"draft": False}), "utf-8")
        result = runner.invoke(
            app, ["posts", "edit", str(_POST_ID), "--json", str(body_file)], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        assert _sent_body(put_route)["draft"] is False

    # criterio: 03-C33
    def test_merge_custom_data(self) -> None:
        assert merge_custom_data(
            {"customData": {"1411": 226, "1413": True}},
            {"customData": {"1412": "a", "1411": 1}},
            {"1411": 300},
        ) == {"1411": 300, "1412": "a", "1413": True}
        assert merge_custom_data({}, {}, {}) == {}

    # criterio: 03-C32
    @respx.mock
    def test_edit_json_output(self, runner: CliRunner) -> None:
        _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(
            app,
            ["--output", "json", "posts", "edit", str(_POST_ID), "--title", "T2"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        data = json.loads(result.output)
        assert data["id"] == _POST_ID
        assert data["next_occ_token"] == 6  # noqa: PLR2004


class TestPostsEditCustomData:
    # criterio: 03-C34
    @respx.mock
    def test_reads_then_puts_merged_custom_data(self, runner: CliRunner) -> None:
        get_route = _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        put_route = mock_json("PUT", _CUSTOM_DATA_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(
            app,
            ["posts", "edit-custom-data", str(_POST_ID), "--custom-data", "1411=300"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert get_route.call_count == 1
        assert _sent_body(put_route) == {"customData": {"1411": 300, "1413": True, "2003": [89]}}

    # criterio: 03-C34
    @respx.mock
    def test_json_and_occ_token(self, runner: CliRunner, tmp_path: pathlib.Path) -> None:
        _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        put_route = mock_json(
            "PUT",
            f"{_MANAGE}/edit-post-custom-data/{_POST_ID}/3",
            load_payload("edit_post_response.json"),
        )
        body_file = tmp_path / "body.json"
        body_file.write_text(
            json.dumps({"customData": {"1412": "a"}, "deltaAreaFormat": 2}), "utf-8"
        )
        result = runner.invoke(
            app,
            [
                "posts", "edit-custom-data", str(_POST_ID),
                "--json", str(body_file),
                "--occ-token", "3",
            ],
            env=BASE_ENV,
        )  # fmt: skip
        assert result.exit_code == 0, result.output
        assert _sent_body(put_route) == {
            "customData": {"1411": 226, "1412": "a", "1413": True, "2003": [89]},
            "deltaAreaFormat": 2,
        }

    # criterio: 03-C34
    @respx.mock
    def test_without_data_exits_2_without_requests(self, runner: CliRunner) -> None:
        get_route = _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        result = runner.invoke(app, ["posts", "edit-custom-data", str(_POST_ID)], env=BASE_ENV)
        assert result.exit_code == _EXIT_CONFIG
        assert get_route.call_count == 0


def _with_ticket(fixture: str, value: object) -> dict:  # type: ignore[type-arg]
    payload = load_payload(fixture)
    payload["contentData"]["customData"]["1412"] = value
    return payload


def _ticket_options(tmp_path: pathlib.Path) -> dict[str, list[str]]:
    """Il campo ``1412`` dato dalla persona, con ``--custom-data`` o con ``--json``."""
    body_file = tmp_path / "body.json"
    body_file.write_text(json.dumps({"customData": {"1412": "dato"}}), "utf-8")
    return {"flag": ["--custom-data", "1412=dato"], "json": ["--json", str(body_file)]}


_TICKET_VALUE = "valore-riservato"
_READ_CUSTOM = {"1411": 226, "1413": True, "2003": [89]}
_EDIT_COMMANDS = [
    (["edit", "--title", "T2"], _EDIT_PATH, {}),
    (["edit-custom-data", "--custom-data", "2002=x"], _CUSTOM_DATA_PATH, {"2002": "x"}),
]
_EDIT_IDS = ["edit", "edit-custom-data"]


class TestEditReadonlyFields:
    # criterio: 23-C11
    @pytest.mark.parametrize("value", [None, _TICKET_VALUE], ids=["vuoto", "pieno"])
    @pytest.mark.parametrize(("args", "write_path", "given"), _EDIT_COMMANDS, ids=_EDIT_IDS)
    @respx.mock
    def test_read_back_readonly_field_is_not_sent(
        self,
        runner: CliRunner,
        args: list[str],
        write_path: str,
        given: dict[str, object],
        value: object,
    ) -> None:
        _mock_read(_FOR_EDIT_PATH, _with_ticket("post_for_edit_response.json", value), 1412)
        route = mock_json("PUT", write_path, load_payload("edit_post_response.json"))
        command, *rest = args
        result = runner.invoke(app, ["posts", command, str(_POST_ID), *rest], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert _sent_body(route)["customData"] == {**_READ_CUSTOM, **given}

    # criterio: 23-C11
    @pytest.mark.parametrize("source", ["flag", "json"])
    @pytest.mark.parametrize(
        ("command", "write_path"),
        [("edit", _EDIT_PATH), ("edit-custom-data", _CUSTOM_DATA_PATH)],
        ids=_EDIT_IDS,
    )
    @respx.mock
    def test_given_readonly_field_is_sent(
        self,
        runner: CliRunner,
        tmp_path: pathlib.Path,
        command: str,
        write_path: str,
        source: str,
    ) -> None:
        _mock_read(_FOR_EDIT_PATH, _with_ticket("post_for_edit_response.json", "letto"), 1412)
        route = mock_json("PUT", write_path, load_payload("edit_post_response.json"))
        result = runner.invoke(
            app,
            ["posts", command, str(_POST_ID), *_ticket_options(tmp_path)[source]],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert _sent_body(route)["customData"] == {**_READ_CUSTOM, "1412": "dato"}

    # criterio: 23-C11
    @respx.mock
    def test_only_readonly_fields_leave_no_custom_data(self, runner: CliRunner) -> None:
        payload = load_payload("post_for_edit_response.json")
        payload["contentData"]["customData"] = {"1412": _TICKET_VALUE}
        _mock_read(_FOR_EDIT_PATH, payload, 1412)
        route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        result = runner.invoke(app, ["posts", "edit", str(_POST_ID), "--title", "T"], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert "customData" not in _sent_body(route)

    # criterio: 23-C11
    @pytest.mark.parametrize(("args", "write_path", "given"), _EDIT_COMMANDS, ids=_EDIT_IDS)
    @pytest.mark.parametrize("missing", ["customData", "communityId"])
    @respx.mock
    def test_definition_is_not_read_when_it_cannot_help(
        self,
        runner: CliRunner,
        args: list[str],
        write_path: str,
        given: dict[str, object],
        missing: str,
    ) -> None:
        payload = load_payload("post_for_edit_response.json")
        (payload if missing == "communityId" else payload["contentData"])[missing] = None
        mock_json("GET", _FOR_EDIT_PATH, payload)
        definition = _mock_definition(1412)
        route = mock_json("PUT", write_path, load_payload("edit_post_response.json"))
        command, *rest = args
        result = runner.invoke(app, ["posts", command, str(_POST_ID), *rest], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert definition.call_count == 0
        read = _READ_CUSTOM if missing == "communityId" else {}
        assert _sent_body(route).get("customData", {}) == {**read, **given}

    # criterio: 23-C12
    @pytest.mark.parametrize(
        ("status", "exit_code"), [(_HTTP_403, _EXIT_PERMISSION), (_HTTP_500, _EXIT_SERVER)]
    )
    @pytest.mark.parametrize("command", _EDIT_IDS)
    @respx.mock
    def test_unreadable_definition_writes_nothing(
        self,
        runner: CliRunner,
        tmp_path: pathlib.Path,
        command: str,
        status: int,
        exit_code: int,
    ) -> None:
        storage = _mock_storage()
        mock_json("GET", _FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        definition = _mock_definition(status=status)
        writes = respx.put(url__startswith=f"{_API_ROOT}/{_MANAGE}").mock(
            return_value=httpx.Response(200, json=load_payload("edit_post_response.json"))
        )
        (attachment,) = _files(tmp_path, "a.txt")
        options = {
            "edit": ["--title", "T", "--attach", attachment],
            "edit-custom-data": ["--custom-data", "1411=1"],
        }
        result = runner.invoke(
            app, ["posts", command, str(_POST_ID), *options[command]], env=BASE_ENV
        )
        assert result.exit_code == exit_code, result.output
        assert definition.call_count == 1
        assert writes.call_count == 0
        assert storage.call_count == 0


class TestPostsCopy:
    # criterio: 03-C35
    def test_copy_base_from_fixture(self) -> None:
        form = PostForCopy.from_dict(load_payload("post_for_copy_response.json"))
        assert copy_base(form) == {**_READ_BASE, "announcement": False}

    # criterio: 03-C35
    @respx.mock
    def test_copy_reads_for_copy_then_puts_base_with_title(self, runner: CliRunner) -> None:
        get_route = _mock_read(_FOR_COPY_PATH, load_payload("post_for_copy_response.json"))
        put_route = mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        result = runner.invoke(
            app, ["posts", "copy", str(_POST_ID), "--title", "Copia"], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        assert get_route.call_count == 1
        assert _sent_body(put_route) == {**_READ_BASE, "announcement": False, "title": "Copia"}

    # criterio: 03-C35
    @respx.mock
    def test_copy_table_shows_new_post(self, runner: CliRunner) -> None:
        _mock_read(_FOR_COPY_PATH, load_payload("post_for_copy_response.json"))
        mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        result = runner.invoke(
            app,
            ["posts", "copy", str(_POST_ID), "--title", "Copia", "--announcement"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert "21271" in result.output
        assert "Copia della procedura" in result.output


class TestCopyReadonlyFields:
    _COPY = ("posts", "copy", str(_POST_ID), "--title", "Copia")
    _WARNING = "Read-only fields not copied: 1412 (Ticket)."

    # criterio: 23-C11
    # criterio: 23-C13
    @respx.mock
    def test_filled_readonly_field_is_left_out_with_a_warning(self, runner: CliRunner) -> None:
        _mock_read(_FOR_COPY_PATH, _with_ticket("post_for_copy_response.json", None), 1412)
        route = mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        empty = runner.invoke(app, [*self._COPY], env=BASE_ENV)
        _mock_read(_FOR_COPY_PATH, _with_ticket("post_for_copy_response.json", _TICKET_VALUE), 1412)
        filled = runner.invoke(app, [*self._COPY], env=BASE_ENV)
        for index, result in enumerate((empty, filled)):
            assert result.exit_code == 0, result.output
            assert _sent_body(route, index)["customData"] == _READ_CUSTOM
        assert empty.stderr == ""
        assert filled.stderr == f"{self._WARNING}\n"
        assert filled.stdout == empty.stdout
        assert _TICKET_VALUE not in filled.output

    # criterio: 23-C11
    # criterio: 23-C13
    @pytest.mark.parametrize("source", ["flag", "json"])
    @respx.mock
    def test_given_readonly_field_is_sent_without_a_warning(
        self, runner: CliRunner, tmp_path: pathlib.Path, source: str
    ) -> None:
        _mock_read(_FOR_COPY_PATH, _with_ticket("post_for_copy_response.json", "letto"), 1412)
        route = mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        result = runner.invoke(app, [*self._COPY, *_ticket_options(tmp_path)[source]], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert _sent_body(route)["customData"] == {**_READ_CUSTOM, "1412": "dato"}
        assert result.stderr == ""

    # criterio: 23-C13
    @pytest.mark.parametrize(
        "value",
        [
            False,
            " ",
            {"ops": [{"insert": "\n"}]},
            '{"ops": [{"insert": "\\n"}]}',
            {"ops": []},
        ],
    )
    @respx.mock
    def test_blank_readonly_value_gives_no_warning(self, runner: CliRunner, value: object) -> None:
        _mock_read(_FOR_COPY_PATH, _with_ticket("post_for_copy_response.json", value), 1412)
        mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        result = runner.invoke(app, [*self._COPY], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert result.stderr == ""

    # criterio: 23-C13
    @pytest.mark.parametrize(
        "value",
        [
            0,
            True,
            "{",
            '{"ops": 1}',
            {"ops": [{"insert": "testo\n"}]},
            {"ops": [{"insert": {"image": "x"}}]},
        ],
    )
    @respx.mock
    def test_any_other_readonly_value_gives_the_warning(
        self, runner: CliRunner, value: object
    ) -> None:
        _mock_read(_FOR_COPY_PATH, _with_ticket("post_for_copy_response.json", value), 1412)
        mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        result = runner.invoke(app, [*self._COPY], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert result.stderr == f"{self._WARNING}\n"

    # criterio: 23-C13
    @respx.mock
    def test_quiet_hides_the_warning(self, runner: CliRunner) -> None:
        _mock_read(_FOR_COPY_PATH, _with_ticket("post_for_copy_response.json", "x"), 1412)
        mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        result = runner.invoke(app, ["--quiet", *self._COPY], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert result.stderr == ""

    # criterio: 23-C13
    @respx.mock
    def test_failed_copy_gives_no_warning(self, runner: CliRunner) -> None:
        _mock_read(_FOR_COPY_PATH, _with_ticket("post_for_copy_response.json", "x"), 1412)
        mock_json("PUT", _COPY_PATH, {"message": "conflict"}, status=_HTTP_409)
        result = runner.invoke(app, [*self._COPY], env=BASE_ENV)
        assert result.exit_code == _EXIT_CONFLICT
        assert "not copied" not in result.output

    # criterio: 23-C11
    @respx.mock
    def test_post_without_custom_fields_needs_no_extra_read(self, runner: CliRunner) -> None:
        payload = load_payload("post_for_copy_response.json")
        payload["contentData"]["customData"] = None
        mock_json("GET", _FOR_COPY_PATH, payload)
        detail, definition = _mock_detail(), _mock_definition(1412)
        route = mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        result = runner.invoke(app, [*self._COPY], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert "customData" not in _sent_body(route)
        assert detail.call_count == 0
        assert definition.call_count == 0

    # criterio: 23-C11
    @respx.mock
    def test_unknown_community_sends_the_fields_as_read(self, runner: CliRunner) -> None:
        _mock_read(_FOR_COPY_PATH, _with_ticket("post_for_copy_response.json", "x"), 1412)
        _mock_detail(None)
        route = mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        result = runner.invoke(app, [*self._COPY], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert _sent_body(route)["customData"] == {**_READ_CUSTOM, "1412": "x"}

    # criterio: 23-C12
    @pytest.mark.parametrize("failing", ["post", "definizione"])
    @pytest.mark.parametrize(
        ("status", "exit_code"), [(_HTTP_403, _EXIT_PERMISSION), (_HTTP_500, _EXIT_SERVER)]
    )
    @respx.mock
    def test_failed_read_copies_nothing(
        self,
        runner: CliRunner,
        tmp_path: pathlib.Path,
        failing: str,
        status: int,
        exit_code: int,
    ) -> None:
        storage = _mock_storage()
        mock_json("GET", _FOR_COPY_PATH, load_payload("post_for_copy_response.json"))
        _mock_detail(status=status if failing == "post" else 200)
        _mock_definition(1412, status=status if failing == "definizione" else 200)
        route = mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        (attachment,) = _files(tmp_path, "a.txt")
        result = runner.invoke(app, [*self._COPY, "--attach", attachment], env=BASE_ENV)
        assert result.exit_code == exit_code, result.output
        assert route.call_count == 0
        assert storage.call_count == 0


class TestPostsConflicts:
    # criterio: 03-C28
    @pytest.mark.parametrize(
        ("args", "get_path", "get_fixture", "write_path"),
        [
            (["edit", "--title", "T2"], _FOR_EDIT_PATH, "post_for_edit_response.json", _EDIT_PATH),
            (
                ["edit-custom-data", "--custom-data", "1411=1"],
                _FOR_EDIT_PATH,
                "post_for_edit_response.json",
                _CUSTOM_DATA_PATH,
            ),
            (["copy", "--title", "C"], _FOR_COPY_PATH, "post_for_copy_response.json", _COPY_PATH),
        ],
    )
    @respx.mock
    def test_conflict_exits_9_without_retry(
        self,
        runner: CliRunner,
        args: list[str],
        get_path: str,
        get_fixture: str,
        write_path: str,
    ) -> None:
        _mock_read(get_path, load_payload(get_fixture))
        write_route = mock_json("PUT", write_path, {"message": "conflict"}, status=_HTTP_409)
        command, *rest = args
        result = runner.invoke(app, ["posts", command, str(_POST_ID), *rest], env=BASE_ENV)
        assert result.exit_code == _EXIT_CONFLICT
        assert _CONFLICT_MESSAGE in result.output
        assert write_route.call_count == 1


class TestPostsEditWatchers:
    # criterio: 03-C23
    @respx.mock
    def test_add_and_remove_body_and_message(self, runner: CliRunner) -> None:
        route = respx.put(f"https://api.example.com/portal/api/external/v2/{_WATCHERS_PATH}").mock(
            return_value=httpx.Response(200)
        )
        result = runner.invoke(
            app,
            ["posts", "edit-watchers", str(_POST_ID), "--add", "7", "--remove", "8"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert route.call_count == 1
        assert _sent_body(route) == {"addWatcherUserIds": [7], "removeWatcherUserIds": [8]}
        assert f"Watchers of post {_POST_ID} updated" in result.output

    # criterio: 03-C23
    @respx.mock
    def test_json_output(self, runner: CliRunner) -> None:
        respx.put(f"https://api.example.com/portal/api/external/v2/{_WATCHERS_PATH}").mock(
            return_value=httpx.Response(200)
        )
        result = runner.invoke(
            app,
            ["--output", "json", "posts", "edit-watchers", str(_POST_ID), "--add", "7"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert json.loads(result.output) == {
            "post_id": _POST_ID,
            "added_user_ids": [7],
            "removed_user_ids": [],
        }

    # criterio: 03-C23
    @respx.mock
    def test_without_flags_exits_2(self, runner: CliRunner) -> None:
        route = respx.put(f"https://api.example.com/portal/api/external/v2/{_WATCHERS_PATH}").mock(
            return_value=httpx.Response(200)
        )
        result = runner.invoke(app, ["posts", "edit-watchers", str(_POST_ID)], env=BASE_ENV)
        assert result.exit_code == _EXIT_CONFIG
        assert route.call_count == 0


class _Destructive(NamedTuple):
    command: str
    method: str
    path: str
    fixture: str
    prompt: str
    done: str


_DESTRUCTIVE = [
    _Destructive(
        "delete",
        "DELETE",
        f"{_MANAGE}/delete-post/{_POST_ID}",
        "delete_post_response.json",
        f'Delete post {_POST_ID} "{_POST_TITLE}"?',
        f"Post {_POST_ID} deleted",
    ),
    _Destructive(
        "mark-erasable",
        "PUT",
        f"{_MANAGE}/mark-post-as-erasable/{_POST_ID}",
        "mark_post_erasable_response.json",
        f'Mark post {_POST_ID} "{_POST_TITLE}" as erasable?',
        f"Post {_POST_ID} marked as erasable",
    ),
]


def _mock_destructive(case: _Destructive) -> tuple[respx.Route, respx.Route]:
    get_route = mock_json("GET", _DETAIL_PATH, load_payload("get_post_detail_response.json"))
    return get_route, mock_json(case.method, case.path, load_payload(case.fixture))


# criterio: 03-C24
@pytest.mark.parametrize("case", _DESTRUCTIVE, ids=["delete", "mark-erasable"])
class TestPostsDestructive:
    @respx.mock
    def test_prompt_shows_id_and_title_and_y_writes(
        self, runner: CliRunner, monkeypatch: pytest.MonkeyPatch, case: _Destructive
    ) -> None:
        from pynteracta.cli import _common  # noqa: PLC0415

        monkeypatch.setattr(_common, "_stdin_is_interactive", lambda: True)
        get_route, write_route = _mock_destructive(case)
        result = runner.invoke(
            app, ["posts", case.command, str(_POST_ID)], env=BASE_ENV, input="y\n"
        )
        assert result.exit_code == 0, result.output
        assert case.prompt in result.output
        assert get_route.call_count == 1
        assert write_route.call_count == 1
        assert case.done in result.output

    @respx.mock
    def test_prompt_n_does_nothing(
        self, runner: CliRunner, monkeypatch: pytest.MonkeyPatch, case: _Destructive
    ) -> None:
        from pynteracta.cli import _common  # noqa: PLC0415

        monkeypatch.setattr(_common, "_stdin_is_interactive", lambda: True)
        _, write_route = _mock_destructive(case)
        result = runner.invoke(
            app, ["posts", case.command, str(_POST_ID)], env=BASE_ENV, input="n\n"
        )
        assert result.exit_code == 0, result.output
        assert write_route.call_count == 0
        assert case.done not in result.output

    @respx.mock
    def test_yes_skips_prompt(self, runner: CliRunner, case: _Destructive) -> None:
        _, write_route = _mock_destructive(case)
        result = runner.invoke(app, ["posts", case.command, str(_POST_ID), "--yes"], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert case.prompt not in result.output
        assert write_route.call_count == 1
        assert case.done in result.output

    @respx.mock
    def test_non_interactive_without_yes_refuses(
        self, runner: CliRunner, case: _Destructive
    ) -> None:
        _, write_route = _mock_destructive(case)
        result = runner.invoke(app, ["posts", case.command, str(_POST_ID)], env=BASE_ENV)
        assert result.exit_code == _EXIT_CONFIG
        assert "--yes is required" in result.output
        assert write_route.call_count == 0

    # criterio: 03-C38
    @respx.mock
    def test_server_post_id_zero_reports_requested_id(
        self, runner: CliRunner, case: _Destructive
    ) -> None:
        mock_json("GET", _DETAIL_PATH, load_payload("get_post_detail_response.json"))
        mock_json(case.method, case.path, {"postId": 0})
        text = runner.invoke(app, ["posts", case.command, str(_POST_ID), "--yes"], env=BASE_ENV)
        assert text.exit_code == 0, text.output
        assert case.done in text.output
        as_json = runner.invoke(
            app, ["--output", "json", "posts", case.command, str(_POST_ID), "-y"], env=BASE_ENV
        )
        assert as_json.exit_code == 0, as_json.output
        assert json.loads(as_json.output) == {"post_id": _POST_ID}

    @respx.mock
    def test_json_output(self, runner: CliRunner, case: _Destructive) -> None:
        _mock_destructive(case)
        result = runner.invoke(
            app, ["--output", "json", "posts", case.command, str(_POST_ID), "-y"], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        assert json.loads(result.output) == {"post_id": _POST_ID}


def _mock_screen() -> respx.Route:
    return respx.get(f"{_API_ROOT}/{_SCREEN_PATH}").mock(
        return_value=httpx.Response(200, json=load_payload("workflow_screen_response.json"))
    )


class TestPostsWorkflow:
    # criterio: 03-C36
    def test_screen_base(self) -> None:
        screen = WorkflowScreen.from_dict(load_payload("workflow_screen_response.json"))
        assert screen_base(screen) == {"screenData": _SCREEN_WRITE}

    # criterio: 03-C36
    @respx.mock
    def test_workflow_screen_table(self, runner: CliRunner, snapshot: object) -> None:
        _mock_screen()
        result = runner.invoke(app, ["posts", "workflow-screen", str(_POST_ID)], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert result.output == snapshot

    # criterio: 03-C36
    @respx.mock
    def test_workflow_screen_operation_query(self, runner: CliRunner) -> None:
        route = _mock_screen()
        result = runner.invoke(
            app,
            ["posts", "workflow-screen", str(_POST_ID), "--operation", "12"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert route.calls[0].request.url.params["workflowOperationId"] == "12"
        assert "Approvazione" in result.output

    # criterio: 03-C36
    @respx.mock
    def test_execute_with_screen_data_reads_screen_then_posts_merged(
        self, runner: CliRunner
    ) -> None:
        get_route = _mock_screen()
        post_route = mock_json(
            "POST", _EXECUTE_PATH, load_payload("execute_workflow_operation_response.json")
        )
        result = runner.invoke(
            app,
            ["posts", "workflow-execute", str(_POST_ID), "12", "--screen-data", "5=x"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert get_route.calls[0].request.url.params["workflowOperationId"] == "12"
        assert _sent_body(post_route) == {
            "screenData": {**_SCREEN_WRITE, "5": "x"},
            "screenOccToken": 3,
        }

    # criterio: 03-C36
    @respx.mock
    def test_execute_without_data_posts_empty_body_without_get(self, runner: CliRunner) -> None:
        get_route = _mock_screen()
        post_route = mock_json(
            "POST", _EXECUTE_PATH, load_payload("execute_workflow_operation_response.json")
        )
        result = runner.invoke(
            app, ["posts", "workflow-execute", str(_POST_ID), "12"], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        assert get_route.call_count == 0
        assert _sent_body(post_route) == {}

    # criterio: 03-C36
    @respx.mock
    def test_execute_screen_occ_token_flag_wins(self, runner: CliRunner) -> None:
        _mock_screen()
        post_route = mock_json(
            "POST", _EXECUTE_PATH, load_payload("execute_workflow_operation_response.json")
        )
        result = runner.invoke(
            app,
            [
                "posts", "workflow-execute", str(_POST_ID), "12",
                "--screen-data", "5=x",
                "--screen-occ-token", "9",
            ],
            env=BASE_ENV,
        )  # fmt: skip
        assert result.exit_code == 0, result.output
        assert _sent_body(post_route)["screenOccToken"] == 9  # noqa: PLR2004

    # criterio: 03-C36
    @respx.mock
    def test_execute_json_with_token_skips_get(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        get_route = _mock_screen()
        post_route = mock_json(
            "POST", _EXECUTE_PATH, load_payload("execute_workflow_operation_response.json")
        )
        body_file = tmp_path / "body.json"
        body_file.write_text(json.dumps({"screenData": {"5": "y"}, "screenOccToken": 4}), "utf-8")
        result = runner.invoke(
            app,
            ["posts", "workflow-execute", str(_POST_ID), "12", "--json", str(body_file)],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert get_route.call_count == 0
        assert _sent_body(post_route) == {"screenData": {"5": "y"}, "screenOccToken": 4}

    # criterio: 03-C36
    @respx.mock
    def test_execute_table_shows_new_state(self, runner: CliRunner) -> None:
        mock_json("POST", _EXECUTE_PATH, load_payload("execute_workflow_operation_response.json"))
        result = runner.invoke(
            app, ["posts", "workflow-execute", str(_POST_ID), "12"], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        assert "Approvato" in result.output

    # criterio: 21-C06
    @respx.mock
    @pytest.mark.parametrize("full", [False, True])
    def test_execute_output_snapshot(
        self, runner: CliRunner, snapshot: object, *, full: bool
    ) -> None:
        # Caratterizzazione (21-T01): tabella e --full di workflow-execute, con transizioni.
        payload = load_payload("execute_workflow_operation_response.json")
        payload["newCurrentWorkflowPermittedOperations"] = [
            {"id": 14, "name": "Riapri", "toState": {"id": 31, "name": "Bozza"}},
            {"id": 15, "name": "Archivia", "toState": None},
        ]
        mock_json("POST", _EXECUTE_PATH, payload)
        args = ["posts", "workflow-execute", str(_POST_ID), "12"]
        result = runner.invoke(app, [*args, "--full"] if full else args, env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert result.output == snapshot

    # criterio: 03-C36
    @respx.mock
    def test_edit_screen_reads_then_puts_merged(self, runner: CliRunner) -> None:
        get_route = _mock_screen()
        put_route = mock_json(
            "PUT", _EDIT_SCREEN_PATH, load_payload("edit_workflow_screen_response.json")
        )
        result = runner.invoke(
            app,
            ["posts", "workflow-edit-screen", str(_POST_ID), "--screen-data", "5=x"],
            env=BASE_ENV,
        )
        assert result.exit_code == 0, result.output
        assert get_route.calls[0].request.url.query == b""
        assert _sent_body(put_route) == {"screenData": {**_SCREEN_WRITE, "5": "x"}}
        assert "4" in result.output


class TestPostsWorkflowConflicts:
    # criterio: 03-C28
    @respx.mock
    def test_execute_conflict_exits_9_without_retry(self, runner: CliRunner) -> None:
        _mock_screen()
        post_route = mock_json("POST", _EXECUTE_PATH, {"message": "conflict"}, status=_HTTP_409)
        result = runner.invoke(
            app,
            ["posts", "workflow-execute", str(_POST_ID), "12", "--screen-data", "5=x"],
            env=BASE_ENV,
        )
        assert result.exit_code == _EXIT_CONFLICT
        assert _CONFLICT_MESSAGE in result.output
        assert post_route.call_count == 1

    # criterio: 03-C28
    @respx.mock
    def test_edit_screen_conflict_exits_9_without_retry(self, runner: CliRunner) -> None:
        _mock_screen()
        put_route = mock_json("PUT", _EDIT_SCREEN_PATH, {"message": "conflict"}, status=_HTTP_409)
        result = runner.invoke(
            app,
            ["posts", "workflow-edit-screen", str(_POST_ID), "--screen-data", "5=x"],
            env=BASE_ENV,
        )
        assert result.exit_code == _EXIT_CONFLICT
        assert _CONFLICT_MESSAGE in result.output
        assert put_route.call_count == 1

    # criterio: 03-C36
    @respx.mock
    def test_edit_screen_without_token_exits_1(self, runner: CliRunner) -> None:
        payload = load_payload("workflow_screen_response.json")
        payload["screenOccToken"] = None
        respx.get(f"{_API_ROOT}/{_SCREEN_PATH}").mock(
            return_value=httpx.Response(200, json=payload)
        )
        result = runner.invoke(
            app,
            ["posts", "workflow-edit-screen", str(_POST_ID), "--screen-data", "5=x"],
            env=BASE_ENV,
        )
        assert result.exit_code == _EXIT_GENERIC
        assert "--screen-occ-token" in result.output


class TestToWriteValue:
    # criterio: 03-C37
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ([{"id": 89, "label": "x"}, {"id": 90}], [89, 90]),
            ({"id": 3872, "firstName": "Alice"}, 3872),
            ([], []),
            (None, None),
            (226, 226),
            ("testo", "testo"),
            (True, True),
            ([1, 2], [1, 2]),
            ([{"insert": "a"}], [{"insert": "a"}]),
            ([{"id": 1}, {"insert": "a"}], [{"id": 1}, {"insert": "a"}]),
            ({"insert": "a"}, {"insert": "a"}),
        ],
    )
    def test_to_write_value(self, value: object, expected: object) -> None:
        assert to_write_value(value) == expected

    # criterio: 03-C37
    def test_to_write_values(self) -> None:
        assert to_write_values({"2003": [{"id": 89}], "1411": 226, "1999": None}) == {
            "2003": [89],
            "1411": 226,
            "1999": None,
        }
        assert to_write_values(None) == {}


# ---------------------------------------------------------------------------
# Spec 04: --attach sui comandi dei post
# ---------------------------------------------------------------------------

_UPLOAD_PATH = "core/storage/upload-new-attachment"
_STORAGE_URL = "https://storage.example.com/bucket-test"
_CONTENT_REF = load_payload("upload_new_attachment_response.json")["contentRef"]
_EXIT_UPLOAD = 11


def _mock_storage(*responses: httpx.Response) -> respx.Route:
    """Il primo passo risponde sempre con la fixture; lo storage con ``responses`` in ordine."""
    mock_json("POST", _UPLOAD_PATH, load_payload("upload_new_attachment_response.json"))
    route = respx.post(_STORAGE_URL)
    if len(responses) > 1:
        route.mock(side_effect=list(responses))
    else:
        route.mock(return_value=responses[0] if responses else httpx.Response(204))
    return route


def _files(tmp_path: pathlib.Path, *names: str) -> list[str]:
    paths = []
    for name in names:
        path = tmp_path / name
        path.write_bytes(b"contenuto di " + name.encode())
        paths.append(str(path))
    return paths


def _ref(name: str) -> dict[str, str]:
    return {"name": name, "contentRef": _CONTENT_REF}


class TestPostsAttach:
    # criterio: 04-C11
    @respx.mock
    def test_create_two_attach_appended_after_json_items(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        storage = _mock_storage()
        route = mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        body_file = tmp_path / "body.json"
        body_file.write_text(json.dumps({"attachments": [{"attachmentId": 3}]}), encoding="utf-8")
        a, b = _files(tmp_path, "a.txt", "b.pdf")
        result = runner.invoke(
            app,
            [
                "posts", "create", str(_COMMUNITY_ID), "--title", "T",
                "--attach", a, "--attach", b, "--json", str(body_file),
            ],
            env=BASE_ENV,
        )  # fmt: skip
        assert result.exit_code == 0, result.output
        assert storage.call_count == 2  # noqa: PLR2004
        assert b'filename="a.txt"' in storage.calls[0].request.content
        assert b'filename="b.pdf"' in storage.calls[1].request.content
        assert route.call_count == 1
        assert _sent_body(route)["attachments"] == [
            {"attachmentId": 3},
            _ref("a.txt"),
            _ref("b.pdf"),
        ]
        urls = [str(call.request.url) for call in respx.calls]
        assert urls.index(f"{_API_ROOT}/{_CREATE_PATH}") == len(urls) - 1

    # criterio: 04-C12
    @respx.mock
    def test_comment_attachments(self, runner: CliRunner, tmp_path: pathlib.Path) -> None:
        _mock_storage()
        route = mock_json("POST", _COMMENT_PATH, load_payload("create_post_comment_response.json"))
        (a,) = _files(tmp_path, "a.txt")
        result = runner.invoke(
            app, ["posts", "comment", str(_POST_ID), "--text", "c", "--attach", a], env=BASE_ENV
        )
        assert result.exit_code == 0, result.output
        assert _sent_body(route)["attachments"] == [_ref("a.txt")]

    # criterio: 04-C12
    @respx.mock
    def test_edit_add_attachments(self, runner: CliRunner, tmp_path: pathlib.Path) -> None:
        _mock_storage()
        _mock_read(_FOR_EDIT_PATH, load_payload("post_for_edit_response.json"))
        route = mock_json("PUT", _EDIT_PATH, load_payload("edit_post_response.json"))
        (a,) = _files(tmp_path, "a.txt")
        result = runner.invoke(app, ["posts", "edit", str(_POST_ID), "--attach", a], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert _sent_body(route)["addAttachments"] == [_ref("a.txt")]

    # criterio: 04-C12
    @respx.mock
    def test_copy_add_attachments(self, runner: CliRunner, tmp_path: pathlib.Path) -> None:
        _mock_storage()
        _mock_read(_FOR_COPY_PATH, load_payload("post_for_copy_response.json"))
        route = mock_json("PUT", _COPY_PATH, load_payload("copy_post_response.json"))
        (a,) = _files(tmp_path, "a.txt")
        result = runner.invoke(app, ["posts", "copy", str(_POST_ID), "--attach", a], env=BASE_ENV)
        assert result.exit_code == 0, result.output
        assert _sent_body(route)["addAttachments"] == [_ref("a.txt")]

    # criterio: 04-C14
    @respx.mock
    def test_second_upload_fails_exits_11_without_write(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        storage = _mock_storage(httpx.Response(204), httpx.Response(400, text="<Error/>"))
        route = mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        a, b = _files(tmp_path, "a.txt", "b.pdf")
        result = runner.invoke(
            app,
            ["posts", "create", str(_COMMUNITY_ID), "--title", "T", "--attach", a, "--attach", b],
            env=BASE_ENV,
        )
        assert result.exit_code == _EXIT_UPLOAD
        assert "Upload of b.pdf failed" in result.output
        assert storage.call_count == 2  # noqa: PLR2004
        assert route.call_count == 0

    # criterio: 04-C03
    @respx.mock
    def test_attach_missing_file_is_usage_error(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        route = mock_json("POST", _CREATE_PATH, load_payload("create_post_response.json"))
        result = runner.invoke(
            app,
            ["posts", "create", str(_COMMUNITY_ID), "--attach", str(tmp_path / "manca.txt")],
            env=BASE_ENV,
        )
        assert result.exit_code == _EXIT_CONFIG
        assert route.call_count == 0
        assert len(respx.calls) == 0


_ATTACHMENTS_PATH = f"{_MANAGE}/edit-post-attachments/{_POST_ID}"


def _attachments_response() -> dict:  # type: ignore[type-arg]
    payload = load_payload("edit_post_attachments_response.json")
    added = payload["addedAttachments"][0]
    payload["updatedAttachments"] = [{**added, "id": 5, "name": "b.pdf", "versionNumber": 2}]
    payload["removedAttachmentIds"] = [9]
    return payload  # type: ignore[no-any-return]


class TestPostsEditAttachments:
    # criterio: 04-C13
    @respx.mock
    def test_add_update_remove_body_and_table(
        self, runner: CliRunner, snapshot: object, tmp_path: pathlib.Path
    ) -> None:
        storage = _mock_storage()
        route = mock_json("PUT", _ATTACHMENTS_PATH, _attachments_response())
        a, b = _files(tmp_path, "a.txt", "b.pdf")
        result = runner.invoke(
            app,
            [
                "posts", "edit-attachments", str(_POST_ID),
                "--add", a, "--update", f"5={b}", "--remove", "9",
            ],
            env=BASE_ENV,
        )  # fmt: skip
        assert result.exit_code == 0, result.output
        assert storage.call_count == 2  # noqa: PLR2004
        assert route.call_count == 1
        assert _sent_body(route) == {
            "addAttachments": [_ref("a.txt")],
            "updateAttachments": [{"attachmentId": 5, **_ref("b.pdf")}],
            "removeAttachmentIds": [9],
        }
        assert result.output == snapshot

    # criterio: 04-C13
    @respx.mock
    def test_json_output_full(self, runner: CliRunner, tmp_path: pathlib.Path) -> None:
        mock_json("PUT", _ATTACHMENTS_PATH, _attachments_response())
        result = runner.invoke(
            app,
            [
                "--output", "json", "posts", "edit-attachments", str(_POST_ID),
                "--remove", "9", "--full",
            ],
            env=BASE_ENV,
        )  # fmt: skip
        assert result.exit_code == 0, result.output
        data = json.loads(result.output)
        record = data[0] if isinstance(data, list) else data
        assert record["postId"] == _POST_ID
        assert record["removedAttachmentIds"] == [9]
        assert record["updatedAttachments"][0]["id"] == 5  # noqa: PLR2004

    # criterio: 04-C13
    @respx.mock
    def test_no_option_exits_2_without_requests(self, runner: CliRunner) -> None:
        route = mock_json("PUT", _ATTACHMENTS_PATH, _attachments_response())
        result = runner.invoke(app, ["posts", "edit-attachments", str(_POST_ID)], env=BASE_ENV)
        assert result.exit_code == _EXIT_CONFIG
        assert "--add, --remove or --update is required" in result.output
        assert route.call_count == 0
        assert len(respx.calls) == 0

    # criterio: 04-C13
    @respx.mock
    @pytest.mark.parametrize("value", ["b.pdf", "x=b.pdf"])
    def test_update_malformed_exits_2(
        self, runner: CliRunner, tmp_path: pathlib.Path, value: str
    ) -> None:
        route = mock_json("PUT", _ATTACHMENTS_PATH, _attachments_response())
        result = runner.invoke(
            app, ["posts", "edit-attachments", str(_POST_ID), "--update", value], env=BASE_ENV
        )
        assert result.exit_code == _EXIT_CONFIG
        assert "ID=PATH" in result.output
        assert route.call_count == 0
        assert len(respx.calls) == 0

    # criterio: 04-C13
    @respx.mock
    def test_update_missing_file_exits_2_without_requests(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        route = mock_json("PUT", _ATTACHMENTS_PATH, _attachments_response())
        result = runner.invoke(
            app,
            ["posts", "edit-attachments", str(_POST_ID), "--update", f"5={tmp_path / 'manca.pdf'}"],
            env=BASE_ENV,
        )
        assert result.exit_code == _EXIT_CONFIG
        assert route.call_count == 0
        assert len(respx.calls) == 0

    # criterio: 04-C14
    @respx.mock
    def test_failed_upload_exits_11_without_put(
        self, runner: CliRunner, tmp_path: pathlib.Path
    ) -> None:
        _mock_storage(httpx.Response(400, text="<Error/>"))
        route = mock_json("PUT", _ATTACHMENTS_PATH, _attachments_response())
        (a,) = _files(tmp_path, "a.txt")
        result = runner.invoke(
            app, ["posts", "edit-attachments", str(_POST_ID), "--add", a], env=BASE_ENV
        )
        assert result.exit_code == _EXIT_UPLOAD
        assert route.call_count == 0
