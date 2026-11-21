# SPDX-License-Identifier: Apache-2.0
"""Tests for audit logging helpers in logging.py."""

from __future__ import annotations

import json
import logging
import logging.handlers
from pathlib import Path
from typing import ClassVar

import pytest
import structlog

from pynteracta.logging import (
    _AUDIT_LOGGER_NAME,
    build_audit_file_handler,
    redact_body,
    redaction_processor,
    setup_default_logging,
)

_FAKE_JWT = "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ1c2VyIn0.signature"
_REDACTED = "***REDACTED***"


class TestBuildAuditFileHandler:
    def test_returns_rotating_handler(self, tmp_path: Path) -> None:
        log_file = tmp_path / "audit.log"
        handler = build_audit_file_handler(log_file)
        assert isinstance(handler, logging.handlers.RotatingFileHandler)
        handler.close()

    def test_creates_parent_dirs(self, tmp_path: Path) -> None:
        log_file = tmp_path / "sub" / "dir" / "audit.log"
        handler = build_audit_file_handler(log_file)
        assert log_file.parent.exists()
        handler.close()

    def test_writes_json_lines(self, tmp_path: Path) -> None:
        log_file = tmp_path / "audit.log"
        handler = build_audit_file_handler(log_file, max_bytes=0, backup_count=0)

        audit_logger = logging.getLogger("pynteracta.audit.test_writes")
        audit_logger.setLevel(logging.DEBUG)
        audit_logger.propagate = False
        audit_logger.addHandler(handler)
        audit_logger.info("test event", extra={"_extra": "data"})
        handler.flush()
        handler.close()

        lines = [line for line in log_file.read_text().splitlines() if line.strip()]
        assert len(lines) >= 1
        parsed = json.loads(lines[0])
        assert "event" in parsed or "message" in parsed

    def test_respects_max_bytes(self, tmp_path: Path) -> None:
        log_file = tmp_path / "audit.log"
        # Very small max triggers rotation
        handler = build_audit_file_handler(log_file, max_bytes=1, backup_count=2)
        assert handler.maxBytes == 1
        assert handler.backupCount == 2  # noqa: PLR2004
        handler.close()

    def test_redaction_applied_to_file(self, tmp_path: Path) -> None:
        log_file = tmp_path / "audit.log"
        handler = build_audit_file_handler(log_file)

        audit_logger = logging.getLogger("pynteracta.audit.test_redaction_file")
        audit_logger.setLevel(logging.DEBUG)
        audit_logger.propagate = False
        audit_logger.addHandler(handler)
        # Log a record with a JWT in the message
        audit_logger.info(_FAKE_JWT)
        handler.flush()
        handler.close()

        content = log_file.read_text()
        assert _FAKE_JWT not in content
        assert _REDACTED in content


class TestRedactionProcessorHeaders:
    """Il processore structlog e l'handler di file ereditano le regole di ``redact_headers``."""

    _HEADERS: ClassVar[dict[str, str]] = {"Set-Cookie": "a=1; Secure", "X-Api-Key": "k"}

    # criterio: 01-C09
    def test_processor_redacts_cookie_and_api_key(self) -> None:
        event = redaction_processor(None, "info", {"event": "x", "headers": dict(self._HEADERS)})
        assert event["headers"] == {"Set-Cookie": f"a={_REDACTED}; Secure", "X-Api-Key": _REDACTED}

    # criterio: 01-C09
    def test_file_handler_redacts_cookie_and_api_key(self, tmp_path: Path) -> None:
        log_file = tmp_path / "audit.log"
        handler = build_audit_file_handler(log_file)

        stdlib_logger = logging.getLogger("pynteracta.audit.test_headers_file")
        stdlib_logger.setLevel(logging.DEBUG)
        stdlib_logger.propagate = False
        stdlib_logger.addHandler(handler)
        # Emette come il transport: evento structlog con la catena di setup_default_logging
        # (redazione, poi impacchettamento per ProcessorFormatter), senza configure() globale.
        wrap_for_formatter = structlog.stdlib.ProcessorFormatter.wrap_for_formatter
        audit_logger = structlog.wrap_logger(
            stdlib_logger,
            processors=[redaction_processor, wrap_for_formatter],
            wrapper_class=structlog.stdlib.BoundLogger,
        )
        audit_logger.info("audit.response", headers=dict(self._HEADERS))
        handler.flush()
        handler.close()

        parsed = json.loads(log_file.read_text().splitlines()[0])
        assert parsed["event"] == "audit.response"
        assert parsed["headers"] == {"Set-Cookie": f"a={_REDACTED}; Secure", "X-Api-Key": _REDACTED}


