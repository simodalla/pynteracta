# SPDX-License-Identifier: Apache-2.0
"""Ponte stdio verso il server MCP di rete, per Claude Desktop (spec 14, RF-029).

Il client MCP avvia il ponte come processo locale e parla stdio con lui; il ponte inoltra tutto
al server di rete. Al primo collegamento apre il browser per il login (consenso del server e
account Google); i token che il server gli emette, con la registrazione del client, stanno nel
portachiavi di sistema in voci legate all'URL del server, mai su file (RNF-012).

Due ponti avviati insieme verso lo stesso server fanno un solo login: il collegamento al server
avviene tenendo un lock su file per URL, così il secondo trova i token del primo. Il server
ruota il refresh token a ogni rinnovo: un ponte con il token scaduto rilegge i token dal
portachiavi e rinnova tenendo lo stesso lock, così più ponti vivi non si consumano il refresh
token a vicenda.

Questo modulo importa fastmcp: va importato solo da :mod:`pynteracta.mcp_server`, dopo che le
impostazioni di fastmcp sono state forzate.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import AsyncGenerator
from contextlib import aclosing
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit, urlunsplit

import anyio.to_thread
import httpx2
import platformdirs
import structlog
from fastmcp import Client, FastMCP
from fastmcp.client.auth import OAuth
from fastmcp.client.auth.oauth import ClientNotFoundError
from fastmcp.client.transports.http import StreamableHttpTransport
from fastmcp.server import create_proxy
from fastmcp.server.middleware import CallNext, Middleware, MiddlewareContext
from filelock import FileLock, Timeout
from key_value.aio._utils.compound import compound_key
from key_value.aio._utils.managed_entry import ManagedEntry
from key_value.aio.stores.base import BaseStore
from mcp.shared.exceptions import MCPError
from mcp.types import INTERNAL_ERROR

from pynteracta import keychain
from pynteracta.exceptions import ConfigurationError
from pynteracta.keychain import Keychain
from pynteracta.mcp_server.google_check import GOOGLE_UNAVAILABLE_MESSAGE

_log = structlog.get_logger("pynteracta.mcp_server.bridge")

SCOPES = ["openid", "email"]
CLIENT_NAME = "pynteracta MCP bridge"
DEFAULT_LOGIN_TIMEOUT = 300.0
_ENTRY_PREFIX = "mcp-bridge:"


RENEW_UNAVAILABLE_MESSAGE = (
    "cannot renew the sign-in right now. Retry in a moment; there is no need to sign in again."
)
_LOCK_BUSY = "Another MCP bridge is still signing in to this server: try again later."
_SERVER_ERROR = 500


class RefreshUnavailableError(Exception):
    """Il server non ha potuto rinnovare i token (``5xx``): non sono stati rifiutati."""


class FailureLog:
    """Ultimo errore di collegamento al server, condiviso tra il client del ponte e il middleware.

    Il proxy di fastmcp trasforma un collegamento fallito in un elenco vuoto o in "Unknown tool":
    il client del ponte annota qui il messaggio leggibile e il middleware lo restituisce al
    client MCP (RF-029b).
    """

    def __init__(self) -> None:
        self.count = 0
        self.message = ""

    def record(self, message: str) -> None:
        """Annota un errore di collegamento."""
        self.count += 1
        self.message = message


def _chain(exc: BaseException) -> list[BaseException]:
    """L'eccezione con le sue cause, i contesti e le eccezioni dei gruppi."""
    seen: list[BaseException] = []
    pending: list[BaseException] = [exc]
    while pending:
        current = pending.pop()
        if any(current is item for item in seen):
            continue
        seen.append(current)
        pending.extend(item for item in (current.__cause__, current.__context__) if item)
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
    return seen


def _contains(exc: BaseException, kind: type[BaseException]) -> bool:
    return any(isinstance(item, kind) for item in _chain(exc))


def _known_failure(exc: BaseException, text: str, server: str) -> str | None:
    """I guasti che non chiedono un nuovo login: Google, lock di un altro ponte, rinnovo."""
    if GOOGLE_UNAVAILABLE_MESSAGE.lower() in text:
        # Il server non ha potuto verificare il token presso Google (503): niente login.
        return f"The Interacta MCP server at {server} {GOOGLE_UNAVAILABLE_MESSAGE}"
    if _LOCK_BUSY.lower() in text:
        return _LOCK_BUSY
    if _contains(exc, RefreshUnavailableError):
        return f"The Interacta MCP server at {server} {RENEW_UNAVAILABLE_MESSAGE}"
    return None


