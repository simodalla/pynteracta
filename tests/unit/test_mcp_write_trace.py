# SPDX-License-Identifier: Apache-2.0
"""Traccia delle scritture del server MCP nei log (spec 18)."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from fastmcp import Client
from mcp_helpers import (
    PERSON_CAPTION,
    PERSON_EMAIL,
    SA_PROFILE,
    call,
    mock_sa_token,
    text_of,
    write_config,
)
from mcp_write_helpers import (
    ALLOWED,
    MIXED_OUTCOMES,
    MIXED_WRITES_CAP,
    OTHER,
    POST,
    SECRET_COMMENT,
    SECRET_FIELD,
    SECRET_TEXT,
    SECRET_TITLE,
    WRITE_TOOLS,
    WriteInteracta,
    log_lines,
    mixed_writes,
    write_calls,
)
from structlog.testing import capture_logs

from pynteracta import exceptions as exc
from pynteracta import mcp_server
from pynteracta.auth import GOOGLE_EXCHANGE_PATH
from pynteracta.logging import setup_default_logging
from pynteracta.mcp_server import trace
from pynteracta.mcp_server.errors import (
    ArgumentError,
    WriteLimitReachedError,
    WriteNotAllowedError,
    WritePhase,
    error_category,
)
from pynteracta.mcp_server.server import quiet_third_party_loggers
from pynteracta.mcp_server.writes import WriteGroup

_URL = "https://tenant.example/portal/api/external/v2/communication/tasks/manage/create-task/1"
_PATH = "communication/tasks/manage/create-task/1"
_TOKEN_URL = f"https://tenant.example/portal/api/external/v2/{GOOGLE_EXCHANGE_PATH}"


def _sent() -> WritePhase:
    write = WritePhase(tool="create_task", group=WriteGroup.TASKS)
    write.begin("POST", _PATH)
    return write


def _from_write(error: exc.InteractaError) -> exc.InteractaError:
    error.request_method = "POST"
    error.request_url = _URL
    return error


class TestWritePhase:
    def test_defaults_keep_the_old_shape(self) -> None:
        write = WritePhase()
        assert (write.tool, write.group, write.ids, write.dry_run) == ("", "", {}, False)

    def test_note_keeps_only_known_integer_ids(self) -> None:
        write = WritePhase(tool="edit_task", group=WriteGroup.TASKS)
        write.note(post_id=501, task_id=None)
        write.note(community_id=12, task_id=7001)
        assert write.ids == {"post_id": 501, "community_id": 12, "task_id": 7001}

    def test_instances_do_not_share_ids(self) -> None:
        first, second = WritePhase(), WritePhase()
        first.note(post_id=1)
        assert second.ids == {}


class TestOutcome:
    def test_nothing_sent_and_no_error_is_no_line(self) -> None:
        assert trace.write_outcome(WritePhase()) is None

    def test_sent_without_error_is_ok(self) -> None:
        assert trace.write_outcome(_sent()) == ("ok", None)

    def test_dry_run(self) -> None:
        write = WritePhase(dry_run=True)
        assert trace.write_outcome(write) == ("dry_run", None)

    @pytest.mark.parametrize(
        ("error", "expected"),
        [
            (WriteNotAllowedError(34), ("write_not_allowed", None)),
            (WriteLimitReachedError(2, idle_timeout=None), ("write_limit_reached", None)),
        ],
    )
    def test_refusals_of_the_defences(self, error: Exception, expected: tuple[str, None]) -> None:
        assert trace.write_outcome(WritePhase(), error) == expected

    @pytest.mark.parametrize(
        "error",
        [ArgumentError("title must not be empty"), exc.NotFoundError("no post", status_code=404)],
    )
    def test_errors_before_sending_are_no_line(self, error: Exception) -> None:
        assert trace.write_outcome(WritePhase(), error) is None

    @pytest.mark.parametrize(
        ("error", "expected"),
        [
            (exc.ConcurrencyError("409", status_code=409), ("conflict", None)),
            (exc.TransportError("timeout"), ("unknown_outcome", None)),
            (exc.ServerError("500", status_code=500), ("unknown_outcome", None)),
            (exc.PermissionError("403", status_code=403), ("error", "permission_denied")),
            (exc.ValidationError("400", status_code=400), ("error", "validation")),
            (ValueError("risposta illeggibile"), ("unknown_outcome", None)),
        ],
    )
    def test_errors_after_sending(self, error: Exception, expected: tuple[str, Any]) -> None:
        if isinstance(error, exc.InteractaError):
            error = _from_write(error)
        assert trace.write_outcome(_sent(), error) == expected

    @pytest.mark.parametrize(
        "error",
        [
            exc.AuthenticationError("401", status_code=401),
            exc.PermissionError("403", status_code=403),
            exc.TransportError("timeout"),
            exc.ServerError("500", status_code=500),
        ],
    )
    def test_error_of_another_request_after_begin_is_no_line(
        self, error: exc.InteractaError
    ) -> None:
        """Il rinnovo del token fallito prima della scrittura: nulla è partito, nessuna riga."""
        error.request_method = "POST"
        error.request_url = _TOKEN_URL
        assert trace.write_outcome(_sent(), error) is None

    def test_category_follows_the_transport(self) -> None:
        """La categoria della riga è quella che il client ha visto, con lo stesso ``mode``."""
        error = _from_write(exc.PermissionError("403", status_code=403))
        for mode in ("stdio", "http"):
            expected = error_category(
                error, phase="write", write_request=_sent().request, mode=mode
            )
            assert trace.write_outcome(_sent(), error, mode=mode) == ("error", expected)


@pytest.mark.usefixtures("fresh_loggers")
class TestLogWrite:
    # criterio: 18-C13
    def test_line_has_only_the_allowed_fields(self) -> None:
        write = WritePhase(tool="create_task", group=WriteGroup.TASKS)
        write.note(post_id=501, community_id=12, task_id=7002)
        # Un nome fuori dall'elenco chiuso non entra, nemmeno se finisce tra gli id.
        write.ids["assignee_user_id"] = 7
        write.ids["title"] = "Titolo-riservato"  # ty: ignore[invalid-assignment]
        with capture_logs() as logs:
            trace.log_write(write, "ok", person="a1b2c3d4e5f6")
        assert logs == [
            {
                "event": "mcp.write",
                "log_level": "info",
                "tool": "create_task",
                "group": "tasks",
                "outcome": "ok",
                "community_id": 12,
                "post_id": 501,
                "task_id": 7002,
                "person": "a1b2c3d4e5f6",
            }
        ]

    # criterio: 18-C13
    def test_unknown_fields_are_absent_not_empty(self) -> None:
        write = WritePhase(tool="add_comment", group=WriteGroup.COMMENTS)
        with capture_logs() as logs:
            trace.log_write(write, "error", category="permission_denied")
        assert logs == [
            {
                "event": "mcp.write",
                "log_level": "info",
                "tool": "add_comment",
                "group": "comments",
                "outcome": "error",
                "category": "permission_denied",
            }
        ]


_GROUP_OF = {
    "create_task": "tasks",
    "edit_task": "tasks",
    "delete_task": "tasks",
    "add_comment": "comments",
    "create_post": "posts",
    "edit_post": "posts",
    "execute_workflow_operation": "workflow",
    "edit_workflow_screen": "workflow",
}
_TASK = 7001
# Gli id che una scrittura riuscita deve portare, oltre alla community dell'allowlist.
_IDS_OF: dict[str, dict[str, int]] = {
    "create_task": {"post_id": POST, "task_id": _TASK},
    "edit_task": {"post_id": POST, "task_id": _TASK},
    "delete_task": {"post_id": POST, "task_id": _TASK},
    "add_comment": {"post_id": POST},
    "create_post": {},
    "edit_post": {"post_id": POST},
    "execute_workflow_operation": {"post_id": POST},
    "edit_workflow_screen": {"post_id": POST},
}
_CREATED = {"create_task": "task_id", "add_comment": "comment_id", "create_post": "post_id"}
_ALLOWED_FIELDS = {"event", "log_level", "tool", "group", "outcome", "category", *trace.ID_FIELDS}


@asynccontextmanager
async def _server(tmp_path: Path, **kwargs: Any) -> AsyncIterator[Client[Any]]:
    kwargs.setdefault("enable_writes", ["tasks", "comments", "posts", "workflow"])
    kwargs.setdefault("write_communities", [str(ALLOWED)])
    server = mcp_server.build_server(SA_PROFILE, config_file=write_config(tmp_path), **kwargs)
    async with Client(server) as client:
        yield client


async def _traced(
    tmp_path: Path,
    calls: list[tuple[str, dict[str, Any]]],
    interacta: WriteInteracta | None = None,
    **kwargs: Any,
) -> tuple[list[dict[str, Any]], list[Any], WriteInteracta]:
    """Esegue le chiamate e restituisce le righe ``mcp.write``, i risultati e Interacta."""
    mock_sa_token()
    interacta = interacta or WriteInteracta()
    respx.route().mock(side_effect=interacta)
    with capture_logs() as logs:
        async with _server(tmp_path, **kwargs) as client:
            results = [await call(client, tool, arguments) for tool, arguments in calls]
    return [line for line in logs if line["event"] == trace.EVENT], results, interacta


@pytest.mark.usefixtures("fresh_loggers")
class TestTraceOnStdio:
    # criterio: 18-C07
    @pytest.mark.asyncio
    @pytest.mark.parametrize("tool", WRITE_TOOLS)
    @respx.mock
    async def test_one_ok_line_per_write(self, tmp_path: Path, tool: str) -> None:
        lines, results, interacta = await _traced(tmp_path, [(tool, write_calls()[tool])])
        assert results[0].is_error is False, text_of(results[0])
        assert len(interacta.writes()) == 1
        assert len(lines) == 1
        line = lines[0]
        assert set(line) <= _ALLOWED_FIELDS
        assert (line["tool"], line["group"], line["outcome"]) == (tool, _GROUP_OF[tool], "ok")
        assert line["log_level"] == "info"
        assert line["community_id"] == ALLOWED
        for name, value in _IDS_OF[tool].items():
            assert line[name] == value
        if tool in _CREATED:
            created = results[0].structured_content[_CREATED[tool]]
            assert isinstance(created, int)
            assert line[_CREATED[tool]] == created

    # criterio: 18-C08
    @pytest.mark.asyncio
    @pytest.mark.parametrize("tool", WRITE_TOOLS)
    @pytest.mark.parametrize(
        ("failure", "outcome", "category"),
        [
            (httpx.Response(409, json={}), "conflict", None),
            (httpx.ReadTimeout("timed out"), "unknown_outcome", None),
            (httpx.Response(403, json={}), "error", "permission_denied"),
        ],
        ids=["409", "timeout", "403"],
    )
    @respx.mock
    async def test_failed_write_has_its_outcome(
        self, tmp_path: Path, tool: str, failure: Any, outcome: str, category: str | None
    ) -> None:
        lines, results, interacta = await _traced(
            tmp_path, [(tool, write_calls()[tool])], WriteInteracta(failure=failure)
        )
        assert results[0].is_error is True
        assert len(interacta.writes()) == 1
        assert len(lines) == 1
        assert (lines[0]["tool"], lines[0]["outcome"]) == (tool, outcome)
        assert lines[0].get("category") == category
        assert set(lines[0]) <= _ALLOWED_FIELDS

    # criterio: 18-C08
    @pytest.mark.asyncio
    @respx.mock
    async def test_unreadable_answer_is_unknown_outcome(self, tmp_path: Path) -> None:
        interacta = WriteInteracta(failure=httpx.Response(200, text="not json"))
        lines, results, _ = await _traced(
            tmp_path, [("add_comment", write_calls()["add_comment"])], interacta
        )
        assert text_of(results[0]).startswith("[unknown_outcome] ")
        assert [line["outcome"] for line in lines] == ["unknown_outcome"]

    # criterio: 18-C09
    @pytest.mark.asyncio
    @pytest.mark.parametrize("tool", WRITE_TOOLS)
    @respx.mock
    async def test_allowlist_refusal(self, tmp_path: Path, tool: str) -> None:
        lines, results, interacta = await _traced(
            tmp_path, [(tool, write_calls(OTHER)[tool])], WriteInteracta(community_id=OTHER)
        )
        assert text_of(results[0]).startswith("[write_not_allowed] ")
        assert interacta.writes() == []
        assert len(lines) == 1
        line = lines[0]
        assert (line["tool"], line["group"]) == (tool, _GROUP_OF[tool])
        assert line["outcome"] == "write_not_allowed"
        assert line["community_id"] == OTHER
        if tool == "create_post":
            assert "post_id" not in line

    # criterio: 18-C09
    @pytest.mark.asyncio
    @pytest.mark.parametrize("tool", WRITE_TOOLS)
    @respx.mock
    async def test_limit_refusal(self, tmp_path: Path, tool: str) -> None:
        calls = [("delete_task", write_calls()["delete_task"]), (tool, write_calls()[tool])]
        lines, results, interacta = await _traced(tmp_path, calls, max_writes=1)
        assert text_of(results[1]).startswith("[write_limit_reached] ")
        assert len(interacta.writes()) == 1
        assert [line["outcome"] for line in lines] == ["ok", "write_limit_reached"]
        assert (lines[1]["tool"], lines[1]["group"]) == (tool, _GROUP_OF[tool])

    # criterio: 18-C10
    @pytest.mark.asyncio
    @pytest.mark.parametrize("tool", WRITE_TOOLS)
    @respx.mock
    async def test_dry_run(self, tmp_path: Path, tool: str) -> None:
        lines, results, interacta = await _traced(
            tmp_path, [(tool, write_calls()[tool])], dry_run_writes=True
        )
        assert results[0].structured_content["dry_run"] is True
        assert interacta.writes() == []
        assert len(lines) == 1
        assert (lines[0]["tool"], lines[0]["outcome"]) == (tool, "dry_run")
        assert set(lines[0]) <= _ALLOWED_FIELDS

    # criterio: 18-C11
    @pytest.mark.asyncio
    @respx.mock
    async def test_reads_and_caller_errors_leave_no_line(self, tmp_path: Path) -> None:
        calls: list[tuple[str, dict[str, Any]]] = [
            ("get_post", {"post_id": POST}),
            ("get_task", {"task_id": _TASK}),
            ("get_post_for_edit", {"post_id": POST}),
            ("get_current_identity", {}),
            # Argomenti non validi.
            ("create_task", {**write_calls()["create_task"], "assignee_group_id": 3}),
            ("edit_task", {"task_id": _TASK, "occ_token": 3}),
            ("add_comment", {"post_id": POST, "text": "  "}),
            ("edit_post", {"post_id": POST, "occ_token": 5}),
            ("edit_workflow_screen", {"post_id": POST, "screen_occ_token": 7, "screen_fields": {}}),
            # Validazione dei campi.
            ("create_post", {**write_calls()["create_post"], "custom_fields": {"999999": "x"}}),
            ("edit_post", {**write_calls()["edit_post"], "custom_fields": {"999999": "x"}}),
            (
                "edit_workflow_screen",
                {**write_calls()["edit_workflow_screen"], "screen_fields": {"999999": "x"}},
            ),
        ]
        lines, results, interacta = await _traced(tmp_path, calls)
        assert [result.is_error for result in results] == [False] * 4 + [True] * 8
        for result in results[4:]:
            assert text_of(result).startswith("[validation] "), text_of(result)
        assert interacta.writes() == []
        assert lines == []


@pytest.mark.usefixtures("clean_logging")
class TestNoContentOnStdio:
    # criterio: 18-C12
    # criterio: 18-C13
    @pytest.mark.asyncio
    @pytest.mark.parametrize("dry_run", [False, True], ids=["invio", "prova"])
    @respx.mock
    async def test_trace_has_no_person_and_logs_no_content(
        self,
        tmp_path: Path,
        dry_run: bool,
        capsys: pytest.CaptureFixture[str],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        caplog.set_level(logging.DEBUG)
        setup_default_logging("DEBUG", json=True)
        quiet_third_party_loggers()
        mock_sa_token()
        interacta = WriteInteracta()
        respx.route().mock(side_effect=interacta)
        async with _server(tmp_path, max_writes=MIXED_WRITES_CAP, dry_run_writes=dry_run) as client:
            if dry_run:
                for tool, arguments in write_calls().items():
                    await call(client, tool, arguments)
            else:
                await mixed_writes(lambda tool, arguments: call(client, tool, arguments), interacta)
        captured = capsys.readouterr()
        logs = captured.err + captured.out + caplog.text
        lines = log_lines(captured.err, trace.EVENT)
        expected = {"dry_run"} if dry_run else MIXED_OUTCOMES
        assert {line["outcome"] for line in lines} == expected
        for line in lines:
            assert "person" not in line
        values = (SECRET_TITLE, SECRET_TEXT, SECRET_COMMENT, SECRET_FIELD, "riservato")
        for value in (*values, PERSON_EMAIL, PERSON_CAPTION, "Rossi"):
            assert value not in logs, value


class TestTraceNeverChangesTheResult:
    """Un errore nello scrivere la riga non tocca l'esito dello strumento."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("failure", [None, httpx.Response(409, json={})], ids=["ok", "409"])
    @pytest.mark.parametrize("broken", ["log_write", "write_outcome"])
    @respx.mock
    async def test_failing_trace_keeps_the_outcome_of_the_write(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: Any, broken: str
    ) -> None:
        def broken_trace(*_args: Any, **_kwargs: Any) -> Any:
            raise BrokenPipeError("standard error chiuso")

        monkeypatch.setattr(trace, broken, broken_trace)
        mock_sa_token()
        interacta = WriteInteracta(failure=failure)
        respx.route().mock(side_effect=interacta)
        async with _server(tmp_path) as client:
            result = await call(client, "create_task", write_calls()["create_task"])
        assert len(interacta.writes()) == 1
        if failure is None:
            assert result.is_error is False, text_of(result)
            assert result.structured_content["task_id"] == _TASK
        else:
            assert text_of(result).startswith("[conflict] ")

    @pytest.mark.asyncio
    @respx.mock
    async def test_failing_trace_keeps_a_refusal(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken_trace(*_args: Any, **_kwargs: Any) -> Any:
            raise BrokenPipeError("standard error chiuso")

        monkeypatch.setattr(trace, "log_write", broken_trace)
        mock_sa_token()
        interacta = WriteInteracta(community_id=OTHER)
        respx.route().mock(side_effect=interacta)
        async with _server(tmp_path) as client:
            result = await call(client, "add_comment", write_calls(OTHER)["add_comment"])
        assert text_of(result).startswith("[write_not_allowed] ")
        assert interacta.writes() == []
