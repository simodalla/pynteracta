# SPDX-License-Identifier: Apache-2.0
"""Limiti per persona sulle chiamate agli strumenti in rete (spec 14, RF-028d, RF-028e).

Il limite di frequenza ferma un agente in loop senza rallentare le altre persone: oltre
``limit`` chiamate negli ultimi 60 secondi la chiamata di una persona riceve un errore
``rate_limited`` e non parte alcuna richiesta verso Interacta. Il server non ritenta.

La coda per persona fa passare le chiamate di una persona una alla volta, tenendo quelle in
attesa fuori dal pool di thread.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Any

import anyio
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_access_token
from fastmcp.server.middleware import CallNext, Middleware, MiddlewareContext

from pynteracta.mcp_server.errors import HINTS, RATE_LIMITED, format_error
from pynteracta.mcp_server.writes import WriteBudget

WINDOW_SECONDS = 60.0


class WriteActivityMiddleware(Middleware):
    """Ogni chiamata agli strumenti di una persona rimanda l'azzeramento del suo tetto.

    Il tetto di scritture in rete è per ``sub`` e riparte dopo ``session_idle_timeout`` senza
    chiamate della persona (RF-031): qualunque chiamata, anche una lettura o una rifiutata dal
    limite di frequenza, è attività. La chiusura della sessione della persona non lo tocca.
    """

    def __init__(self, budget: WriteBudget) -> None:
        self.budget = budget

    async def on_call_tool(
        self, context: MiddlewareContext[Any], call_next: CallNext[Any, Any]
    ) -> Any:
        token = get_access_token()
        if token is not None and token.subject:
            self.budget.touch(token.subject)
        return await call_next(context)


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


class PersonQueueMiddleware(Middleware):
    """Una chiamata agli strumenti alla volta per persona, in attesa fuori dal pool di thread.

    Gli strumenti sono sincroni e fastmcp li esegue in un pool di thread. Il lock della sessione
    della persona si prende dentro il thread: da solo, ogni chiamata in attesa terrebbe un
    thread, e le molte chiamate in coda di una persona fermerebbero quelle delle altre. Qui le
    chiamate di una persona aspettano il proprio turno su un lock asincrono, prima di entrare
    nel pool (RF-028d). Gira nel ciclo degli eventi: il registro non ha bisogno di una guardia.
    """

    def __init__(self) -> None:
        self._locks: dict[str, anyio.Lock] = {}
        # Chiamate in corso o in attesa per persona: a zero il lock si toglie dal registro.
        self.waiting: dict[str, int] = {}

    async def on_call_tool(
        self, context: MiddlewareContext[Any], call_next: CallNext[Any, Any]
    ) -> Any:
        token = get_access_token()
        if token is None or not token.subject:
            return await call_next(context)
        subject = token.subject
        lock = self._locks.setdefault(subject, anyio.Lock())
        self.waiting[subject] = self.waiting.get(subject, 0) + 1
        try:
            async with lock:
                return await call_next(context)
        finally:
            self.waiting[subject] -= 1
            if self.waiting[subject] == 0:
                del self.waiting[subject]
                del self._locks[subject]
