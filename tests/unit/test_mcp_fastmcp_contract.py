# SPDX-License-Identifier: Apache-2.0
"""Garanzie di fastmcp su cui poggia il server MCP (spec 11, T05).

Questi test non provano codice di pynteracta: fissano i comportamenti di fastmcp che il piano
dà per buoni e scattano se un aggiornamento li cambia.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import threading
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

import httpx2
import pytest
from cryptography.fernet import Fernet
from fastmcp import Client, FastMCP
from fastmcp.client.transports.http import StreamableHttpTransport
from fastmcp.exceptions import NotFoundError, ToolError, ValidationError
from fastmcp.server import create_proxy
from fastmcp.server.auth.oauth_proxy.upstream import AsyncOAuth2Client
from fastmcp.server.auth.providers.google import GoogleProvider
from fastmcp.server.dependencies import get_access_token
from fastmcp.server.middleware import Middleware, MiddlewareContext
from key_value.aio.stores.filetree import (
    FileTreeStore,
    FileTreeV1CollectionSanitizationStrategy,
    FileTreeV1KeySanitizationStrategy,
)
from key_value.aio.stores.memory import MemoryStore
from key_value.aio.wrappers.encryption import FernetEncryptionWrapper
from mcp_http_helpers import (
    CLIENT_SECRET,
    PERSON_A,
    WEB_CLIENT_ID,
    FakeGoogle,
    asgi_client_factory,
    http_client,
    json_of,
    login,
    refresh,
    register,
    shift_state_clock,
)
from pydantic import Field
from starlette.requests import Request
from starlette.responses import JSONResponse

_OUR_TEXT = "[validation] testo nostro"
_SECRET = "dettaglio-interno-da-non-mostrare"


class _Translate(Middleware):
    """Trasforma gli errori di validazione degli argomenti in un ``ToolError`` nostro."""

    def __init__(self) -> None:
        self.seen: list[Exception] = []

    async def on_call_tool(self, context: MiddlewareContext[Any], call_next: Any) -> Any:
        try:
            return await call_next(context)
        except ValidationError as exc:
            self.seen.append(exc)
            raise ToolError(_OUR_TEXT) from None


def _server() -> tuple[FastMCP, _Translate, dict[str, int]]:
    mcp = FastMCP("contract", mask_error_details=True)
    middleware = _Translate()
    mcp.add_middleware(middleware)
    threads: dict[str, int] = {}

    @mcp.tool(annotations={"readOnlyHint": True})
    def read_thing(n: Annotated[int, Field(description="A number.")]) -> dict[str, Any]:
        """Read only."""
        threads["tool"] = threading.get_ident()
        return {"n": n}

    @mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
    def delete_thing() -> dict[str, Any]:
        """Destructive."""
        raise RuntimeError(_SECRET)

    return mcp, middleware, threads


def _text(result: Any) -> str:
    return "".join(getattr(block, "text", "") for block in result.content)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    [{"n": "abc"}, {}, {"n": 1, "unexpected": 2}],
    ids=["tipo-sbagliato", "mancante", "sconosciuto"],
)
async def test_middleware_translates_argument_validation_errors(arguments: dict[str, Any]) -> None:
    mcp, middleware, _ = _server()
    async with Client(mcp) as client:
        result = await client.call_tool("read_thing", arguments, raise_on_error=False)
    assert result.is_error is True
    assert _text(result) == _OUR_TEXT
    assert len(middleware.seen) == 1


@pytest.mark.asyncio
async def test_unknown_tool_is_not_a_validation_error() -> None:
    mcp, middleware, _ = _server()
    async with Client(mcp) as client:
        result = await client.call_tool("no_such_tool", {}, raise_on_error=False)
    assert result.is_error is True
    assert "Unknown tool" in _text(result)
    assert middleware.seen == []
    assert not issubclass(NotFoundError, ValidationError)


@pytest.mark.asyncio
async def test_list_tools_exposes_annotations() -> None:
    mcp, _, _ = _server()
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
    read, delete = tools["read_thing"].annotations, tools["delete_thing"].annotations
    assert read is not None
    assert delete is not None
    assert read.read_only_hint is True
    assert read.destructive_hint is None
    assert delete.read_only_hint is False
    assert delete.destructive_hint is True


@pytest.mark.asyncio
async def test_sync_tool_runs_outside_event_loop_thread() -> None:
    mcp, _, threads = _server()
    async with Client(mcp) as client:
        result = await client.call_tool("read_thing", {"n": 3}, raise_on_error=False)
    assert result.is_error is False
    assert result.structured_content == {"n": 3}
    assert threads["tool"] != threading.get_ident()


@pytest.mark.asyncio
async def test_mask_error_details_hides_unexpected_exception_message() -> None:
    mcp, _, _ = _server()
    async with Client(mcp) as client:
        result = await client.call_tool("delete_thing", {}, raise_on_error=False)
    assert result.is_error is True
    assert _SECRET not in _text(result)
    assert "RuntimeError" not in _text(result)


def test_settings_read_forced_environment_before_import() -> None:
    code = (
        "import json, fastmcp; s = fastmcp.settings; "
        "print(json.dumps([s.show_server_banner, s.check_for_updates, s.telemetry_mode, "
        "s.log_enabled]))"
    )
    env = {
        **os.environ,
        "FASTMCP_SHOW_SERVER_BANNER": "false",
        "FASTMCP_CHECK_FOR_UPDATES": "off",
        "FASTMCP_TELEMETRY_MODE": "off",
        "FASTMCP_LOG_ENABLED": "false",
        "FASTMCP_ENV_FILE": os.devnull,
    }
    proc = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True
    )
    assert json.loads(proc.stdout) == [False, "off", "off", False]


# --- Garanzie per il server di rete e il ponte (spec 14, T02) -------------------------------

_BASE = "http://127.0.0.1:8765"
_RESOURCE = f"{_BASE}/mcp"


class _Upstream(AsyncOAuth2Client):
    """Client verso il token endpoint di Google finto."""

    def __init__(self, transport: httpx2.AsyncBaseTransport, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._client = httpx2.AsyncClient(transport=transport)


class _Provider(GoogleProvider):
    """``GoogleProvider`` con Google finto, come lo costruirà il server di rete."""

    def __init__(self, google: FakeGoogle, upstream_calls: list[str], **kwargs: Any) -> None:
        self._google_transport = google.transport()
        self._upstream_calls = upstream_calls
        super().__init__(http_client=httpx2.AsyncClient(transport=self._google_transport), **kwargs)

    def _create_upstream_oauth_client(self) -> AsyncOAuth2Client:
        base = super()._create_upstream_oauth_client()
        self._upstream_calls.append("upstream")
        return _Upstream(
            self._google_transport,
            client_id=base.client_id,
            client_secret=base.client_secret,
            token_endpoint_auth_method=base.token_endpoint_auth_method,
        )


@dataclass
class _Network:
    mcp: FastMCP
    provider: GoogleProvider
    google: FakeGoogle
    upstream_calls: list[str]
    seen: dict[str, Any]


def _network_server(**provider_options: Any) -> _Network:
    google = FakeGoogle()
    upstream_calls: list[str] = []
    provider = _Provider(
        google,
        upstream_calls,
        client_id=WEB_CLIENT_ID,
        client_secret=CLIENT_SECRET,
        base_url=_BASE,
        required_scopes=["openid", "email"],
        allowed_client_redirect_uris=["http://localhost:*", "http://127.0.0.1:*"],
        jwt_signing_key=b"k" * 32,
        require_authorization_consent="remember",
        **{"client_storage": MemoryStore(), **provider_options},
    )
    mcp = FastMCP("contract-http", auth=provider)
    seen: dict[str, Any] = {}

    @mcp.tool
    def who() -> dict[str, Any]:
        seen["thread"] = threading.get_ident()
        token = get_access_token()
        return {"sub": token.subject if token else None, "token": token.token if token else None}

    @mcp.custom_route("/health", methods=["GET"])
    async def health(_request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok"})

    return _Network(mcp, provider, google, upstream_calls, seen)


def _bearer_client(app: Any, token: str) -> Client[Any]:
    transport = StreamableHttpTransport(
        _RESOURCE, auth=token, httpx_client_factory=asgi_client_factory(app)
    )
    return Client(transport)


@pytest.mark.asyncio
async def test_access_token_reaches_sync_tool_in_worker_thread() -> None:
    """(a) ``get_access_token()`` dentro uno strumento sincrono, in un thread di lavoro."""
    net = _network_server()
    app = net.mcp.http_app(path="/mcp")
    async with http_client(app, _BASE) as http:
        trace = await login(http, PERSON_A, resource=_RESOURCE)
        async with _bearer_client(app, trace.tokens["access_token"]) as client:
            result = await client.call_tool("who", {})
    assert result.structured_content == {"sub": PERSON_A.sub, "token": PERSON_A.access_token(1)}
    assert net.seen["thread"] != threading.get_ident()


@pytest.mark.asyncio
async def test_custom_route_needs_no_bearer_and_mcp_does() -> None:
    """(b) ``@custom_route`` senza autenticazione; ``/mcp`` senza bearer risponde ``401``."""
    net = _network_server()
    app = net.mcp.http_app(path="/mcp")
    async with http_client(app, _BASE) as http:
        health = await http.get("/health")
        mcp = await http.post("/mcp", json={})
    assert health.status_code == 200  # noqa: PLR2004
    assert json_of(health) == {"status": "ok"}
    assert mcp.status_code == 401  # noqa: PLR2004
    assert "resource_metadata" in mcp.headers["www-authenticate"]
    assert net.google.calls == []


@pytest.mark.asyncio
async def test_outer_asgi_middleware_sees_authenticated_user() -> None:
    """(c) Un middleware ASGI esterno vede ``scope["user"]`` dopo l'autenticazione."""
    net = _network_server()
    users: list[Any] = []
    inner = net.mcp.http_app(path="/mcp")

    async def outer(scope: Any, receive: Any, send: Any) -> None:
        await inner(scope, receive, send)
        if scope["type"] == "http" and scope["path"] == "/mcp":
            users.append(scope.get("user"))

    async with http_client(outer, _BASE) as http:
        trace = await login(http, PERSON_A, resource=_RESOURCE)
        async with _bearer_client(outer, trace.tokens["access_token"]) as client:
            await client.call_tool("who", {})
    subjects = {getattr(getattr(user, "access_token", None), "subject", None) for user in users}
    assert PERSON_A.sub in subjects


