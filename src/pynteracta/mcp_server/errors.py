# SPDX-License-Identifier: Apache-2.0
"""Traduzione degli errori in risultati leggibili da un modello (RF-027d).

Ogni errore torna al client MCP come ``ToolError`` con un testo a forma fissa::

    [<category>] <message> — What to do: <hint>. (HTTP <status>, request id <id>)

Nel testo non entrano mai il body della risposta, l'URL completo, la traccia dello stack, token
o segreti: solo la categoria, il messaggio della libreria (già redatto, qui ripulito dagli URL),
cosa fare, lo stato HTTP e il ``request_id``. Di un ``400`` con ``validationErrors`` entrano
solo il codice e il campo di ogni voce (le prime cinque), mai valori o messaggi.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal
from urllib.parse import urlsplit

import pydantic
from fastmcp.exceptions import ToolError
from fastmcp.exceptions import ValidationError as FastMCPValidationError
from fastmcp.server.middleware import CallNext, Middleware, MiddlewareContext

from pynteracta import exceptions as exc
from pynteracta.auth import GOOGLE_EXCHANGE_PATH
from pynteracta.logging import redact_string

Phase = Literal["read", "write"]
Mode = Literal["stdio", "http"]

AUTHENTICATION = "authentication"
CONFIGURATION = "configuration"
PERMISSION_DENIED = "permission_denied"
NOT_FOUND = "not_found"
VALIDATION = "validation"
CONFLICT = "conflict"
UNKNOWN_OUTCOME = "unknown_outcome"
NETWORK = "network"
SERVER_ERROR = "server_error"
RATE_LIMITED = "rate_limited"
WRITE_NOT_ALLOWED = "write_not_allowed"
WRITE_LIMIT_REACHED = "write_limit_reached"

_LOGIN_HINT = "Run `pynteracta auth login --google` in a terminal, outside this server, then retry"
# In rete il login lo fa il client MCP verso il server, non un comando nel terminale (RF-028f).
_NETWORK_LOGIN_HINT = (
    "Sign in again from your MCP client (reconnect or re-authenticate the server), then retry"
)
_REPLACE_SECRET_HINT = (
    "Run `pynteracta auth login --google --replace-client-secret` in a terminal, outside this "
    "server, then retry"
)

HINTS: dict[str, str] = {
    AUTHENTICATION: _LOGIN_HINT,
    CONFIGURATION: "Fix the local setup named in the message, outside this server, then retry",
    PERMISSION_DENIED: "The current identity lacks the permission: do not retry",
    NOT_FOUND: "Check the id",
    VALIDATION: "Fix the arguments named in the message and call the tool again",
    CONFLICT: (
        "The task changed after it was read: read it again with get_task and decide again. "
        "Nothing was retried"
    ),
    UNKNOWN_OUTCOME: (
        "The write may or may not have been applied. Do not repeat it without first checking "
        "the state of the task"
    ),
    NETWORK: "Retry later; this server does not retry by itself",
    SERVER_ERROR: "Retry later",
    RATE_LIMITED: "Wait a minute before calling again; this server does not retry by itself",
    WRITE_NOT_ALLOWED: (
        "Do not retry: this community is not enabled for writes on this server. Ask whoever "
        "runs the server if it should be"
    ),
    WRITE_LIMIT_REACHED: (
        "Tell the person; do not retry. A restarted server starts again from the full limit"
    ),
}
_NETWORK_LIMIT_HINT = (
    "Tell the person; do not retry. The count starts again after the pause named in the message"
)

_URL_RE = re.compile(r"https?://[^\s\"'<>]+")


class ArgumentError(Exception):
    """Argomenti di uno strumento rifiutati dal server MCP prima di qualunque richiesta."""


class WriteNotAllowedError(ArgumentError):
    """Scrittura su una community fuori dall'allowlist, rifiutata prima di scrivere (spec 15)."""

    def __init__(self, community_id: int) -> None:
        self.community_id = community_id
        super().__init__(f"Community {community_id} is not enabled for writes on this server")


