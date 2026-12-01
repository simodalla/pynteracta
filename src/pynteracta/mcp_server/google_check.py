# SPDX-License-Identifier: Apache-2.0
"""Google che non risponde alla verifica del token: ``503``, non ``401`` (spec 14, 14-C43).

fastmcp verifica il token Google di ogni richiesta presso Google (``tokeninfo``) e tratta un
errore di rete come un token non valido: risponde ``401`` e il client MCP rifà il login nel
browser. Sul campo è successo con due timeout di 10 secondi su circa 230 richieste.

Qui il trasporto HTTP della verifica annota sulla richiesta in corso un errore di rete o una
risposta ``5xx`` di Google, e il middleware esterno trasforma il ``401`` di quella richiesta in
``503`` con ``Retry-After``: il client riprova invece di rifare il login. Il server non ritenta.
Un token che Google rifiuta resta ``401``.

Non importa fastmcp: solo ``httpx2`` e i tipi ASGI di starlette.
"""

from __future__ import annotations

import json
from contextvars import ContextVar
from dataclasses import dataclass

import httpx2
from starlette.types import ASGIApp, Message, Receive, Scope, Send

RETRY_AFTER_SECONDS = 30
_SERVER_ERROR = 500
_UNAUTHORIZED = 401
_UNAVAILABLE = 503
GOOGLE_UNAVAILABLE_MESSAGE = (
    "cannot verify the sign-in with Google right now. Retry in a moment; there is no need to "
    "sign in again."
)
# Un errore JSON-RPC: l'SDK MCP dei client lo mostra così com'è invece di un errore generico.
_BODY = json.dumps(
    {
        "jsonrpc": "2.0",
        "id": None,
        "error": {"code": -32000, "message": f"The server {GOOGLE_UNAVAILABLE_MESSAGE}"},
    }
).encode()


@dataclass
class _Outcome:
    """L'esito delle verifiche di una richiesta; un oggetto mutabile, visto anche dai task figli."""

    google_unavailable: bool = False


_CURRENT: ContextVar[_Outcome | None] = ContextVar("pynteracta_google_check", default=None)


def _mark_unavailable() -> None:
    outcome = _CURRENT.get()
    if outcome is not None:
        outcome.google_unavailable = True


class OutageMarkingTransport(httpx2.AsyncBaseTransport):
    """Trasporto della verifica: annota un errore di rete o un ``5xx`` di Google e rilancia."""

    def __init__(self, inner: httpx2.AsyncBaseTransport) -> None:
        self._inner = inner

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        try:
            response = await self._inner.handle_async_request(request)
        except httpx2.TransportError:
            _mark_unavailable()
            raise
        if response.status_code >= _SERVER_ERROR:
            _mark_unavailable()
        return response

    async def aclose(self) -> None:
        await self._inner.aclose()


class GoogleOutageMiddleware:
    """Middleware ASGI puro: il ``401`` di una richiesta con Google non disponibile → ``503``."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        outcome = _Outcome()
        token = _CURRENT.set(outcome)
        replaced = False

        async def send_checked(message: Message) -> None:
            nonlocal replaced
            if replaced:
                # Il corpo del 401 originale non esce: la risposta è già stata mandata.
                return
            if (
                message["type"] == "http.response.start"
                and message["status"] == _UNAUTHORIZED
                and outcome.google_unavailable
            ):
                replaced = True
                await send(
                    {
                        "type": "http.response.start",
                        "status": _UNAVAILABLE,
                        "headers": [
                            (b"content-type", b"application/json"),
                            (b"content-length", str(len(_BODY)).encode()),
                            (b"retry-after", str(RETRY_AFTER_SECONDS).encode()),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": _BODY, "more_body": False})
                return
            await send(message)

        try:
            await self.app(scope, receive, send_checked)
        finally:
            _CURRENT.reset(token)
