# SPDX-License-Identifier: Apache-2.0
"""Google che non risponde al server di rete: ``503``, non ``401`` (spec 14, 14-C43, 14-C47).

fastmcp verifica il token Google di ogni richiesta presso Google (``tokeninfo``) e tratta un
errore di rete come un token non valido: risponde ``401`` e il client MCP rifà il login nel
browser. Sul campo è successo con due timeout di 10 secondi su circa 230 richieste.

Qui il client HTTP della verifica annota sulla richiesta in corso un errore di rete o una
risposta ``5xx`` di Google, e il middleware esterno trasforma il ``401`` di quella richiesta in
``503`` con ``Retry-After``: il client riprova invece di rifare il login. Lo stesso per un
rinnovo (``POST /token``) a cui Google non risponde: il provider lo annota e il ``400`` diventa
``503`` con l'errore ``temporarily_unavailable``. Il server non ritenta. Un token che Google
rifiuta resta ``401``.

Non importa fastmcp: solo ``httpx2`` e i tipi ASGI di starlette.
"""

from __future__ import annotations

import json
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

import httpx2
from starlette.types import ASGIApp, Message, Receive, Scope, Send

RETRY_AFTER_SECONDS = 30
_SERVER_ERROR = 500
_BAD_REQUEST = 400
_UNAUTHORIZED = 401
_UNAVAILABLE = 503
GOOGLE_UNAVAILABLE_MESSAGE = (
    "cannot verify the sign-in with Google right now. Retry in a moment; there is no need to "
    "sign in again."
)
RENEWAL_UNAVAILABLE_MESSAGE = (
    "cannot renew the sign-in with Google right now. Retry in a moment; there is no need to "
    "sign in again."
)
# Un errore JSON-RPC: l'SDK MCP dei client lo mostra così com'è invece di un errore generico.
_VERIFY_BODY = json.dumps(
    {
        "jsonrpc": "2.0",
        "id": None,
        "error": {"code": -32000, "message": f"The server {GOOGLE_UNAVAILABLE_MESSAGE}"},
    }
).encode()
# Un errore OAuth (RFC 6749 §5.2), per il token endpoint.
_RENEWAL_BODY = json.dumps(
    {
        "error": "temporarily_unavailable",
        "error_description": f"The server {RENEWAL_UNAVAILABLE_MESSAGE}",
    }
).encode()


@dataclass
class _Outcome:
    """L'esito di una richiesta verso Google; un oggetto mutabile, visto anche dai task figli."""

    google_unavailable: bool = False
    renewal_unavailable: bool = False


_CURRENT: ContextVar[_Outcome | None] = ContextVar("pynteracta_google_check", default=None)


def _mark_unavailable() -> None:
    outcome = _CURRENT.get()
    if outcome is not None:
        outcome.google_unavailable = True


def mark_renewal_unavailable() -> None:
    """Annota sulla richiesta in corso che Google non ha risposto al rinnovo dei token."""
    outcome = _CURRENT.get()
    if outcome is not None:
        outcome.renewal_unavailable = True


class OutageMarkingClient(httpx2.AsyncClient):
    """Il client della verifica: annota un errore di rete o un ``5xx`` di Google e rilancia.

    Annota in ``send()``, che legge anche il corpo: così vede pure un timeout nella lettura
    della risposta. Non impone un trasporto: senza, ``httpx2`` rispetta i proxy dell'ambiente
    (``HTTPS_PROXY``), come il client con cui fastmcp scambia il codice e rinnova.
    """

    async def send(self, request: httpx2.Request, **kwargs: Any) -> httpx2.Response:
        try:
            response = await super().send(request, **kwargs)
        except httpx2.TransportError:
            _mark_unavailable()
            raise
        if response.status_code >= _SERVER_ERROR:
            _mark_unavailable()
        return response


def _replacement(status: int, outcome: _Outcome) -> bytes | None:
    """Il corpo del ``503`` che sostituisce la risposta, o ``None`` se resta com'è."""
    if status == _UNAUTHORIZED and outcome.google_unavailable:
        return _VERIFY_BODY
    if status == _BAD_REQUEST and outcome.renewal_unavailable:
        return _RENEWAL_BODY
    return None


class GoogleOutageMiddleware:
    """Middleware ASGI puro: ``503`` al posto del ``401`` di una verifica, o del ``400`` di un
    rinnovo, quando Google non ha risposto."""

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
                # Il corpo della risposta originale non esce: il 503 è già stato mandato.
                return
            body = None
            if message["type"] == "http.response.start":
                body = _replacement(message["status"], outcome)
            if body is None:
                await send(message)
                return
            replaced = True
            await send(
                {
                    "type": "http.response.start",
                    "status": _UNAVAILABLE,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                        (b"retry-after", str(RETRY_AFTER_SECONDS).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body, "more_body": False})

        try:
            await self.app(scope, receive, send_checked)
        finally:
            _CURRENT.reset(token)