class WriteLimitReachedError(ArgumentError):
    """Tetto di scritture della sessione raggiunto, prima di scrivere (spec 15).

    ``idle_timeout`` è la pausa senza chiamate che azzera il conteggio in rete; ``None`` su
    stdio, dove il conteggio dura quanto il processo.
    """

    def __init__(self, max_writes: int, *, idle_timeout: float | None) -> None:
        self.max_writes = max_writes
        self.idle_timeout = idle_timeout
        message = f"The limit of {max_writes} writes for this session is reached"
        if idle_timeout is None:
            message += "; it lasts until the server is restarted"
        else:
            minutes = max(round(idle_timeout / 60), 1)
            message += f"; it starts again after {minutes} minutes without calls"
        super().__init__(message)


@dataclass(frozen=True)
class WriteRequest:
    """La richiesta di scrittura di uno strumento: metodo HTTP e percorso relativo all'API."""

    method: str
    path: str

    def matches(self, error: exc.InteractaError) -> bool:
        """Dice se ``error`` è nato da questa richiesta.

        Un errore senza i dati della richiesta conta come nato dalla scrittura: non si può
        escludere che sia partita (RNF-009).
        """
        if error.request_method is None or error.request_url is None:
            return True
        same_method = error.request_method.upper() == self.method.upper()
        return same_method and urlsplit(error.request_url).path.endswith("/" + self.path)


@dataclass
class WritePhase:
    """Dice a che punto è uno strumento di scrittura quando un errore lo interrompe.

    Finché ``request`` è ``None`` lo strumento sta validando o rileggendo (fase di lettura);
    :meth:`begin` va chiamata subito prima della richiesta di scrittura. ``conflict_hint`` e
    ``outcome_hint`` dicono, per lo strumento, che cosa rileggere dopo un conflitto e che cosa
    controllare dopo un esito sconosciuto; i predefiniti sono quelli dei task.
    """

    request: WriteRequest | None = None
    conflict_hint: str = HINTS[CONFLICT]
    outcome_hint: str = HINTS[UNKNOWN_OUTCOME]
    # Per la traccia delle scritture (spec 18): nome dello strumento, gruppo, id noti e prova.
    tool: str = ""
    group: str = ""
    ids: dict[str, int] = field(default_factory=dict)
    dry_run: bool = False

    def begin(self, method: str, path: str) -> None:
        """Segna l'inizio della richiesta di scrittura."""
        self.request = WriteRequest(method, path)

    def note(self, **ids: int | None) -> None:
        """Annota gli id che lo strumento conosce (community, post, task, commento).

        Un id ``None`` non si annota. Nella traccia entrano solo i nomi ammessi da
        :mod:`~pynteracta.mcp_server.trace`.
        """
        self.ids.update({name: value for name, value in ids.items() if value is not None})


def classify(  # noqa: PLR0911
    error: Exception, *, phase: Phase = "read", write_request: WriteRequest | None = None
) -> str:
    """La categoria di un errore.

    In fase di scrittura un timeout, un errore di rete o un ``5xx`` sulla richiesta di scrittura
    è un esito sconosciuto; lo stesso errore su un'altra richiesta (rinnovo del token) no, perché
    nulla è stato inviato.
    """
    if isinstance(error, WriteNotAllowedError):
        return WRITE_NOT_ALLOWED
    if isinstance(error, WriteLimitReachedError):
        return WRITE_LIMIT_REACHED
    if isinstance(error, ArgumentError):
        return VALIDATION
    if (
        phase == "write"
        and isinstance(error, (exc.TransportError, exc.ServerError))
        and (write_request is None or write_request.matches(error))
    ):
        return UNKNOWN_OUTCOME
    if isinstance(error, exc.AuthenticationError):
        return AUTHENTICATION
    if isinstance(error, exc.ConfigurationError):
        return CONFIGURATION
    if isinstance(error, exc.PermissionError):
        return PERMISSION_DENIED
    if isinstance(error, exc.NotFoundError):
        return NOT_FOUND
    if isinstance(error, exc.ValidationError):
        return VALIDATION
    if isinstance(error, exc.ConcurrencyError):
        return CONFLICT
    if isinstance(error, exc.TransportError):
        return NETWORK
    return SERVER_ERROR


