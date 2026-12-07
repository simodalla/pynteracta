# SPDX-License-Identifier: Apache-2.0
"""Traccia delle scritture del server MCP nei log (spec 18, RNF-014c).

Una riga ``mcp.write`` per ogni scrittura inviata, rifiutata dall'allowlist o dal tetto, o
fatta in prova: strumento, gruppo, esito, id tecnici di Interacta e, in rete, l'identificativo
opaco della persona. I campi sono un elenco chiuso: titoli, testi, valori dei campi, nomi,
email, id di utenti e gruppi, token e corpi non hanno un nome ammesso e non possono entrare.
"""

from __future__ import annotations

import structlog

from pynteracta import exceptions as exc
from pynteracta.mcp_server.errors import (
    CONFLICT,
    UNKNOWN_OUTCOME,
    WRITE_LIMIT_REACHED,
    WRITE_NOT_ALLOWED,
    ArgumentError,
    WriteLimitReachedError,
    WriteNotAllowedError,
    WritePhase,
    classify,
)

_log = structlog.get_logger("pynteracta.mcp_server.trace")

EVENT = "mcp.write"
OK = "ok"
DRY_RUN = "dry_run"
ERROR = "error"
# Gli id che una riga può portare, nell'ordine in cui compaiono.
ID_FIELDS = ("community_id", "post_id", "task_id", "comment_id")


_REFUSALS: tuple[tuple[type[Exception], str], ...] = (
    (WriteNotAllowedError, WRITE_NOT_ALLOWED),
    (WriteLimitReachedError, WRITE_LIMIT_REACHED),
)


def _error_outcome(write: WritePhase, error: Exception) -> tuple[str, str | None] | None:
    """L'esito di uno strumento interrotto da ``error``."""
    for kind, outcome in _REFUSALS:
        if isinstance(error, kind):
            return outcome, None
    if write.request is None:
        return None
    if not isinstance(error, (ArgumentError, exc.InteractaError)):
        # Dopo l'invio un errore inatteso non dice se la scrittura è applicata (RNF-009).
        return UNKNOWN_OUTCOME, None
    category = classify(error, phase="write", write_request=write.request)
    if category in {CONFLICT, UNKNOWN_OUTCOME}:
        return category, None
    return ERROR, category


def write_outcome(
    write: WritePhase, error: Exception | None = None
) -> tuple[str, str | None] | None:
    """L'esito da tracciare di uno strumento di scrittura, o ``None`` se non va tracciato.

    Restituisce ``(esito, categoria)``: la categoria c'è solo per l'esito ``error``. Non si
    tracciano gli errori nati prima dell'invio diversi dai due rifiuti delle difese (argomenti,
    validazione dei campi, riletture fallite).
    """
    if error is not None:
        return _error_outcome(write, error)
    if write.dry_run:
        return DRY_RUN, None
    return (OK, None) if write.request is not None else None


def log_write(
    write: WritePhase, outcome: str, *, category: str | None = None, person: str | None = None
) -> None:
    """Scrive la riga della traccia, con i soli campi ammessi e solo quelli noti."""
    fields: dict[str, str | int] = {"outcome": outcome}
    if write.tool:
        fields = {"tool": write.tool, "group": str(write.group), **fields}
    for name in ID_FIELDS:
        value = write.ids.get(name)
        if isinstance(value, int) and not isinstance(value, bool):
            fields[name] = value
    if category is not None:
        fields["category"] = category
    if person is not None:
        fields["person"] = person
    _log.info(EVENT, **fields)