def describe_failure(exc: BaseException, url: str, login_timeout: float) -> str:
    """Un messaggio leggibile per un collegamento fallito, senza token né dettagli interni."""
    server = normalize_url(url)
    chain = _chain(exc)
    text = " ".join(str(item) for item in chain).lower()
    known = _known_failure(exc, text, server)
    if known is not None:
        return known
    if "oauth callback timed out" in text:
        return (
            f"Sign-in to the Interacta MCP server did not complete within {login_timeout:g} "
            "seconds. Retry, then complete the sign-in in the browser."
        )
    if "access was denied" in text or "access_denied" in text:
        return "Sign-in to the Interacta MCP server was cancelled or denied. Retry to sign in."
    if any(isinstance(item, (httpx2.TransportError, OSError)) for item in chain):
        return (
            f"The Interacta MCP server at {server} is not reachable. Check the address and the "
            "network, then retry."
        )
    return f"Cannot connect to the Interacta MCP server at {server} ({type(exc).__name__})."


class BridgeErrorMiddleware(Middleware):
    """Errori del collegamento al server, leggibili dal client MCP (RF-029b)."""

    def __init__(self, failures: FailureLog) -> None:
        self._failures = failures

    async def on_request(
        self, context: MiddlewareContext[Any], call_next: CallNext[Any, Any]
    ) -> Any:
        before = self._failures.count
        try:
            result = await call_next(context)
        except Exception:
            if self._failures.count != before:
                raise MCPError(INTERNAL_ERROR, self._failures.message) from None
            raise
        if self._failures.count != before:
            raise MCPError(INTERNAL_ERROR, self._failures.message)
        return result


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


# Gestione credenziali di Windows accetta al più 2560 byte per voce, cioè 1280 caratteri in
# UTF-16; il JSON del ponte è ASCII (``ensure_ascii``), quindi un carattere vale un'unità.
# Dopo un login la voce unica misurava circa 2660 caratteri: si divide in parti con margine.
PART_CHARS = 1000
_INDEX_FORMAT = 2
# Tetto alle parti cercate da ``--logout`` oltre quelle dell'indice (indice rovinato o assente).
_MAX_PARTS = 64


def _part_name(entry: str, number: int) -> str:
    return f"{entry}#{number}"


def _digest(payload: str) -> str:
    return hashlib.sha256(payload.encode()).hexdigest()


def _parse(raw: str | None) -> Any:
    """Il JSON di una voce, o ``None`` se manca o non è JSON valido."""
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _index_parts(head: Any) -> int | None:
    """Il numero di parti di un indice; ``None`` se ``head`` non è un indice (0 se rovinato)."""
    if not (isinstance(head, dict) and head.get("format") == _INDEX_FORMAT):
        return None
    parts = head.get("parts")
    return parts if isinstance(parts, int) and parts > 0 else 0


def load_bridge_data(kc: Keychain, entry: str) -> dict[str, str]:
    """Le collezioni salvate dal ponte nella voce ``entry`` e nelle sue parti.

    Formato attuale: ``entry`` è un indice (formato, numero di parti, impronta SHA-256 del JSON)
    e il JSON sta nelle voci ``entry#1`` … ``entry#n``. Una voce del formato precedente, il JSON
    intero in ``entry``, si legge ancora. Una parte mancante o un'impronta che non torna valgono
    come voce assente: il ponte rifà il login.
    """
    head = _parse(kc.get(entry))
    parts = _index_parts(head)
    data: Any = head
    if parts is not None:
        chunks = [kc.get(_part_name(entry, number)) for number in range(1, parts + 1)]
        payload = "".join(chunk or "" for chunk in chunks)
        complete = parts > 0 and all(chunks) and _digest(payload) == head.get("sha256")
        data = _parse(payload) if complete else None
    # Il contenuto della voce è JSON scritto dal ponte stesso: un dict di stringhe.
    return cast("dict[str, str]", data) if isinstance(data, dict) else {}


def _stored_parts(kc: Keychain, entry: str) -> int:
    """Quante parti risultano dall'indice salvato (0 se non c'è o non è un indice)."""
    return _index_parts(_parse(kc.get(entry))) or 0


def _delete_parts(kc: Keychain, entry: str, start: int, stop: int) -> None:
    """Elimina le parti da ``start`` in poi: fino a ``stop`` e oltre, finché ne trova."""
    number = start
    while number <= stop or (number <= _MAX_PARTS and kc.get(_part_name(entry, number))):
        kc.delete(_part_name(entry, number))
        number += 1


