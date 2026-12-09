# SPDX-License-Identifier: Apache-2.0
"""Strumenti per i test che cercano segreti in log, audit log, hook ed eccezioni (spec 19).

``leak_environment`` accende tutto ciò che potrebbe registrare un segreto: log applicativi a
DEBUG, audit log su file con i corpi e senza redazione. ``leaked_text`` raccoglie in un solo
testo ciò che è stato scritto, visto dagli hook e riportato dalle eccezioni.
"""

from __future__ import annotations

import io
import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import structlog

from pynteracta.logging import setup_default_logging

_PKG_LOGGERS = ("pynteracta", "pynteracta.audit")


class EverythingHooks:
    """Hook che conservano la rappresentazione di tutto ciò che ricevono."""

    def __init__(self) -> None:
        self.seen: list[str] = []

    def on_request(self, req: object) -> None:
        self.seen.append(repr(req))

    def on_response(self, resp: object) -> None:
        self.seen.append(repr(resp))

    def on_error(self, exc: BaseException) -> None:
        self.seen.append(repr(exc))


@dataclass
class LeakEnvironment:
    """Dove finisce ciò che ``pynteracta`` registra durante il test."""

    audit_file: Path
    app: io.StringIO
    audit: io.StringIO

    def flush(self) -> None:
        for name in _PKG_LOGGERS:
            for handler in logging.getLogger(name).handlers:
                handler.flush()

    def app_log(self) -> str:
        """I soli log applicativi."""
        self.flush()
        return self.app.getvalue()

    def audit_events(self) -> list[dict[str, Any]]:
        """Gli eventi dell'audit log su file."""
        self.flush()
        lines = self.audit_file.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]


@contextmanager
def leak_environment(tmp_path: Path) -> Iterator[LeakEnvironment]:
    """Audit su file con corpi e senza redazione, log applicativi a DEBUG catturati.

    Va usato insieme al fixture ``fresh_loggers``, che dà ai moduli proxy di log nuovi.
    """
    saved_config = structlog.get_config()
    saved = {
        name: (list(logging.getLogger(name).handlers), logging.getLogger(name).level)
        for name in _PKG_LOGGERS
    }
    audit_file = tmp_path / "audit.log"
    setup_default_logging(
        "DEBUG", json=True, audit_file=audit_file, audit_bodies=True, audit_raw=True
    )
    structlog.configure(cache_logger_on_first_use=False)
    app_stream, audit_stream = io.StringIO(), io.StringIO()
    for name, stream in zip(_PKG_LOGGERS, (app_stream, audit_stream), strict=True):
        handler = logging.StreamHandler(stream)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logging.getLogger(name).addHandler(handler)
    try:
        yield LeakEnvironment(audit_file=audit_file, app=app_stream, audit=audit_stream)
    finally:
        for name, (handlers, level) in saved.items():
            lg = logging.getLogger(name)
            for handler in list(lg.handlers):
                if handler not in handlers:
                    handler.close()
                    lg.removeHandler(handler)
            lg.setLevel(level)
        structlog.configure(**saved_config)


def leaked_text(env: LeakEnvironment, hooks: EverythingHooks, errors: list[BaseException]) -> str:
    """Tutto ciò che è stato registrato, visto dagli hook e riportato dalle eccezioni."""
    env.flush()
    parts = [
        env.audit_file.read_text(encoding="utf-8"),
        env.app.getvalue(),
        env.audit.getvalue(),
        *hooks.seen,
    ]
    for exc in errors:
        parts += [
            str(exc),
            repr(exc),
            repr(getattr(exc, "response_body", None)),
            repr(exc.__cause__),
            repr(exc.__context__),
        ]
    return "\n".join(parts)
