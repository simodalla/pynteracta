# SPDX-License-Identifier: Apache-2.0
"""Pulizia dello stato su disco del server MCP di rete (spec 18, RNF-014d).

Le voci dell'archivio hanno una scadenza, ma dopo quella i loro file restano sul disco finché
qualcuno non li cancella: :class:`StateCleaner` lo fa all'avvio del server e poi a intervalli,
finché il server gira. Un errore della pulizia non ferma il server: resta un avviso con il solo
tipo dell'errore, mai percorsi o contenuti. Questo modulo non importa fastmcp.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any, Protocol

import structlog

_log = structlog.get_logger("pynteracta.mcp_server.state_cleanup")

CLEANUP_INTERVAL_SECONDS = 3600.0


class Cullable(Protocol):
    """Un archivio che sa cancellare le proprie voci scadute."""

    async def cull(self) -> None:
        """Cancella le voci scadute."""
        ...


class StateCleaner:
    """Cancella le voci scadute dell'archivio all'avvio e poi ogni ``interval`` secondi."""

    def __init__(self, store: Cullable, *, interval: float = CLEANUP_INTERVAL_SECONDS) -> None:
        self._store = store
        self.interval = interval

    async def clean(self) -> None:
        """Una passata di pulizia; un errore diventa un avviso e non risale."""
        try:
            await self._store.cull()
        except Exception as error:
            # Il messaggio dell'errore può portare il percorso di un file: solo il tipo.
            _log.warning("mcp.state_cleanup_failed", error=type(error).__name__)

    async def _run(self) -> None:
        while True:
            await asyncio.sleep(self.interval)
            await self.clean()

    @asynccontextmanager
    async def lifespan(self, _server: Any) -> AsyncGenerator[dict[str, Any]]:
        """Il ``lifespan`` del server: pulizia all'avvio, ciclo in background, arresto."""
        await self.clean()
        task = asyncio.create_task(self._run())
        try:
            yield {}
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