class TestRedactionProcessorBodies:
    """Il processore structlog e l'handler di file lasciano in chiaro l'``occToken`` (spec 07)."""

    _BODY: ClassVar[dict[str, object]] = {"occToken": 3, "token": "x"}
    _EXPECTED: ClassVar[dict[str, object]] = {"occToken": 3, "token": _REDACTED}

    # criterio: 07-C06
    def test_processor_keeps_occ_token_redacts_token(self) -> None:
        event = redaction_processor(None, "info", {"event": "x", "body": dict(self._BODY)})
        assert event["body"] == self._EXPECTED

    # criterio: 07-C06
    def test_file_handler_keeps_occ_token_redacts_token(self, tmp_path: Path) -> None:
        log_file = tmp_path / "audit.log"
        handler = build_audit_file_handler(log_file)

        stdlib_logger = logging.getLogger("pynteracta.audit.test_bodies_file")
        stdlib_logger.setLevel(logging.DEBUG)
        stdlib_logger.propagate = False
        stdlib_logger.addHandler(handler)
        wrap_for_formatter = structlog.stdlib.ProcessorFormatter.wrap_for_formatter
        audit_logger = structlog.wrap_logger(
            stdlib_logger,
            processors=[redaction_processor, wrap_for_formatter],
            wrapper_class=structlog.stdlib.BoundLogger,
        )
        audit_logger.info("audit.request", body=dict(self._BODY))
        handler.flush()
        handler.close()
        stdlib_logger.removeHandler(handler)

        parsed = json.loads(log_file.read_text().splitlines()[0])
        assert parsed["event"] == "audit.request"
        assert parsed["body"] == self._EXPECTED


class TestSetupDefaultLoggingAudit:
    def test_audit_false_no_audit_logger_handlers(self) -> None:
        # Remove any leftover handlers from previous tests
        audit_logger = logging.getLogger(_AUDIT_LOGGER_NAME)
        audit_logger.handlers.clear()

        setup_default_logging(audit=False)
        assert len(audit_logger.handlers) == 0

    def test_audit_true_adds_console_handler(self) -> None:
        audit_logger = logging.getLogger(_AUDIT_LOGGER_NAME)
        audit_logger.handlers.clear()

        setup_default_logging(audit=True)
        assert len(audit_logger.handlers) >= 1
        assert any(isinstance(h, logging.StreamHandler) for h in audit_logger.handlers)
        audit_logger.handlers.clear()

    def test_audit_file_adds_rotating_handler(self, tmp_path: Path) -> None:
        audit_logger = logging.getLogger(_AUDIT_LOGGER_NAME)
        audit_logger.handlers.clear()

        log_file = tmp_path / "audit.log"
        setup_default_logging(audit=True, audit_file=log_file)
        handler_types = [type(h) for h in audit_logger.handlers]
        assert logging.handlers.RotatingFileHandler in handler_types
        for h in audit_logger.handlers:
            h.close()
        audit_logger.handlers.clear()

    def test_audit_file_implies_audit_enabled(self, tmp_path: Path) -> None:
        audit_logger = logging.getLogger(_AUDIT_LOGGER_NAME)
        audit_logger.handlers.clear()

        log_file = tmp_path / "audit.log"
        setup_default_logging(audit=False, audit_file=log_file)
        assert len(audit_logger.handlers) >= 1
        for h in audit_logger.handlers:
            h.close()
        audit_logger.handlers.clear()

    def test_audit_raw_emits_warning(self, caplog: pytest.LogCaptureFixture) -> None:
        import pynteracta.logging as plog  # noqa: PLC0415

        plog._AUDIT_RAW_WARNED = False  # reset the global flag

        audit_logger = logging.getLogger(_AUDIT_LOGGER_NAME)
        audit_logger.handlers.clear()

        with caplog.at_level(logging.WARNING, logger="pynteracta"):
            setup_default_logging(audit=True, audit_raw=True)

        assert any("audit.redaction_disabled" in r.message for r in caplog.records)
        audit_logger.handlers.clear()
        plog._AUDIT_RAW_WARNED = False  # reset for other tests

    def test_audit_does_not_propagate(self) -> None:
        audit_logger = logging.getLogger(_AUDIT_LOGGER_NAME)
        audit_logger.handlers.clear()

        setup_default_logging(audit=True)
        assert not audit_logger.propagate
        audit_logger.handlers.clear()


