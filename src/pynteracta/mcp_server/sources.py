# SPDX-License-Identifier: Apache-2.0
"""Sorgenti del client Interacta per gli strumenti del server MCP (spec 14).

Gli strumenti chiedono il client a ``ServerContext.session()``, che lo prende da una sorgente:

- :class:`ProfileSource`, su stdio: il client del profilo locale, uno solo, con un lock;
- ``PersonSessions``, in rete: il client della persona che fa la richiesta.

Questo modulo non importa fastmcp.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from typing import Any, Protocol

import structlog

from pynteracta import keychain
from pynteracta.client import InteractaClient
from pynteracta.config import Profile
from pynteracta.mcp_server.writes import LOCAL_KEY

_log = structlog.get_logger("pynteracta.mcp_server.sessions")


class ClientSource(Protocol):
    """Da dove arriva il client di una chiamata e che cosa dice l'identità corrente."""

    def acquire(self) -> AbstractContextManager[InteractaClient]:
        """Il client per una chiamata, con il lock che la serializza tenuto per tutta la durata."""
        ...

    def identity_fields(self) -> dict[str, Any]:
        """I campi di ``get_current_identity`` che dipendono dalla sorgente."""
        ...

    def budget_key(self) -> str:
        """La chiave del tetto di scritture: il processo su stdio, la persona in rete."""
        ...

    def trace_person(self) -> str | None:
        """Chi compare nella traccia delle scritture: nessuno su stdio, l'id opaco in rete."""
        ...


@dataclass
class ProfileSource:
    """Il client del profilo locale: costruito alla prima chiamata, poi tenuto."""

    profile: Profile
    profile_name: str
    warnings: tuple[str, ...]
    # Una chiamata verso Interacta alla volta: il client è sincrono e il rinnovo del token non
    # deve sovrapporsi (RF-027a).
    lock: threading.Lock = field(default_factory=threading.Lock)
    _client: InteractaClient | None = field(default=None, repr=False)

    def get_client(self) -> InteractaClient:
        """Il client del profilo, costruito alla prima chiamata e poi tenuto.

        Se la costruzione fallisce (sessione Google assente, portachiavi non disponibile, chiave
        illeggibile) l'errore risale e la chiamata successiva riprova.
        """
        if self._client is None:
            if self.profile.auth_method == "google_oauth2" and not self.profile.google_oauth2_token:
                # Portachiavi o extra ``google`` mancanti: il client li riporterebbe come errore
                # di autenticazione; qui restano un problema di configurazione (RF-027d).
                keychain.open_keychain()
            self._client = InteractaClient(
                profile=self.profile,
                profile_name=self.profile_name,
                audit=self.profile.audit_log,
                audit_bodies=self.profile.audit_log_bodies,
            )
        return self._client

    @contextmanager
    def acquire(self) -> Generator[InteractaClient]:
        """Il client del profilo, una chiamata alla volta."""
        with self.lock:
            yield self.get_client()

    def budget_key(self) -> str:
        """Su stdio il tetto è uno solo e dura quanto il processo."""
        return LOCAL_KEY

    def trace_person(self) -> None:
        """Su stdio la traccia non porta alcun identificativo di persona."""
        return None

    def identity_fields(self) -> dict[str, Any]:
        """Tipo di identità, nome del profilo e avvisi dell'avvio."""
        return {
            "identity_type": self.profile.auth_method,
            "profile_name": self.profile_name,
            "warnings": self.warnings,
        }


@dataclass(frozen=True)
class Person:
    """La persona di una richiesta in rete: ``sub`` di Google e token Google della richiesta."""

    sub: str
    google_token: str = field(repr=False)


@dataclass
class PersonSession:
    """Client Interacta e cache del token di una persona, con il suo lock."""

    google_token: str = field(default="", repr=False)
    client: Any = field(default=None, repr=False)
    lock: threading.Lock = field(default_factory=threading.Lock)
    last_used: float = 0.0
    in_use: int = 0


ClientFactory = Callable[[Callable[[], str]], InteractaClient]


