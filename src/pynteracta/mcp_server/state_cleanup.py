# SPDX-License-Identifier: Apache-2.0
"""Pulizia dello stato su disco del server MCP di rete (spec 18, RNF-014d).

Le voci dell'archivio hanno una scadenza, ma dopo quella i loro file restano sul disco finché
qualcuno non li cancella: :class:`StateCleaner` lo fa all'avvio del server e poi a intervalli,
finché il server gira. Prima della prima pulizia :class:`LegacyRegistrations` dà una scadenza
alle registrazioni dei client salvate senza, da un server precedente alla spec 18. Un errore
non ferma il server: resta un avviso con il solo tipo dell'errore o un conteggio, mai percorsi,
chiavi o contenuti. Questo modulo non importa fastmcp.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
from collections.abc import AsyncGenerator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import structlog
from cryptography.fernet import Fernet, InvalidToken

_log = structlog.get_logger("pynteracta.mcp_server.state_cleanup")

CLEANUP_INTERVAL_SECONDS = 3600.0
# La collezione in cui il proxy OAuth di fastmcp salva le registrazioni dei client.
CLIENTS_COLLECTION = "mcp-oauth-proxy-clients"


class Cullable(Protocol):
    """Un archivio che sa cancellare le proprie voci scadute."""

    async def cull(self) -> None:
        """Cancella le voci scadute."""
        ...


class Writable(Protocol):
    """Un archivio in cui si scrive una voce con la sua durata."""

    async def put(
        self, key: str, value: dict[str, Any], *, collection: str | None = None, ttl: float
    ) -> None:
        """Scrive la voce ``key`` con la durata ``ttl``."""
        ...


@dataclass(frozen=True)
class LegacyRegistrations:
    """Dà una scadenza alle registrazioni dei client salvate senza (18-C21).

    Legge i file della collezione delle registrazioni nella cartella dello stato: una voce
    senza scadenza che la chiave del server decifra è riscritta, attraverso l'archivio cifrato,
    con la durata impostata. Una voce che ha già la scadenza non è toccata; una che non si
    decifra o non si capisce resta byte per byte, e se ne registra solo il numero.

    Il nome dei file non dice la chiave della voce: la si prende dal ``client_id`` della
    registrazione decifrata (formato fissato in ``test_mcp_fastmcp_contract.py``).
    """

    state_dir: Path
    store: Writable
    fernet: Fernet
    ttl: int

    def _files(self) -> Iterator[Path]:
        for info in sorted(self.state_dir.glob("*-info.json")):
            try:
                collection = json.loads(info.read_text(encoding="utf-8"))["collection"]
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if collection == CLIENTS_COLLECTION:
                # La cartella sta accanto al suo file di informazioni, con lo stesso nome.
                yield from sorted(
                    (self.state_dir / info.name.removesuffix("-info.json")).glob("*.json")
                )

    def _read(self, path: Path) -> dict[str, Any] | None:
        """La registrazione senza scadenza di ``path``; ``None`` se la scadenza c'è già.

        Raises:
            ValueError: il file non si legge, non si decifra o non è una registrazione.
        """
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
            if entry.get("expires_at") is not None:
                return None
            token = base64.b64decode(entry["value"]["__encrypted_data__"])
            value = json.loads(self.fernet.decrypt(token))
            if not isinstance(value["client_id"], str):
                raise TypeError
        except (OSError, ValueError, KeyError, TypeError, AttributeError, InvalidToken):
            raise ValueError from None
        return value

    def _scan(self) -> tuple[list[dict[str, Any]], int]:
        """Le registrazioni senza scadenza e il numero di file che non si leggono."""
        values: list[dict[str, Any]] = []
        unreadable = 0
        for path in self._files():
            try:
                value = self._read(path)
            except ValueError:
                unreadable += 1
                continue
            if value is not None:
                values.append(value)
        return values, unreadable

    async def expire(self) -> None:
        """Riscrive con la scadenza le registrazioni che ne sono prive.

        La lettura e la decifratura dei file girano in un thread: con molte registrazioni
        non devono fermare il ciclo degli eventi, che intanto serve le richieste.
        """
        values, unreadable = await asyncio.to_thread(self._scan)
        for value in values:
            await self.store.put(
                key=value["client_id"], value=value, collection=CLIENTS_COLLECTION, ttl=self.ttl
            )
        if values:
            _log.info("mcp.state_registrations_expiring", count=len(values))
        if unreadable:
            _log.warning("mcp.state_registrations_unreadable", count=unreadable)


class StateCleaner:
    """Cancella le voci scadute dell'archivio all'avvio e poi ogni ``interval`` secondi.

    ``prepare`` gira una volta all'avvio, prima della prima pulizia. Preparazione e prima
    pulizia girano in background: l'avvio del server non le aspetta, perché con una cartella
    dello stato molto piena durerebbero quanto la cartella è grande.
    """

    def __init__(
        self,
        store: Cullable,
        *,
        interval: float = CLEANUP_INTERVAL_SECONDS,
        prepare: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self._store = store
        self._prepare = prepare
        self.interval = interval

    async def clean(self) -> None:
        """Una passata di pulizia; un errore diventa un avviso e non risale."""
        await self._guarded(self._store.cull)

    @staticmethod
    async def _guarded(step: Callable[[], Awaitable[None]]) -> None:
        try:
            await step()
        except Exception as error:
            # Il messaggio dell'errore può portare il percorso di un file: solo il tipo.
            _log.warning("mcp.state_cleanup_failed", error=type(error).__name__)

    async def _run(self) -> None:
        if self._prepare is not None:
            await self._guarded(self._prepare)
        while True:
            await self.clean()
            await asyncio.sleep(self.interval)

    @asynccontextmanager
    async def lifespan(self, _server: Any) -> AsyncGenerator[dict[str, Any]]:
        """Il ``lifespan`` del server: avvia il ciclo in background e lo ferma all'arresto."""
        task = asyncio.create_task(self._run())
        try:
            yield {}
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