def format_error(
    category: str,
    message: str,
    hint: str,
    *,
    status: int | None = None,
    request_id: str | None = None,
) -> str:
    """Il testo a forma fissa di un errore; le parti tra parentesi solo se presenti."""
    text = f"[{category}] {message} — What to do: {hint}."
    details = []
    if status is not None:
        details.append(f"HTTP {status}")
    if request_id:
        details.append(f"request id {request_id}")
    if details:
        text += f" ({', '.join(details)})"
    return text


def _safe_message(error: Exception) -> str:
    """Il messaggio dell'errore senza token e con gli URL ridotti a schema e host."""

    def _origin(match: re.Match[str]) -> str:
        parts = urlsplit(match.group(0))
        return f"{parts.scheme}://{parts.netloc}"

    message = redact_string(str(error)).strip().rstrip(".")
    return _URL_RE.sub(_origin, message) or type(error).__name__


# Voci di ``validationErrors`` riportate al modello; le altre sono solo contate.
_MAX_VALIDATION_ENTRIES = 5
# Codici e nomi di campo passano solo se hanno forma di identificatore: il resto delle voci
# (``defaultMessage``, ``args``, ``externalId``) può contenere dati e non entra mai nel testo.
_CODE_RE = re.compile(r"[A-Z][A-Z0-9_]{0,63}")
_FIELD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_.]{0,63}")


def _validation_entry(entry: Any) -> str | None:
    """Una voce di ``validationErrors`` come ``<CODE> on field <rif>``, o ``None``.

    Il riferimento è ``customFieldId`` (l'id che il modello usa in ``custom_fields`` e
    ``screen_fields``) se c'è, altrimenti ``field`` (per esempio ``description``).
    """
    if not isinstance(entry, dict):
        return None
    code = entry.get("code")
    code = code if isinstance(code, str) and _CODE_RE.fullmatch(code) else None
    field_id = entry.get("customFieldId")
    field = entry.get("field")
    if isinstance(field_id, int) and not isinstance(field_id, bool):
        reference: str | None = str(field_id)
    elif isinstance(field, str) and _FIELD_RE.fullmatch(field):
        reference = field
    else:
        reference = None
    if reference is None:
        return code
    return f"{code or 'REJECTED'} on field {reference}"


def _validation_details(body: Any) -> str:
    """Codici e campi delle voci di ``validationErrors``, o stringa vuota (RF-027d).

    Il body di Interacta è ``{"validationErrors": {"list": [...]}}``; si accetta anche la lista
    senza involucro. Un body diverso o senza voci utili non aggiunge nulla al messaggio.
    """
    errors = body.get("validationErrors") if isinstance(body, dict) else None
    if isinstance(errors, dict):
        errors = errors.get("list")
    if not isinstance(errors, list):
        return ""
    parts = [part for part in map(_validation_entry, errors) if part]
    if not parts:
        return ""
    text = "; ".join(parts[:_MAX_VALIDATION_ENTRIES])
    if len(parts) > _MAX_VALIDATION_ENTRIES:
        text += f"; and {len(parts) - _MAX_VALIDATION_ENTRIES} more"
    return text


def _hint(category: str, message: str, mode: Mode, write: WritePhase | None = None) -> str:
    if write is not None and category == CONFLICT:
        return write.conflict_hint
    if write is not None and category == UNKNOWN_OUTCOME:
        return write.outcome_hint
    if category == WRITE_LIMIT_REACHED and mode == "http":
        return _NETWORK_LIMIT_HINT
    if category == AUTHENTICATION and mode == "http":
        return _NETWORK_LOGIN_HINT
    if category == AUTHENTICATION and "invalid_client" in message:
        return _REPLACE_SECRET_HINT
    return HINTS[category]


_UNREADABLE_WRITE = "The write request was sent but its response could not be read"