@pytest.mark.asyncio
async def test_proxy_enters_a_fresh_disconnected_client_per_request() -> None:
    """(d) ``create_proxy`` con un ``Client`` non connesso entra in un client a ogni richiesta."""
    backend = FastMCP("backend")

    @backend.tool
    def ping() -> str:
        return "pong"

    entered: list[int] = []

    class _Counting(Client[Any]):
        async def __aenter__(self) -> _Counting:
            entered.append(id(self))
            return await super().__aenter__()

    proxy = create_proxy(_Counting(backend), name="ponte")
    async with Client(proxy) as client:
        await client.call_tool("ping", {})
        await client.call_tool("ping", {})
    assert len(entered) >= 2  # noqa: PLR2004


@pytest.mark.asyncio
async def test_fernet_wrapper_treats_another_key_as_missing() -> None:
    """(e) Con un'altra chiave l'archivio cifrato risponde come se la voce non ci fosse."""
    store = MemoryStore()
    first = FernetEncryptionWrapper(
        key_value=store, fernet=Fernet(Fernet.generate_key()), raise_on_decryption_error=False
    )
    second = FernetEncryptionWrapper(
        key_value=store, fernet=Fernet(Fernet.generate_key()), raise_on_decryption_error=False
    )
    await first.put(key="k", value={"refresh_token": "1//segreto"}, collection="c")
    assert await first.get(key="k", collection="c") == {"refresh_token": "1//segreto"}
    assert await second.get(key="k", collection="c") is None


