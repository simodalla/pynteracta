# SPDX-License-Identifier: Apache-2.0
"""Ponte stdio verso il server MCP di rete, per Claude Desktop (spec 14, RF-029).

Il client MCP avvia il ponte come processo locale e parla stdio con lui; il ponte inoltra tutto
al server di rete. Al primo collegamento apre il browser per il login (consenso del server e
account Google); i token che il server gli emette, con la registrazione del client, stanno nel
portachiavi di sistema in una voce legata all'URL del server, mai su file (RNF-012).

Due ponti avviati insieme verso lo stesso server fanno un solo login: il collegamento al server
avviene tenendo un lock su file per URL, così il secondo trova i token del primo.

Questo modulo importa fastmcp: va importato solo da :mod:`pynteracta.mcp_server`, dopo che le
impostazioni di fastmcp sono state forzate.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import anyio.to_thread
import platformdirs
import structlog
from fastmcp import Client
from fastmcp.client.auth import OAuth
from fastmcp.server import create_proxy
from filelock import FileLock, Timeout
from key_value.aio._utils.compound import compound_key
from key_value.aio._utils.managed_entry import ManagedEntry
from key_value.aio.stores.base import BaseStore

from pynteracta import keychain
from pynteracta.exceptions import ConfigurationError
from pynteracta.keychain import Keychain

_log = structlog.get_logger("pynteracta.mcp_server.bridge")

SCOPES = ["openid", "email"]
CLIENT_NAME = "pynteracta MCP bridge"
DEFAULT_LOGIN_TIMEOUT = 300.0
_ENTRY_PREFIX = "mcp-bridge:"

_NO_KEYCHAIN = (
    "The MCP bridge keeps its sign-in tokens in the system keychain, which is not available "
    "here ({reason}). It never stores them in a file."
)


def normalize_url(url: str) -> str:
    """L'URL del server senza query, frammento né barra finale; schema e host minuscoli."""
    parts = urlsplit(url.strip())
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), "", ""))


def bridge_entry(url: str) -> str:
    """Il nome della voce del portachiavi con i token del ponte per quel server."""
    return f"{_ENTRY_PREFIX}{normalize_url(url)}"


def lock_path(url: str) -> Path:
    """Il file di lock del ponte per quel server; non contiene token."""
    digest = hashlib.sha256(normalize_url(url).encode()).hexdigest()[:16]
    return Path(platformdirs.user_cache_dir("pynteracta")) / "mcp-bridge" / f"{digest}.lock"


class KeychainTokenStore(BaseStore):
    """Archivio dei token del client OAuth di fastmcp in **una** voce del portachiavi.

    Tutte le collezioni (token, registrazione del client, scadenza) stanno in un JSON nella voce
    ``mcp-bridge:<URL>``: una voce sola si elimina con ``--logout`` senza elencare le chiavi.
    Passa da :mod:`pynteracta.keychain`, con la sua allowlist dei backend.
    """

    def __init__(self, kc: Keychain, entry: str) -> None:
        self._keychain = kc
        self._entry = entry
        super().__init__()

    def _load(self) -> dict[str, str]:
        raw = self._keychain.get(self._entry)
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def _save(self, data: dict[str, str]) -> None:
        if data:
            self._keychain.set(self._entry, json.dumps(data, separators=(",", ":")))
        else:
            self._keychain.delete(self._entry)

    async def _get_managed_entry(self, *, key: str, collection: str) -> ManagedEntry | None:
        raw = self._load().get(compound_key(collection=collection, key=key))
        if raw is None:
            return None
        return self._serialization_adapter.load_json(json_str=raw)

    async def _put_managed_entry(
        self, *, key: str, collection: str, managed_entry: ManagedEntry
    ) -> None:
        data = self._load()
        data[compound_key(collection=collection, key=key)] = self._serialization_adapter.dump_json(
            entry=managed_entry, key=key, collection=collection
        )
        self._save(data)

    async def _delete_managed_entry(self, *, key: str, collection: str) -> bool:
        data = self._load()
        removed = data.pop(compound_key(collection=collection, key=key), None) is not None
        if removed:
            self._save(data)
        return removed


def open_bridge_keychain() -> Keychain:
    """Il portachiavi di sistema, o un errore che dice che il ponte non può partire.

    Raises:
        ConfigurationError: portachiavi assente o backend che conserva in chiaro su file.
    """
    try:
        return keychain.open_keychain()
    except ConfigurationError as exc:
        reason = "no accepted system keychain backend"
        if "pynteracta[google]" in str(exc):
            reason = "the keyring package is missing"
        raise ConfigurationError(_NO_KEYCHAIN.format(reason=reason)) from None


def logout_bridge(url: str) -> bool:
    """Elimina dal portachiavi i token del ponte per quel server, senza rete.

    Non revoca il login presso il server né presso Google.

    Returns:
        ``True`` se c'era qualcosa da eliminare.
    """
    kc = open_bridge_keychain()
    entry = bridge_entry(url)
    existed = kc.get(entry) is not None
    kc.delete(entry)
    return existed


class LockedClient(Client[Any]):
    """Il client verso il server di rete che si collega tenendo il lock del ponte per l'URL.

    ``create_proxy`` entra in un client nuovo a ogni richiesta inoltrata: il lock è breve
    quando i token ci sono, e copre il login nel browser quando mancano, così un secondo ponte
    avviato insieme aspetta e trova i token salvati dal primo.
    """

    def __init__(self, url: str, *, login_timeout: float, **kwargs: Any) -> None:
        super().__init__(url, **kwargs)
        self._bridge_url = url
        self._login_timeout = login_timeout

    async def __aenter__(self) -> LockedClient:
        path = lock_path(self._bridge_url)
        path.parent.mkdir(parents=True, exist_ok=True)
        lock = FileLock(path, thread_local=False)
        try:
            await anyio.to_thread.run_sync(lambda: lock.acquire(timeout=self._login_timeout))
        except Timeout:
            msg = "Another MCP bridge is still signing in to this server: try again later."
            raise ConnectionError(msg) from None
        try:
            await super().__aenter__()  # type: ignore[no-untyped-call]
        finally:
            lock.release()
        return self


def _run_proxy(url: str, store: KeychainTokenStore, *, login_timeout: float) -> None:
    """Avvia il proxy stdio verso ``url``; resta in ascolto finché il client chiude."""
    oauth = OAuth(
        scopes=SCOPES,
        client_name=CLIENT_NAME,
        token_storage=store,
        callback_timeout=login_timeout,
    )
    client = LockedClient(url, auth=oauth, login_timeout=login_timeout)
    proxy = create_proxy(client, name="interacta")
    _log.info("mcp.bridge_started", server=normalize_url(url))
    proxy.run(transport="stdio", show_banner=False)


def run_bridge(url: str, *, login_timeout: float = DEFAULT_LOGIN_TIMEOUT) -> None:
    """Il ponte: apre il portachiavi prima di tutto, poi inoltra stdio al server di rete.

    Raises:
        ConfigurationError: portachiavi non disponibile; il protocollo non parte.
    """
    kc = open_bridge_keychain()
    store = KeychainTokenStore(kc, bridge_entry(url))
    _run_proxy(url, store, login_timeout=login_timeout)