def unknown_outcome_error(write: WritePhase | None = None) -> ToolError:
    """L'esito sconosciuto di una scrittura partita la cui risposta non si legge (RNF-009).

    Il messaggio è fisso: i dettagli dell'eccezione possono contenere la risposta di Interacta.
    Il suggerimento è quello della ``WritePhase`` dello strumento, se data.
    """
    hint = write.outcome_hint if write is not None else HINTS[UNKNOWN_OUTCOME]
    return ToolError(format_error(UNKNOWN_OUTCOME, _UNREADABLE_WRITE, hint))


def _exchange_rejected(error: Exception) -> bool:
    """Dice se l'errore è il rifiuto dello scambio del token Google da parte di Interacta."""
    if not isinstance(error, (exc.AuthenticationError, exc.PermissionError)):
        return False
    url = error.request_url or ""
    return urlsplit(url).path.endswith("/" + GOOGLE_EXCHANGE_PATH)


def error_category(
    error: Exception,
    *,
    phase: Phase = "read",
    write_request: WriteRequest | None = None,
    mode: Mode = "stdio",
) -> str:
    """La categoria di un errore per il trasporto ``mode``.

    È quella di :func:`classify`, salvo in rete il rifiuto dello scambio del token Google
    (``401`` o ``403``, per esempio un account non collegato a un utente Interacta), che si
    risolve rifacendo il login (RF-028f). L'errore dello strumento e la traccia delle scritture
    la prendono da qui, così dicono la stessa cosa.
    """
    if mode == "http" and _exchange_rejected(error):
        return AUTHENTICATION
    return classify(error, phase=phase, write_request=write_request)


def tool_error(
    error: Exception,
    *,
    phase: Phase = "read",
    write_request: WriteRequest | None = None,
    mode: Mode = "stdio",
    write: WritePhase | None = None,
) -> ToolError:
    """Il ``ToolError`` da sollevare per un errore tipizzato della libreria o degli argomenti.

    ``mode`` è il trasporto del server: in rete l'errore di autenticazione invita a rifare il
    login dal client MCP, su stdio a eseguire ``pynteracta auth login`` in un terminale.
    ``write`` è la fase dello strumento di scrittura: dà la richiesta, se ``write_request``
    manca, e i suggerimenti di conflitto ed esito sconosciuto.
    """
    if write_request is None and write is not None:
        write_request = write.request
    category = error_category(error, phase=phase, write_request=write_request, mode=mode)
    message = _safe_message(error)
    if isinstance(error, exc.ValidationError):
        # Il modello deve sapere quale campo correggere: per esempio un campo obbligatorio solo
        # per il valore di un altro, che il server non conosce e Interacta sì.
        details = _validation_details(error.response_body)
        if details:
            message = f"{message}: {details}"
    status = error.status_code if isinstance(error, exc.InteractaError) else None
    request_id = error.request_id if isinstance(error, exc.InteractaError) else None
    return ToolError(
        format_error(
            category,
            message,
            _hint(category, message, mode, write),
            status=status,
            request_id=request_id,
        )
    )


def _argument_summary(error: FastMCPValidationError) -> str:
    """Nomi degli argomenti e motivi, senza i valori passati."""
    cause = error.__cause__
    if not isinstance(cause, pydantic.ValidationError):
        return "Invalid arguments"
    parts = [
        f"{'.'.join(str(part) for part in item['loc']) or 'arguments'}: {item['msg']}"
        for item in cause.errors(include_input=False, include_url=False)
    ]
    return "Invalid arguments: " + "; ".join(parts)


class ErrorTranslationMiddleware(Middleware):
    """Porta gli errori di validazione degli argomenti di fastmcp nel formato del server.

    fastmcp valida gli argomenti contro lo schema prima di chiamare lo strumento; il suo
    messaggio riporta il valore passato, che qui non viene ripetuto. Lo strumento sconosciuto e
    i ``ToolError`` degli strumenti passano invariati.
    """

    async def on_call_tool(
        self, context: MiddlewareContext[Any], call_next: CallNext[Any, Any]
    ) -> Any:
        try:
            return await call_next(context)
        except FastMCPValidationError as error:
            raise ToolError(
                format_error(VALIDATION, _argument_summary(error), HINTS[VALIDATION])
            ) from None