def _close_quietly(session: PersonSession) -> None:
    """Chiude il client di una sessione tolta; un errore resta un avviso, senza dettagli."""
    if session.client is None:
        return
    try:
        session.client.close()
    except Exception as exc:
        # Nessun errore di chiusura tocca la chiamata in corso né le altre sessioni.
        _log.warning("mcp.session_close_failed", error=type(exc).__name__)


class PersonSessions:
    """Una sessione per persona, indicizzata dal ``sub`` di Google (RF-028d).

    Ogni sessione ha un client Interacta senza profilo, con una cache del token in memoria sua
    soltanto: il token Interacta di una persona non serve mai la richiesta di un'altra. Le
    chiamate di una persona passano una alla volta, quelle di persone diverse in parallelo.
    Una sessione senza chiamate per ``idle_timeout`` secondi è chiusa; oltre ``max_sessions`` è
    chiusa quella usata meno di recente. Una sessione in uso non è mai chiusa.
    """

    def __init__(  # noqa: PLR0913
        self,
        *,
        base_url: str,
        base_path: str,
        api_version: int,
        timeout: float,
        idle_timeout: float,
        max_sessions: int,
        current_person: Callable[[], Person],
        opaque_id: Callable[[str], str],
        clock: Callable[[], float] = time.monotonic,
        client_factory: ClientFactory | None = None,
    ) -> None:
        self._base_url = base_url
        self._base_path = base_path
        self._api_version = api_version
        self._timeout = timeout
        self._idle_timeout = idle_timeout
        self._max_sessions = max_sessions
        self._current_person = current_person
        self._opaque_id = opaque_id
        self._clock = clock
        self._client_factory = client_factory or self._build_client
        self._sessions: dict[str, PersonSession] = {}
        self._guard = threading.Lock()

    def __len__(self) -> int:
        with self._guard:
            return len(self._sessions)

    def _build_client(self, token_provider: Callable[[], str]) -> InteractaClient:
        return InteractaClient(
            self._base_url,
            base_path=self._base_path,
            api_version=self._api_version,
            timeout=self._timeout,
            google_token_provider=token_provider,
        )

    def _evict(self, now: float, *, incoming: str) -> list[PersonSession]:
        """Toglie le sessioni inattive e, se serve, la meno recente; va chiamata con la guardia."""
        removed = [
            sub
            for sub, session in self._sessions.items()
            if session.in_use == 0 and now - session.last_used > self._idle_timeout
        ]
        closed = [self._sessions.pop(sub) for sub in removed]
        if incoming not in self._sessions and len(self._sessions) >= self._max_sessions:
            idle = [(s.last_used, sub) for sub, s in self._sessions.items() if s.in_use == 0]
            if idle:
                closed.append(self._sessions.pop(min(idle)[1]))
        return closed

    @contextmanager
    def acquire(self) -> Generator[InteractaClient]:
        """Il client della persona della richiesta, una sua chiamata alla volta."""
        person = self._current_person()
        with self._guard:
            closed = self._evict(self._clock(), incoming=person.sub)
            session = self._sessions.setdefault(person.sub, PersonSession())
            session.in_use += 1
            session.last_used = self._clock()
        try:
            for old in closed:
                _close_quietly(old)
            with session.lock:
                session.google_token = person.google_token
                if session.client is None:
                    session.client = self._client_factory(lambda: session.google_token)
                yield session.client
        finally:
            with self._guard:
                session.in_use -= 1
                session.last_used = self._clock()

    def budget_key(self) -> str:
        """In rete il tetto è per persona: il ``sub`` Google della richiesta."""
        return self._current_person().sub

    def trace_person(self) -> str:
        """L'identificativo opaco della persona, lo stesso della riga di accesso (RNF-014b)."""
        return self._opaque_id(self._current_person().sub)

    def identity_fields(self) -> dict[str, Any]:
        """In rete l'identità è personale e arriva dal login sul server."""
        return {
            "identity_type": "google_oauth2",
            "origin": "server_login",
            "warnings": (),
        }
