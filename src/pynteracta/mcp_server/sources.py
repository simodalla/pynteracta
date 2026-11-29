# SPDX-License-Identifier: Apache-2.0
"""Sorgenti del client Interacta per gli strumenti del server MCP (spec 14).

Gli strumenti chiedono il client a ``ServerContext.session()``, che lo prende da una sorgente:

- :class:`ProfileSource`, su stdio: il client del profilo locale, uno solo, con un lock;
- ``PersonSessions``, in rete: il client della persona che fa la richiesta.

Questo modulo non importa fastmcp.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from typing import Any, Protocol

from pynteracta import keychain
from pynteracta.client import InteractaClient
from pynteracta.config import Profile


class ClientSource(Protocol):
    """Da dove arriva il client di una chiamata e che cosa dice l'identità corrente."""

    def acquire(self) -> AbstractContextManager[InteractaClient]:
        """Il client per una chiamata, con il lock che la serializza tenuto per tutta la durata."""
        ...

    def identity_fields(self) -> dict[str, Any]:
        """I campi di ``get_current_identity`` che dipendono dalla sorgente."""
        ...


@dataclass
class ProfileSource:
    """Il client del profilo locale: costruito alla prima chiamata, poi tenuto."""

    profile: Profile
    profile_name: str
    enable_task_writes: bool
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
    def acquire(self) -> Iterator[InteractaClient]:
        """Il client del profilo, una chiamata alla volta."""
        with self.lock:
            yield self.get_client()

    def identity_fields(self) -> dict[str, Any]:
        """Tipo di identità, nome del profilo, scritture e avvisi dell'avvio."""
        return {
            "identity_type": self.profile.auth_method,
            "profile_name": self.profile_name,
            "task_writes_enabled": self.enable_task_writes,
            "warnings": self.warnings,
        }
