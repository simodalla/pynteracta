# SPDX-License-Identifier: Apache-2.0
"""Log di accesso del server MCP di rete, al posto di quello di uvicorn (spec 14, RNF-014b).

Una riga per richiesta: metodo, percorso **senza query** (porta authorization code e
``state``), stato, durata e, se la richiesta è autenticata, l'identificativo opaco della
persona. Mai il ``sub``, l'email o il nome.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import structlog
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_log = structlog.get_logger("pynteracta.mcp_server.access")


def _subject(scope: Scope) -> str | None:
    user = scope.get("user")
    token = getattr(user, "access_token", None)
    subject = getattr(token, "subject", None)
    return subject if isinstance(subject, str) and subject else None


class AccessLogMiddleware:
    """Middleware ASGI puro: non bufferizza le risposte e lascia passare ``lifespan``."""

    def __init__(self, app: ASGIApp, opaque_id: Callable[[str], str]) -> None:
        self.app = app
        self._opaque_id = opaque_id

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        status = 0

        async def send_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = int(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, send_status)
        finally:
            fields: dict[str, Any] = {
                "method": scope["method"],
                "path": scope["path"],
                "status": status,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            }
            subject = _subject(scope)
            if subject is not None:
                fields["person"] = self._opaque_id(subject)
            _log.info("mcp.http.request", **fields)