@pytest.mark.asyncio
async def test_remembered_consent_skips_the_page_on_the_second_authorization() -> None:
    """(f) Consenso ``"remember"``: pagina la prima volta, poi redirect diretto a Google.

    Il browser simulato deve mandare ``Sec-Fetch-Site: none`` (navigazione della persona).
    """
    net = _network_server()
    app = net.mcp.http_app(path="/mcp")
    async with http_client(app, _BASE) as http:
        first = await login(http, PERSON_A, resource=_RESOURCE)
        second = await login(http, PERSON_A, resource=_RESOURCE, client_id=first.client_id)
    assert first.consent_page_shown is True
    assert second.consent_page_shown is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("redirect_uri", "accepted"),
    [
        ("http://localhost:5555/callback", True),
        ("http://127.0.0.1:5555/callback", True),
        ("http://evil.example/callback", False),
        ("https://evil.example/callback", False),
    ],
)
async def test_redirect_allowlist_filters_registration(redirect_uri: str, accepted: bool) -> None:
    """(g) ``allowed_client_redirect_uris`` rifiuta gli host non elencati."""
    net = _network_server()
    app = net.mcp.http_app(path="/mcp")
    async with http_client(app, _BASE) as http:
        response = await register(http, redirect_uri)
    assert (response.status_code == 201) is accepted  # noqa: PLR2004


