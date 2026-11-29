# SPDX-License-Identifier: Apache-2.0
"""Limite di frequenza per persona sulle chiamate agli strumenti in rete (spec 14, RF-028e).

Ferma un agente in loop senza rallentare le altre persone: oltre ``limit`` chiamate negli
ultimi 60 secondi la chiamata di una persona riceve un errore ``rate_limited`` e non parte
alcuna richiesta verso Interacta. Il server non ritenta.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Any

from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_access_token
from fastmcp.server.middleware import CallNext, Middleware, MiddlewareContext

from pynteracta.mcp_server.errors import HINTS, RATE_LIMITED, format_error

WINDOW_SECONDS = 60.0


class PersonRateLimitMiddleware(Middleware):
    """Finestra scorrevole di 60 secondi per ``sub`` di Google sulle chiamate agli strumenti."""

    def __init__(self, limit: int, *, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit = limit
        self.clock = clock
        self._calls: defaultdict[str, deque[float]] = defaultdict(deque)
        self._guard = threading.Lock()

    def _allow(self, subject: str) -> bool:
        now = self.clock()
        with self._guard:
            calls = self._calls[subject]
            while calls and now - calls[0] >= WINDOW_SECONDS:
                calls.popleft()
            if len(calls) >= self.limit:
                return False
            calls.append(now)
            return True

    async def on_call_tool(
        self, context: MiddlewareContext[Any], call_next: CallNext[Any, Any]
    ) -> Any:
        token = get_access_token()
        if token is not None and token.subject and not self._allow(token.subject):
            raise ToolError(
                format_error(RATE_LIMITED, "Too many calls in the last minute", HINTS[RATE_LIMITED])
            )
        return await call_next(context)