def save_bridge_data(kc: Keychain, entry: str, data: dict[str, str]) -> None:
    """Scrive le collezioni del ponte: prima le parti, poi l'indice, poi toglie le parti in più.

    Con ``data`` vuoto elimina indice e parti.

    Raises:
        ConfigurationError: il portachiavi rifiuta una scrittura o un'eliminazione.
    """
    previous = _stored_parts(kc, entry)
    if not data:
        kc.delete(entry)
        _delete_parts(kc, entry, 1, previous)
        return
    payload = json.dumps(data, separators=(",", ":"))
    chunks = [payload[at : at + PART_CHARS] for at in range(0, len(payload), PART_CHARS)]
    for number, chunk in enumerate(chunks, start=1):
        kc.set(_part_name(entry, number), chunk)
    index = {"format": _INDEX_FORMAT, "parts": len(chunks), "sha256": _digest(payload)}
    kc.set(entry, json.dumps(index, separators=(",", ":")))
    _delete_parts(kc, entry, len(chunks) + 1, previous)


def delete_bridge_data(kc: Keychain, entry: str) -> bool:
    """Elimina indice e parti del ponte; ``True`` se c'era qualcosa."""
    existed = kc.get(entry) is not None or kc.get(_part_name(entry, 1)) is not None
    previous = _stored_parts(kc, entry)
    kc.delete(entry)
    _delete_parts(kc, entry, 1, previous)
    return existed


class KeychainTokenStore(BaseStore):
    """Archivio dei token del client OAuth di fastmcp nelle voci del portachiavi del ponte.

    Tutte le collezioni (token, registrazione del client, scadenza) stanno in un JSON legato
    all'URL, diviso in parti entro il limite di Windows (:func:`save_bridge_data`); ``--logout``
    elimina indice e parti senza elencare le chiavi. Passa da :mod:`pynteracta.keychain`, con la
    sua allowlist dei backend.

    Una scrittura rifiutata dal portachiavi non interrompe il ponte: i token restano in memoria
    per questo processo, e un avviso sullo standard error dice che al prossimo avvio servirà un
    nuovo login.
    """

    def __init__(self, kc: Keychain, entry: str) -> None:
        self._keychain = kc
        self._entry = entry
        super().__init__()

    def _load(self) -> dict[str, str]:
        return load_bridge_data(self._keychain, self._entry)

    def _save(self, data: dict[str, str]) -> None:
        try:
            save_bridge_data(self._keychain, self._entry, data)
        except ConfigurationError as exc:
            # Il messaggio nomina solo l'operazione e il tipo dell'errore, mai un valore.
            _log.warning(
                "mcp.bridge_keychain_write_failed",
                reason=str(exc),
                note="The sign-in is kept in memory only: the next start will ask to sign in.",
            )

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
    return delete_bridge_data(open_bridge_keychain(), bridge_entry(url))


_LOCKS: dict[Path, FileLock] = {}
_LOCKS_GUARD = threading.Lock()


def bridge_lock(url: str) -> FileLock:
    """Il lock del ponte per quell'URL: lo stesso oggetto in tutto il processo.

    ``FileLock`` è rientrante solo sullo stesso oggetto: il collegamento e il flusso OAuth che
    vi gira dentro lo prendono tutti e due, e con oggetti distinti il secondo aspetterebbe il
    primo per sempre. Tra processi diversi esclude davvero.
    """
    path = lock_path(url)
    with _LOCKS_GUARD:
        lock = _LOCKS.get(path)
        if lock is None:
            path.parent.mkdir(parents=True, exist_ok=True)
            lock = _LOCKS[path] = FileLock(path, thread_local=False)
        return lock


async def _acquire(lock: FileLock, timeout: float) -> None:
    try:
        await anyio.to_thread.run_sync(lambda: lock.acquire(timeout=timeout))
    except Timeout:
        raise ConnectionError(_LOCK_BUSY) from None


