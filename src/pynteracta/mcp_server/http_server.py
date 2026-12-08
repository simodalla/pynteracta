# SPDX-License-Identifier: Apache-2.0
"""Server MCP di rete: login Google tramite il proxy OAuth del server (spec 14, RF-028).

Il server fa da resource server OAuth e da proxy verso Google con il client "Web" dell'ente.
A ogni chiamata di uno strumento prende dalla richiesta il token Google della persona e usa la
sessione di quella persona (:class:`~pynteracta.mcp_server.sources.PersonSessions`).

Questo modulo importa fastmcp: va importato solo da :mod:`pynteracta.mcp_server`, dopo che le
impostazioni di fastmcp sono state forzate.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import httpx2
import structlog
import uvicorn
from cryptography.fernet import Fernet
from fastmcp import FastMCP
from fastmcp.server.auth.oauth_proxy.upstream import AsyncOAuth2Client
from fastmcp.server.auth.providers.google import GoogleProvider
from fastmcp.server.dependencies import get_access_token
from key_value.aio.errors import DeserializationError
from key_value.aio.protocols.key_value import AsyncKeyValue
from key_value.aio.stores.filetree import (
    FileTreeStore,
    FileTreeV1CollectionSanitizationStrategy,
    FileTreeV1KeySanitizationStrategy,
)
from key_value.aio.wrappers.base import BaseWrapper
from key_value.aio.wrappers.encryption import FernetEncryptionWrapper
from mcp.server.auth.provider import RefreshToken, TokenError
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from pynteracta import __version__
from pynteracta.config import Profile
from pynteracta.exceptions import AuthenticationError
from pynteracta.mcp_server.access_log import AccessLogMiddleware
from pynteracta.mcp_server.errors import ErrorTranslationMiddleware
from pynteracta.mcp_server.google_check import (
    GoogleOutageMiddleware,
    OutageMarkingClient,
    mark_renewal_unavailable,
)
from pynteracta.mcp_server.http_settings import (
    SHORT_CLIENT_REGISTRATION_TTL,
    HttpSecrets,
    HttpSettings,
)
from pynteracta.mcp_server.keys import ServerKeys
from pynteracta.mcp_server.rate_limit import (
    PersonQueueMiddleware,
    PersonRateLimitMiddleware,
    WriteActivityMiddleware,
)
from pynteracta.mcp_server.server import (
    SERVER_NAME,
    ServerContext,
    register_tools,
    server_instructions,
)
from pynteracta.mcp_server.sources import Person, PersonSessions
from pynteracta.mcp_server.state_cleanup import (
    CLEANUP_INTERVAL_SECONDS,
    LegacyRegistrations,
    StateCleaner,
)
from pynteracta.mcp_server.writes import WriteBudget

# Lo scope minimo che il tenant accetta allo scambio del token Google (ADR 0002).
SCOPES = ["openid", "email"]
# Solo client sulla postazione della persona: il ponte e Claude Code (RF-028c).
LOOPBACK_REDIRECTS = ["http://localhost:*", "http://127.0.0.1:*"]
MCP_PATH = "/mcp"
# Una verifica riuscita del token presso Google vale 5 minuti, mai oltre la scadenza del token
# (14-C42): sul campo ogni richiesta passava da Google, e un timeout raro faceva rifare il login.
VERIFY_CACHE_SECONDS = 300
# Lo stesso timeout predefinito del verificatore di fastmcp.
_VERIFY_TIMEOUT_SECONDS = 10
# All'arresto le connessioni ancora aperte, compresi gli stream che i client MCP tengono aperti
# a lungo, si chiudono entro questo tempo (14-C44): senza limite uvicorn le aspetterebbe e
# systemd ucciderebbe il processo dopo 90 s.
SHUTDOWN_TIMEOUT_SECONDS = 5

_log = structlog.get_logger("pynteracta.mcp_server.http")

_NO_PERSON = "No signed-in person in this request: sign in again from your MCP client."


class PynteractaGoogleProvider(GoogleProvider):
    """Il proxy OAuth verso Google del server di rete.

    La verifica dei token presso Google passa da un client il cui trasporto annota sulla
    richiesta un Google che non risponde (:mod:`~pynteracta.mcp_server.google_check`), ed è
    ricordata per :data:`VERIFY_CACHE_SECONDS`.

    ``google_transport`` è interno e serve ai test: sostituisce la rete verso Google sia nella
    verifica dei token sia nello scambio del codice e nel rinnovo. In produzione è ``None``.
    """

    def __init__(
        self,
        *,
        google_transport: httpx2.AsyncBaseTransport | None = None,
        client_registration_ttl: int | None = None,
        **kwargs: Any,
    ) -> None:
        self._google_transport = google_transport
        # In produzione nessun trasporto esplicito: httpx2 rispetta i proxy dell'ambiente.
        options: dict[str, Any] = (
            {} if google_transport is None else {"transport": google_transport}
        )
        kwargs["http_client"] = OutageMarkingClient(timeout=_VERIFY_TIMEOUT_SECONDS, **options)
        kwargs.setdefault("cache_ttl_seconds", VERIFY_CACHE_SECONDS)
        super().__init__(**kwargs)
        # ``GoogleProvider`` non accetta la durata delle registrazioni che ``OAuthProxy``
        # conosce: si imposta l'attributo che il proxy legge quando salva e rinnova una
        # registrazione (contratto fissato in ``test_mcp_fastmcp_contract.py``).
        self._client_registration_ttl_seconds = client_registration_ttl

    def _create_upstream_oauth_client(self) -> AsyncOAuth2Client:
        client = super()._create_upstream_oauth_client()
        if self._google_transport is not None:
            # Il client appena creato non ha fatto richieste: si sostituisce il suo client
            # HTTP con uno sul trasporto dei test (punto di estensione indicato da fastmcp).
            client._client = httpx2.AsyncClient(transport=self._google_transport)
        return client

    async def exchange_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: RefreshToken, scopes: list[str]
    ) -> OAuthToken:
        """Il rinnovo dei token di un client; se Google non risponde, ``503`` e non ``500``.

        Un errore di rete o un ``5xx`` di Google non è un rifiuto: il refresh token del client
        non è consumato. La richiesta è annotata e il middleware esterno risponde ``503`` con
        ``Retry-After`` (:mod:`~pynteracta.mcp_server.google_check`). Il server non ritenta.
        """
        try:
            return await super().exchange_refresh_token(client, refresh_token, scopes)
        except (httpx2.TransportError, httpx2.HTTPStatusError):
            mark_renewal_unavailable()
            msg = "The upstream identity provider did not answer the renewal."
            raise TokenError("invalid_request", msg) from None


def current_person() -> Person:
    """La persona della richiesta in corso: solo ``sub`` e token Google, mai email o nome.

    Raises:
        AuthenticationError: la richiesta non porta un token verificato.
    """
    token = get_access_token()
    if token is None or not token.subject:
        raise AuthenticationError(_NO_PERSON)
    return Person(sub=token.subject, google_token=token.token)


class _UnreadableAsMissing(BaseWrapper):
    """Una voce dell'archivio che non si riesce a leggere vale come assente.

    Una voce rovinata (scrittura interrotta, formato di un'altra versione) fa fallire la
    lettura; trattarla come assente porta la persona a rifare il login invece di un errore
    ``500`` (caso limite della spec 14). Nel log va solo il nome della collezione.
    """

    def __init__(self, key_value: AsyncKeyValue) -> None:
        self.key_value = key_value
        super().__init__()

    async def get(self, key: str, *, collection: str | None = None) -> dict[str, Any] | None:
        try:
            return await self.key_value.get(key, collection=collection)
        except DeserializationError:
            _log.warning("mcp.state_entry_unreadable", collection=collection)
            return None

    async def get_many(
        self, keys: Sequence[str], *, collection: str | None = None
    ) -> list[dict[str, Any] | None]:
        return [await self.get(key, collection=collection) for key in keys]

    async def ttl(
        self, key: str, *, collection: str | None = None
    ) -> tuple[dict[str, Any] | None, float | None]:
        try:
            return await self.key_value.ttl(key, collection=collection)
        except DeserializationError:
            _log.warning("mcp.state_entry_unreadable", collection=collection)
            return None, None

    async def ttl_many(
        self, keys: Sequence[str], *, collection: str | None = None
    ) -> list[tuple[dict[str, Any] | None, float | None]]:
        return [await self.ttl(key, collection=collection) for key in keys]


def _state_store(settings: HttpSettings, keys: ServerKeys) -> tuple[AsyncKeyValue, FileTreeStore]:
    """Archivio dello stato del proxy OAuth: file nella cartella dello stato, cifrati.

    Una voce scritta con un'altra chiave, o rovinata, vale come assente: chi si collega rifà il
    login (RNF-014a). Restituisce anche l'archivio su file, che la pulizia delle voci scadute
    usa direttamente.
    """
    directory = settings.state_dir
    files = FileTreeStore(
        data_directory=directory,
        key_sanitization_strategy=FileTreeV1KeySanitizationStrategy(directory),
        collection_sanitization_strategy=FileTreeV1CollectionSanitizationStrategy(directory),
    )
    encrypted = FernetEncryptionWrapper(
        key_value=files, fernet=Fernet(keys.storage_fernet_key), raise_on_decryption_error=False
    )
    return _UnreadableAsMissing(encrypted), files


def build_http_server(
    settings: HttpSettings,
    profile_name: str,
    profile: Profile,
    secrets: HttpSecrets,
    *,
    google_transport: httpx2.AsyncBaseTransport | None = None,
) -> FastMCP[Any]:
    """Costruisce il server di rete senza avviarlo: nessuna richiesta di rete.

    Dal profilo usa solo indirizzo, percorso, versione dell'API e timeout del tenant.
    """
    keys = ServerKeys.derive(secrets.server_key.reveal())
    store, files = _state_store(settings, keys)
    provider = PynteractaGoogleProvider(
        google_transport=google_transport,
        client_registration_ttl=settings.client_registration_ttl,
        client_id=settings.web_client_id,
        client_secret=secrets.client_secret.reveal().decode(),
        base_url=settings.public_url,
        required_scopes=SCOPES,
        allowed_client_redirect_uris=LOOPBACK_REDIRECTS,
        client_storage=store,
        jwt_signing_key=keys.jwt_signing_key,
        require_authorization_consent="remember",
    )
    if settings.client_registration_ttl < SHORT_CLIENT_REGISTRATION_TTL:
        # Il server parte lo stesso: la durata resta una scelta di chi lo gestisce.
        _log.warning(
            "mcp.client_registration_ttl_short",
            client_registration_ttl=settings.client_registration_ttl,
            detail=(
                "Client registrations may expire between two token renewals: people would "
                "sign in again in the browser every time."
            ),
        )
    # Le registrazioni salvate senza scadenza la ricevono al primo avvio (18-C21).
    legacy = LegacyRegistrations(
        state_dir=settings.state_dir,
        store=store,
        fernet=Fernet(keys.storage_fernet_key),
        ttl=settings.client_registration_ttl,
    )
    sessions = PersonSessions(
        base_url=str(profile.base_url),
        base_path=profile.base_path,
        api_version=profile.api_version,
        timeout=profile.timeout_seconds,
        idle_timeout=settings.session_idle_timeout,
        max_sessions=settings.max_sessions,
        current_person=current_person,
        opaque_id=keys.opaque_id,
    )
    context = ServerContext(
        profile=profile,
        profile_name=profile_name,
        enable_task_writes=False,
        warnings=(),
        mode="http",
        source=sessions,
        policy=settings.policy,
        # Il tetto è per persona e riparte dopo session_idle_timeout senza chiamate (RF-031).
        budget=WriteBudget(settings.max_writes, idle_timeout=settings.session_idle_timeout),
    )
    mcp: FastMCP[Any] = FastMCP(
        SERVER_NAME,
        instructions=server_instructions(context.policy, "http"),
        version=__version__,
        mask_error_details=True,
        auth=provider,
        # Le voci scadute dello stato si cancellano all'avvio e poi ogni ora (RNF-014d).
        lifespan=StateCleaner(
            files, interval=CLEANUP_INTERVAL_SECONDS, prepare=legacy.expire
        ).lifespan,
    )
    _register(mcp, context, rate_limit=settings.rate_limit)
    return mcp


def _register(mcp: FastMCP[Any], context: ServerContext, *, rate_limit: int) -> None:
    register_tools(mcp, context)
    mcp.add_middleware(ErrorTranslationMiddleware())
    # Prima del limite di frequenza: anche una chiamata rifiutata è attività della persona.
    mcp.add_middleware(WriteActivityMiddleware(context.budget))
    mcp.add_middleware(PersonRateLimitMiddleware(rate_limit))
    # Dopo il limite di frequenza: una chiamata rifiutata non aspetta in coda.
    mcp.add_middleware(PersonQueueMiddleware())

    @mcp.custom_route("/health", methods=["GET"])
    async def health(_request: Request) -> JSONResponse:
        # Nessuna richiesta a Google o a Interacta, nessun dettaglio (RF-028g).
        return JSONResponse({"status": "ok"})


def build_asgi_app(server: FastMCP[Any], settings: HttpSettings, secrets: HttpSecrets) -> ASGIApp:
    """L'app ASGI del server: protezione dell'header ``Host``, ``503`` quando Google non
    risponde alla verifica, log di accesso senza query (che vede lo stato finale)."""
    public_host = httpx2.URL(settings.public_url).host
    app = server.http_app(path=MCP_PATH, allowed_hosts=[public_host, settings.host])
    keys = ServerKeys.derive(secrets.server_key.reveal())
    return AccessLogMiddleware(GoogleOutageMiddleware(app), keys.opaque_id)


def make_uvicorn_server(app: ASGIApp, settings: HttpSettings) -> uvicorn.Server:
    """Il server uvicorn: log di accesso spento, nessuna configurazione dei log, TLS facoltativo.

    Il log di accesso di uvicorn registrerebbe la query (authorization code e ``state``): al
    suo posto c'è :class:`~pynteracta.mcp_server.access_log.AccessLogMiddleware` (RNF-014b).
    All'arresto le connessioni aperte si chiudono entro :data:`SHUTDOWN_TIMEOUT_SECONDS`.
    """
    config = uvicorn.Config(
        app,
        host=settings.host,
        port=settings.port,
        access_log=False,
        log_config=None,
        server_header=False,
        ssl_certfile=None if settings.tls_cert_file is None else str(settings.tls_cert_file),
        ssl_keyfile=None if settings.tls_key_file is None else str(settings.tls_key_file),
        lifespan="on",
        timeout_graceful_shutdown=SHUTDOWN_TIMEOUT_SECONDS,
    )
    return uvicorn.Server(config)


def run_http(app: ASGIApp, settings: HttpSettings) -> None:
    """Apre la porta e resta in ascolto finché il processo non viene fermato."""
    make_uvicorn_server(app, settings).run()
