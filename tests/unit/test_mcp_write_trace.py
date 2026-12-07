# SPDX-License-Identifier: Apache-2.0
"""Traccia delle scritture del server MCP nei log (spec 18)."""

from __future__ import annotations

from typing import Any

import pytest
from structlog.testing import capture_logs

from pynteracta import exceptions as exc
from pynteracta.mcp_server import trace
from pynteracta.mcp_server.errors import (
    ArgumentError,
    WriteLimitReachedError,
    WriteNotAllowedError,
    WritePhase,
)
from pynteracta.mcp_server.writes import WriteGroup

_URL = "https://tenant.example/portal/api/external/v2/communication/tasks/manage/create-task/1"
_PATH = "communication/tasks/manage/create-task/1"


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