class BridgeOAuth(OAuth):
    """Il client OAuth del ponte, per più ponti vivi verso lo stesso server (RF-029a).

    L'``OAuth`` di fastmcp carica i token dal portachiavi una volta per processo. Il server
    però ruota il refresh token a ogni rinnovo (uso singolo): con due ponti vivi il secondo
    rinnoverebbe con un token già consumato e rifarebbe il login nel browser. Qui, quando il
    token in memoria manca o è scaduto, il flusso prende il lock del ponte e riparte dai token
    del portachiavi: se un altro ponte ha già rinnovato usa i suoi, altrimenti rinnova lui.

    Un ``5xx`` al rinnovo non è un rifiuto (per esempio Google non risponde al server): i token
    restano e l'errore dice di riprovare, senza aprire il browser.
    """

    def __init__(self, *, bridge_url: str, lock_timeout: float, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._bridge_url = bridge_url
        self._lock_timeout = lock_timeout

    async def async_auth_flow(
        self, request: httpx2.Request
    ) -> AsyncGenerator[httpx2.Request, httpx2.Response]:
        lock: FileLock | None = None
        if self._bound and not (self._initialized and self.context.is_token_valid()):
            lock = bridge_lock(self._bridge_url)
            await _acquire(lock, self._lock_timeout)
            # Un altro ponte può avere rinnovato o fatto il login: si rilegge il portachiavi.
            self._initialized = False
        try:
            async with aclosing(super().async_auth_flow(request)) as flow:
                response: httpx2.Response | None = None
                while True:
                    try:
                        # Come fa fastmcp: la prima volta ``None``, poi la risposta. Il
                        # protocollo del generatore vuole ``None`` al primo passo, che il tipo
                        # dichiarato di ``asend`` non prevede: il cast lo dice al verificatore.
                        next_request = await flow.asend(cast("httpx2.Response", response))
                    except StopAsyncIteration:
                        break
                    response = yield next_request
        finally:
            if lock is not None:
                lock.release()

    async def _handle_refresh_response(self, response: httpx2.Response) -> bool:
        if response.status_code >= _SERVER_ERROR:
            raise RefreshUnavailableError(RENEW_UNAVAILABLE_MESSAGE)
        return await super()._handle_refresh_response(response)


class LockedClient(Client[Any]):
    """Il client verso il server di rete che si collega tenendo il lock del ponte per l'URL.

    ``create_proxy`` entra in un client nuovo a ogni richiesta inoltrata: il lock è breve
    quando i token ci sono, e copre il login nel browser quando mancano, così un secondo ponte
    avviato insieme aspetta e trova i token salvati dal primo.
    """

    def __init__(
        self,
        transport: Any,
        *,
        bridge_url: str,
        login_timeout: float,
        failures: FailureLog,
        **kwargs: Any,
    ) -> None:
        super().__init__(transport, **kwargs)
        self._bridge_url = bridge_url
        self._login_timeout = login_timeout
        self._failures = failures

    async def __aenter__(self) -> LockedClient:
        lock = bridge_lock(self._bridge_url)
        try:
            await _acquire(lock, self._login_timeout)
        except ConnectionError:
            # Il proxy di fastmcp inghiotte gli errori di collegamento: il messaggio passa da qui.
            self._failures.record(_LOCK_BUSY)
            raise
        try:
            try:
                await super().__aenter__()  # type: ignore[no-untyped-call]
            except Exception as exc:
                if not _contains(exc, ClientNotFoundError):
                    raise
                # La registrazione salvata non vale più (chiave del server cambiata, stato
                # cancellato): fastmcp 4.2.4 non riprova da sé, perché l'SDK MCP avvolge
                # l'errore in un ExceptionGroup. Si dimentica e si rifà il login una volta.
                await self._forget_registration()
                await super().__aenter__()  # type: ignore[no-untyped-call]
        except Exception as exc:
            self._failures.record(describe_failure(exc, self._bridge_url, self._login_timeout))
            raise
        finally:
            lock.release()
        return self

    async def _forget_registration(self) -> None:
        oauth = getattr(self.transport, "auth", None)
        if isinstance(oauth, OAuth):
            await oauth.token_storage_adapter.clear()
            # Al prossimo flusso l'OAuth rilegge dall'archivio, ora vuoto (lo fa anche fastmcp
            # nel suo nuovo tentativo).
            oauth._initialized = False


def build_bridge_proxy(
    url: str,
    store: KeychainTokenStore,
    *,
    login_timeout: float,
    httpx_client_factory: Any = None,
) -> FastMCP[Any]:
    """Il proxy del ponte verso ``url``, senza avviarlo.

    ``httpx_client_factory`` è interno: nei test porta le richieste al server in processo.
    """
    oauth = BridgeOAuth(
        bridge_url=url,
        lock_timeout=login_timeout,
        scopes=SCOPES,
        client_name=CLIENT_NAME,
        token_storage=store,
        callback_timeout=login_timeout,
        httpx_client_factory=httpx_client_factory,
    )
    transport = StreamableHttpTransport(url, auth=oauth, httpx_client_factory=httpx_client_factory)
    failures = FailureLog()
    client = LockedClient(transport, bridge_url=url, login_timeout=login_timeout, failures=failures)
    proxy = create_proxy(client, name="interacta")
    # Per primo, così copre anche ``initialize``: il proxy di fastmcp vi legge i metadati del
    # server con un suo middleware, che si collega già lì.
    proxy.middleware.insert(0, BridgeErrorMiddleware(failures))
    return proxy


def _run_proxy(url: str, store: KeychainTokenStore, *, login_timeout: float) -> None:
    """Avvia il proxy stdio verso ``url``; resta in ascolto finché il client chiude."""
    proxy = build_bridge_proxy(url, store, login_timeout=login_timeout)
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