@pytest.mark.asyncio
async def test_exchange_and_refresh_use_the_upstream_client_factory() -> None:
    """(h) Scambio del codice e rinnovo passano da ``_create_upstream_oauth_client``."""
    net = _network_server()
    app = net.mcp.http_app(path="/mcp")
    async with http_client(app, _BASE) as http:
        trace = await login(http, PERSON_A, resource=_RESOURCE)
        exchanged = len(net.upstream_calls)
        renewed = await refresh(http, trace.client_id, trace.tokens["refresh_token"])
    assert exchanged >= 1
    assert renewed.status_code == 200  # noqa: PLR2004
    assert len(net.upstream_calls) > exchanged
    assert "POST oauth2.googleapis.com/token" in net.google.calls


# --- Scadenza delle registrazioni e pulizia dello stato (spec 18, T02) -----------------------

_CLIENTS = "mcp-oauth-proxy-clients"
_MONTH = 30 * 24 * 3600


def _file_store(directory: Path) -> FileTreeStore:
    return FileTreeStore(
        data_directory=directory,
        key_sanitization_strategy=FileTreeV1KeySanitizationStrategy(directory),
        collection_sanitization_strategy=FileTreeV1CollectionSanitizationStrategy(directory),
    )


@pytest.mark.asyncio
async def test_registration_lifetime_is_set_and_renewed_by_a_token_exchange(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """(i) La durata delle registrazioni dà una scadenza e lo scambio del codice la rinnova.

    ``GoogleProvider`` non accetta ``client_registration_ttl_seconds`` nel costruttore, che è
    solo di ``OAuthProxy``: il server di rete la imposta sull'attributo, come qui.
    """
    store = MemoryStore()
    net = _network_server(client_storage=store)
    assert net.provider._client_registration_ttl_seconds is None
    net.provider._client_registration_ttl_seconds = _MONTH
    app = net.mcp.http_app(path="/mcp")
    async with http_client(app, _BASE) as http:
        client_id = (await register(http)).json()["client_id"]
        _value, at_registration = await store.ttl(key=client_id, collection=_CLIENTS)
        assert at_registration is not None
        assert at_registration == pytest.approx(_MONTH, abs=60)
        shift_state_clock(monkeypatch, 29 * 24 * 3600)
        _value, before = await store.ttl(key=client_id, collection=_CLIENTS)
        await login(http, PERSON_A, resource=_RESOURCE, client_id=client_id)
        _value, after = await store.ttl(key=client_id, collection=_CLIENTS)
    assert before == pytest.approx(24 * 3600, abs=60)
    assert after == pytest.approx(_MONTH, abs=60)


@pytest.mark.asyncio
async def test_registration_without_lifetime_never_expires() -> None:
    """(i) Senza la durata una registrazione non ha scadenza: il predefinito di fastmcp."""
    store = MemoryStore()
    net = _network_server(client_storage=store)
    app = net.mcp.http_app(path="/mcp")
    async with http_client(app, _BASE) as http:
        client_id = (await register(http)).json()["client_id"]
    value, lifetime = await store.ttl(key=client_id, collection=_CLIENTS)
    assert value is not None
    assert lifetime is None


@pytest.mark.asyncio
async def test_file_store_cull_removes_only_expired_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """(l) ``cull()`` cancella i file delle voci scadute e lascia gli altri."""
    store = _file_store(tmp_path)
    await store.put(key="scade", value={"a": 1}, collection="c", ttl=60)
    await store.put(key="resta", value={"a": 2}, collection="c", ttl=3600)
    await store.put(key="sempre", value={"a": 3}, collection="c")
    shift_state_clock(monkeypatch, 120)
    await store.cull()
    assert await store.get(key="scade", collection="c") is None
    assert await store.get(key="resta", collection="c") == {"a": 2}
    assert await store.get(key="sempre", collection="c") == {"a": 3}
    entries = [path for path in tmp_path.glob("*/*.json")]
    assert len(entries) == 2  # noqa: PLR2004


@pytest.mark.asyncio
async def test_file_store_layout_on_disk(tmp_path: Path) -> None:
    """(m) Il formato su disco su cui poggia la scadenza delle registrazioni già salvate."""
    fernet = Fernet(Fernet.generate_key())
    store = FernetEncryptionWrapper(
        key_value=_file_store(tmp_path), fernet=fernet, raise_on_decryption_error=False
    )
    value = {"client_id": "0b9f6c1e-aaaa-bbbb-cccc-000000000001", "n": 1}
    await store.put(key=value["client_id"], value=value, collection=_CLIENTS)
    await store.put(key="con-scadenza", value={"n": 2}, collection=_CLIENTS, ttl=60)
    infos = [json.loads(path.read_text()) for path in tmp_path.glob("*-info.json")]
    assert [info["collection"] for info in infos] == [_CLIENTS]
    directory = Path(infos[0]["directory"])
    assert directory.parent == tmp_path
    entries = [json.loads(path.read_text()) for path in sorted(directory.glob("*.json"))]
    assert len(entries) == 2  # noqa: PLR2004
    forever = next(entry for entry in entries if "expires_at" not in entry)
    expiring = next(entry for entry in entries if "expires_at" in entry)
    assert isinstance(expiring["expires_at"], str)
    payload = forever["value"]
    assert set(payload) == {"__encrypted_data__", "__encryption_version__"}
    assert json.loads(fernet.decrypt(base64.b64decode(payload["__encrypted_data__"]))) == value


@pytest.mark.asyncio
async def test_server_lifespan_runs_with_the_http_app() -> None:
    """(n) Il ``lifespan`` dato a ``FastMCP`` parte e si ferma con l'app di ``http_app()``."""
    events: list[str] = []

    @asynccontextmanager
    async def lifespan(_server: FastMCP[Any]) -> Any:
        events.append("start")
        try:
            yield {}
        finally:
            events.append("stop")

    mcp: FastMCP[Any] = FastMCP("contract-lifespan", lifespan=lifespan)
    async with http_client(mcp.http_app(path="/mcp"), _BASE):
        assert events == ["start"]
    assert events == ["start", "stop"]