class TestSetupDefaultLoggingIdempotent:
    """Chiamate ripetute non devono accumulare handler (la CLI la invoca due volte per comando)."""

    @staticmethod
    def _reset() -> tuple[logging.Logger, logging.Logger]:
        root = logging.getLogger("pynteracta")
        audit_logger = logging.getLogger(_AUDIT_LOGGER_NAME)
        for lg in (root, audit_logger):
            for h in list(lg.handlers):
                h.close()
            lg.handlers.clear()
        return root, audit_logger

    def test_second_call_replaces_console_handler(self) -> None:
        root, _ = self._reset()

        setup_default_logging(level="INFO")
        setup_default_logging(level="DEBUG")

        assert len(root.handlers) == 1
        assert root.level == logging.DEBUG
        self._reset()

    def test_second_call_replaces_audit_handlers(self, tmp_path: Path) -> None:
        _, audit_logger = self._reset()
        log_file = tmp_path / "audit.log"

        setup_default_logging(audit=True, audit_file=log_file)
        first_file_handlers = [
            h for h in audit_logger.handlers if isinstance(h, logging.handlers.RotatingFileHandler)
        ]
        setup_default_logging(audit=True, audit_file=log_file)

        stream_handlers = [
            h
            for h in audit_logger.handlers
            if type(h) is logging.StreamHandler  # RotatingFileHandler è una sottoclasse
        ]
        file_handlers = [
            h for h in audit_logger.handlers if isinstance(h, logging.handlers.RotatingFileHandler)
        ]
        assert len(stream_handlers) == 1
        assert len(file_handlers) == 1
        # il vecchio file handler è stato rimosso e chiuso (nessun descrittore trapelato)
        assert first_file_handlers[0] not in audit_logger.handlers
        assert first_file_handlers[0].stream is None
        self._reset()

    def test_second_call_without_audit_removes_audit_handlers(self, tmp_path: Path) -> None:
        _, audit_logger = self._reset()

        setup_default_logging(audit=True, audit_file=tmp_path / "audit.log")
        setup_default_logging(audit=False)

        assert audit_logger.handlers == []
        self._reset()

    def test_foreign_handlers_are_preserved(self) -> None:
        root, _ = self._reset()
        mine = logging.NullHandler()
        root.addHandler(mine)

        setup_default_logging()
        setup_default_logging()

        assert mine in root.handlers
        managed = [h for h in root.handlers if h is not mine]
        assert len(managed) == 1  # un solo handler gestito dalla libreria, oltre al mio
        self._reset()

    def test_event_emitted_once_after_two_calls(self, capsys: pytest.CaptureFixture[str]) -> None:
        self._reset()

        setup_default_logging(level="DEBUG", json=True)
        setup_default_logging(level="DEBUG", json=True)
        structlog.get_logger("pynteracta.test_idempotent").info("idempotent.probe")

        err = capsys.readouterr().err
        assert err.count("idempotent.probe") == 1
        self._reset()


class TestSetupDefaultLoggingStreams:
    """Caratterizzazione (spec 11, T01): gli handler della libreria scrivono su stderr."""

    def test_library_and_audit_console_lines_go_to_stderr(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        TestSetupDefaultLoggingIdempotent._reset()

        setup_default_logging("DEBUG", json=True, audit=True)
        structlog.get_logger("pynteracta.test_streams").debug("streams.library_probe")
        structlog.get_logger(_AUDIT_LOGGER_NAME).info("streams.audit_probe")

        captured = capsys.readouterr()
        assert "streams.library_probe" in captured.err
        assert "streams.audit_probe" in captured.err
        assert captured.out == ""
        TestSetupDefaultLoggingIdempotent._reset()


class TestSensitiveKeyCoverage:
    """Fix 1b (v0.9.3): the key regex must cover the auth payloads, not just ``token``."""

    @pytest.mark.parametrize(
        "key",
        [
            "accessToken",
            "access_token",
            "assertion",
            "jwt",
            "googleOAuth2Token",
            "password",
            "clientSecret",
            "privateKey",
            "signature",
            "policy",
        ],
    )
    # criterio: 04-C08
    def test_sensitive_keys_are_redacted(self, key: str) -> None:
        assert redact_body({key: _FAKE_JWT}) == {key: _REDACTED}

    @pytest.mark.parametrize("key", ["id", "title", "description", "email", "communityId"])
    def test_ordinary_keys_are_untouched(self, key: str) -> None:
        assert redact_body({key: "plain value"}) == {key: "plain value"}

    def test_google_opaque_token_is_redacted_by_key(self) -> None:
        """``ya29.`` values are not JWT-shaped, so only the key match can catch them."""
        body = {"googleOAuth2Token": "ya29.a0ARrdaM-opaque-value"}
        assert redact_body(body) == {"googleOAuth2Token": _REDACTED}

    def test_nested_payload_is_redacted(self) -> None:
        body = {"data": {"accessToken": _FAKE_JWT, "userId": 7}}
        assert redact_body(body) == {"data": {"accessToken": _REDACTED, "userId": 7}}
