# SPDX-License-Identifier: Apache-2.0
"""Helper dei test del server MCP di rete (spec 14).

Nessuna rete esterna: Google è :class:`FakeGoogle`, un ``httpx2.MockTransport`` (fastmcp usa
``httpx2``, che ``respx`` non intercetta); il server HTTP gira in processo sul trasporto ASGI di
fastmcp; il login della persona è fatto senza browser da :func:`login`.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import httpx2
from fastmcp.utilities.asgi_transport import StreamingASGITransport, run_asgi_lifespan
from starlette.types import ASGIApp

WEB_CLIENT_ID = "web-client-finto.apps.googleusercontent.com"
CLIENT_SECRET = "segreto-finto-client-web"
EMAIL_SCOPE = "https://www.googleapis.com/auth/userinfo.email"
SCOPES = ("openid", EMAIL_SCOPE)
REDIRECT_URI = "http://localhost:5555/callback"
# Header di una navigazione avviata dalla persona (barra degli indirizzi o client MCP): senza,
# il consenso "remember" di fastmcp mostra sempre la pagina.
NAVIGATION = {"Sec-Fetch-Site": "none"}


@dataclass(frozen=True)
class Person:
    """Una persona simulata: ``sub`` di Google, email e nome riconoscibili nei log."""

    key: str
    sub: str
    email: str
    name: str

    @property
    def code(self) -> str:
        """L'authorization code che Google finto restituisce per questa persona."""
        return f"codice-finto-{self.key}"

    @property
    def refresh_token(self) -> str:
        """Il refresh token Google di questa persona."""
        return f"1//refresh-finto-{self.key}"

    def access_token(self, generation: int) -> str:
        """Il token Google della persona alla generazione ``generation`` (1 = login)."""
        return f"ya29.finto-{self.key}-{generation}"


PERSON_A = Person("A", "sub-finto-A", "mario.rossi@example.org", "Mario Rossi")
PERSON_B = Person("B", "sub-finto-B", "anna.bianchi@example.org", "Anna Bianchi")
PEOPLE = (PERSON_A, PERSON_B)


class _StalledBody(httpx2.AsyncByteStream):
    """Il corpo di una risposta che va in timeout mentre lo si legge."""

    def __init__(self, request: httpx2.Request) -> None:
        self._request = request

    async def __aiter__(self) -> AsyncIterator[bytes]:
        raise httpx2.ReadTimeout("timeout simulato nella lettura", request=self._request)
        yield b""  # pragma: no cover


@dataclass
class FakeGoogle:
    """Google finto: token endpoint, ``tokeninfo`` e ``userinfo`` per le persone simulate.

    ``calls`` registra metodo e percorso di ogni richiesta; ``revoked`` contiene i token Google
    che ``tokeninfo`` rifiuta; ``refresh_rejected`` le persone il cui rinnovo è rifiutato.
    ``verify_failure`` simula un guasto di ``tokeninfo``: ``"timeout"``, ``"connect"``,
    ``"503"`` (Google non disponibile) o ``"400"`` (token rifiutato). ``tokeninfo_expires_in``
    è la durata residua che ``tokeninfo`` dichiara. ``token_expires_in`` è la durata dei token
    emessi dal token endpoint. ``refresh_failure`` simula un guasto del rinnovo: ``"timeout"``,
    ``"connect"`` o ``"503"``. ``verify_failure="body_timeout"`` va in timeout mentre il server
    legge la risposta di ``tokeninfo``.
    """

    audience: str = WEB_CLIENT_ID
    calls: list[str] = field(default_factory=list)
    revoked: set[str] = field(default_factory=set)
    refresh_rejected: set[str] = field(default_factory=set)
    generation: dict[str, int] = field(default_factory=dict)
    verify_failure: str | None = None
    tokeninfo_expires_in: int = 3600
    token_expires_in: int = 3600
    refresh_failure: str | None = None

    def transport(self) -> httpx2.MockTransport:
        """Il trasporto da dare al provider."""
        return httpx2.MockTransport(self._handle)

    def _by(self, predicate: Any) -> Person | None:
        return next((person for person in PEOPLE if predicate(person)), None)

    def _token_response(self, person: Person) -> httpx2.Response:
        self.generation[person.key] = self.generation.get(person.key, 0) + 1
        return httpx2.Response(
            200,
            json={
                "access_token": person.access_token(self.generation[person.key]),
                "expires_in": self.token_expires_in,
                "refresh_token": person.refresh_token,
                "scope": " ".join(SCOPES),
                "token_type": "Bearer",
                "id_token": "eyJfinto.id-token.firma",
            },
        )

    def _token(self, request: httpx2.Request) -> httpx2.Response:
        form = {key: values[0] for key, values in parse_qs(request.content.decode()).items()}
        if form.get("grant_type") == "authorization_code":
            person = self._by(lambda p: p.code == form.get("code"))
        else:
            failure = self._failure(self.refresh_failure, request)
            if failure is not None:
                return failure
            person = self._by(lambda p: p.refresh_token == form.get("refresh_token"))
            if person is not None and person.key in self.refresh_rejected:
                person = None
        if person is None:
            return httpx2.Response(400, json={"error": "invalid_grant"})
        return self._token_response(person)

    def _person_of_bearer(self, request: httpx2.Request) -> Person | None:
        token = request.headers.get("Authorization", "").removeprefix("Bearer ")
        if token in self.revoked:
            return None
        return self._by(lambda p: token.startswith(f"ya29.finto-{p.key}-"))

    def _failure(self, kind: str | None, request: httpx2.Request) -> httpx2.Response | None:
        if kind == "timeout":
            raise httpx2.ReadTimeout("timeout simulato", request=request)
        if kind == "connect":
            raise httpx2.ConnectError("connessione chiusa simulata", request=request)
        if kind == "body_timeout":
            return httpx2.Response(200, stream=_StalledBody(request))
        if kind in {"503", "400"}:
            return httpx2.Response(int(kind), json={"error": "simulato"})
        return None

    def _verify_failure(self, request: httpx2.Request) -> httpx2.Response | None:
        return self._failure(self.verify_failure, request)

    def refreshes(self) -> int:
        """Quante richieste sono arrivate al token endpoint (codice e rinnovi)."""
        return sum(call.endswith("/token") for call in self.calls)

    def _tokeninfo(self, person: Person | None) -> httpx2.Response:
        if person is None:
            return httpx2.Response(400, json={"error": "invalid_token"})
        return httpx2.Response(
            200,
            json={
                "aud": self.audience,
                "sub": person.sub,
                "scope": " ".join(SCOPES),
                "expires_in": self.tokeninfo_expires_in,
                "email": person.email,
                "email_verified": "true",
            },
        )

    def verifications(self) -> int:
        """Quante volte il server ha chiamato ``tokeninfo``."""
        return sum(call.endswith("/tokeninfo") for call in self.calls)

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        path = request.url.path
        self.calls.append(f"{request.method} {request.url.host}{path}")
        if path == "/token":
            return self._token(request)
        person = self._person_of_bearer(request)
        if path == "/tokeninfo":
            return self._verify_failure(request) or self._tokeninfo(person)
        if path == "/oauth2/v2/userinfo":
            if person is None:
                return httpx2.Response(401)
            return httpx2.Response(200, json={"email": person.email, "name": person.name})
        return httpx2.Response(404)


@asynccontextmanager
async def http_client(app: ASGIApp, base_url: str) -> AsyncIterator[httpx2.AsyncClient]:
    """Un client HTTP in processo verso ``app``, con il lifespan dell'app avviato."""
    async with (
        run_asgi_lifespan(app),
        httpx2.AsyncClient(transport=StreamingASGITransport(app), base_url=base_url) as client,
    ):
        yield client


def asgi_client_factory(app: ASGIApp) -> Any:
    """Una ``httpx_client_factory`` per i trasporti MCP di fastmcp verso ``app`` in processo."""

    def factory(**kwargs: Any) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(transport=StreamingASGITransport(app), **kwargs)

    return factory


def _pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode()).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


async def register(http: httpx2.AsyncClient, redirect_uri: str = REDIRECT_URI) -> httpx2.Response:
    """Registrazione dinamica di un client pubblico con un redirect."""
    return await http.post(
        "/register",
        json={
            "redirect_uris": [redirect_uri],
            "client_name": "client di prova",
            "token_endpoint_auth_method": "none",
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
        },
    )


def _form_value(html: str, name: str) -> str:
    match = re.search(rf'name="{name}" value="([^"]+)"', html)
    assert match is not None, f"campo {name} assente dalla pagina di consenso"
    return match.group(1)


@dataclass
class LoginTrace:
    """Ciò che è successo durante un login: risposte intermedie e token emessi al client."""

    client_id: str
    consent_page_shown: bool
    tokens: dict[str, Any]


async def authorize(
    http: httpx2.AsyncClient, client_id: str, challenge: str, resource: str
) -> httpx2.Response:
    """Apre ``/authorize`` come lo aprirebbe il browser della persona."""
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": "stato-del-client",
        "scope": " ".join(SCOPES),
        "resource": resource,
    }
    return await http.get("/authorize?" + urlencode(params), headers=NAVIGATION)


async def login(
    http: httpx2.AsyncClient,
    person: Person,
    *,
    resource: str,
    client_id: str | None = None,
) -> LoginTrace:
    """Login completo di ``person``: registrazione, consenso, Google finto, scambio del codice.

    Con ``client_id`` riusa una registrazione già fatta (stesso client, stesso browser).
    """
    if client_id is None:
        response = await register(http)
        assert response.status_code == 201, response.text  # noqa: PLR2004
        client_id = response.json()["client_id"]
    verifier, challenge = _pkce()
    response = await authorize(http, client_id, challenge, resource)
    assert response.status_code == 302, response.text  # noqa: PLR2004
    response = await http.get(response.headers["location"], headers=NAVIGATION)
    consent_page_shown = response.status_code == 200  # noqa: PLR2004
    if consent_page_shown:
        response = await http.post(
            "/consent",
            data={
                "txn_id": _form_value(response.text, "txn_id"),
                "csrf_token": _form_value(response.text, "csrf_token"),
                "action": "approve",
            },
            headers=NAVIGATION,
        )
    assert response.status_code == 302, response.text  # noqa: PLR2004
    upstream = urlparse(response.headers["location"])
    state = parse_qs(upstream.query)["state"][0]
    response = await http.get(f"/auth/callback?code={person.code}&state={state}")
    assert response.status_code == 302, response.text  # noqa: PLR2004
    code = parse_qs(urlparse(response.headers["location"]).query)["code"][0]
    response = await http.post(
        "/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
            "client_id": client_id,
            "code_verifier": verifier,
        },
    )
    assert response.status_code == 200, response.text  # noqa: PLR2004
    return LoginTrace(client_id, consent_page_shown, response.json())


async def refresh(http: httpx2.AsyncClient, client_id: str, refresh_token: str) -> httpx2.Response:
    """Rinnovo dei token del client presso il server."""
    return await http.post(
        "/token",
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
        },
    )


def json_of(response: httpx2.Response) -> Any:
    """Il corpo JSON di una risposta."""
    return json.loads(response.content)


# --- Server di rete di pynteracta (spec 14, T08) --------------------------------------------

PUBLIC_URL = "http://127.0.0.1:8765"
RESOURCE = f"{PUBLIC_URL}/mcp"
SERVER_KEY = b"chiave-del-server-finta-di-32-by"
OTHER_SERVER_KEY = b"un-altra-chiave-del-server-32-by"
TENANT = "https://api.example.com"


def write_secret(path: Path, content: bytes) -> Path:
    """Scrive un file segreto riservato (``0o600``)."""
    path.write_bytes(content)
    path.chmod(0o600)
    return path


def network_settings(tmp_path: Path, **overrides: Any) -> Any:
    """Impostazioni di prova del server di rete, con i file segreti in ``tmp_path``."""
    from pynteracta.mcp_server.http_settings import resolve_http_settings  # noqa: PLC0415

    secrets_dir = tmp_path / "secrets"
    secrets_dir.mkdir(parents=True, exist_ok=True)
    options: dict[str, Any] = {
        "public_url": PUBLIC_URL,
        "web_client_id": WEB_CLIENT_ID,
        "client_secret_file": write_secret(
            secrets_dir / "client_secret", overrides.pop("client_secret", CLIENT_SECRET).encode()
        ),
        "server_key_file": write_secret(
            secrets_dir / "server.key", overrides.pop("server_key", SERVER_KEY)
        ),
        "state_dir": tmp_path / "state",
        **overrides,
    }
    return resolve_http_settings(options, {}, {})


def shift_state_clock(monkeypatch: Any, seconds: float) -> None:
    """Sposta in avanti l'orologio con cui py-key-value calcola e legge le scadenze, solo lì."""
    from datetime import UTC, datetime, timedelta  # noqa: PLC0415

    from key_value.aio._utils import managed_entry, time_to_live  # noqa: PLC0415

    def shifted() -> datetime:
        return datetime.now(tz=UTC) + timedelta(seconds=seconds)

    monkeypatch.setattr(time_to_live, "now", shifted)
    monkeypatch.setattr(managed_entry, "now", shifted)
    monkeypatch.setattr(
        managed_entry, "now_plus", lambda seconds: shifted() + timedelta(seconds=seconds)
    )


def registration_files(state_dir: Path) -> list[Path]:
    """I file delle registrazioni dei client nella cartella dello stato del server."""
    return sorted(
        path
        for directory in state_dir.iterdir()
        if directory.is_dir() and "oauth_proxy_clients" in directory.name
        for path in directory.iterdir()
        if path.is_file()
    )


def forget_registrations(state_dir: Path) -> int:
    """Cancella le registrazioni dei client dallo stato, come se fossero scadute e ripulite."""
    files = registration_files(state_dir)
    for path in files:
        path.unlink()
    return len(files)


@dataclass
class NetworkServer:
    """Un server di rete costruito per un test, con il suo Google finto."""

    mcp: Any
    app: ASGIApp
    google: FakeGoogle
    settings: Any

    def bearer_client(self, token: str) -> Any:
        """Un ``Client`` MCP che presenta ``token`` come bearer."""
        from fastmcp import Client  # noqa: PLC0415
        from fastmcp.client.transports.http import StreamableHttpTransport  # noqa: PLC0415

        transport = StreamableHttpTransport(
            RESOURCE, auth=token, httpx_client_factory=asgi_client_factory(self.app)
        )
        return Client(transport)


def network_server(
    tmp_path: Path,
    *,
    google: FakeGoogle | None = None,
    direct_google: bool = False,
    **overrides: Any,
) -> NetworkServer:
    """Costruisce il server di rete di pynteracta con Google finto e un profilo del tenant.

    Con ``direct_google`` il server è costruito come in produzione, senza il trasporto dei
    test: serve a guardare com'è fatto il client verso Google, non a fare richieste.
    """
    from pynteracta import mcp_server  # noqa: PLC0415
    from pynteracta.config import Profile  # noqa: PLC0415
    from pynteracta.mcp_server.http_settings import (  # noqa: PLC0415
        load_secrets,
        prepare_state_dir,
    )

    google = google or FakeGoogle()
    settings = network_settings(tmp_path, **overrides)
    prepare_state_dir(settings.state_dir)
    profile = Profile(base_url=TENANT, auth_method="google_oauth2", token_cache="memory")
    secrets = load_secrets(settings)
    transport = None if direct_google else google.transport()
    mcp = mcp_server.build_http_server(
        settings, "rete", profile, secrets, google_transport=transport
    )
    app = mcp_server.build_asgi_app(mcp, settings, secrets)
    return NetworkServer(mcp, app, google, settings)


# --- Interacta finta per più persone (spec 14, T09) ------------------------------------------

USER_IDS = {"A": 7, "B": 8}


def interacta_jwt(person: Person, seconds: int = 3600) -> str:
    """Il token Interacta finto di una persona: il ``sub`` dice di chi è."""
    import jwt  # noqa: PLC0415

    exp = int((datetime.now(tz=UTC) + timedelta(seconds=seconds)).timestamp())
    return jwt.encode({"sub": f"interacta-{person.key}", "exp": exp}, "x" * 32, algorithm="HS256")


def person_of_interacta_token(authorization: str) -> Person:
    """La persona del token Interacta di una richiesta."""
    import jwt  # noqa: PLC0415

    claims = jwt.decode(authorization.removeprefix("Bearer "), options={"verify_signature": False})
    key = str(claims["sub"]).removeprefix("interacta-")
    return next(person for person in PEOPLE if person.key == key)


@dataclass
class FakeInteracta:
    """Scambio del token Google e identità corrente, distinti per persona.

    ``exchanged`` registra il token Google di ogni scambio; ``seconds`` è la durata dei token
    Interacta emessi (negativa = già scaduti).
    """

    seconds: int = 3600
    exchanged: list[str] = field(default_factory=list)
    identity_calls: list[str] = field(default_factory=list)

    def install(self) -> dict[str, Any]:
        """Installa le rotte ``respx``; va chiamata dentro ``respx.mock``."""
        import httpx  # noqa: PLC0415
        import respx  # noqa: PLC0415
        from mcp_helpers import GOOGLE_EXCHANGE_URL, IDENTITY_URL, identity_payload  # noqa: PLC0415

        def exchange(request: httpx.Request) -> httpx.Response:
            google_token = json.loads(request.content)["googleOAuth2Token"]
            self.exchanged.append(google_token)
            person = next(p for p in PEOPLE if google_token.startswith(f"ya29.finto-{p.key}-"))
            return httpx.Response(200, json={"accessToken": interacta_jwt(person, self.seconds)})

        def identity(request: httpx.Request) -> httpx.Response:
            person = person_of_interacta_token(request.headers["Authorization"])
            self.identity_calls.append(person.key)
            payload = identity_payload()
            first, last = person.name.split()
            payload["userData"].update(
                {
                    "id": USER_IDS[person.key],
                    "firstName": first,
                    "lastName": last,
                    "caption": f"Ufficio {person.key}",
                    "contactEmail": person.email,
                }
            )
            return httpx.Response(200, json=payload)

        return {
            "exchange": respx.post(GOOGLE_EXCHANGE_URL).mock(side_effect=exchange),
            "identity": respx.get(IDENTITY_URL).mock(side_effect=identity),
        }


# --- Browser simulato per il ponte (spec 14, T16) --------------------------------------------


@dataclass
class HeadlessBrowser:
    """Sostituisce ``webbrowser.open``: fa il login della persona sul server in processo.

    ``outcome`` decide che cosa fa il "browser": ``"login"`` completa consenso e Google finto e
    consegna il codice al client; ``"deny"`` consegna ``error=access_denied``; ``"ignore"`` non
    fa nulla (login che scade).
    """

    http: httpx2.AsyncClient
    person: Person
    outcome: str = "login"
    opened: list[str] = field(default_factory=list)

    def __call__(self, url: str, *_args: Any, **_kwargs: Any) -> bool:
        import asyncio  # noqa: PLC0415

        self.opened.append(url)
        if self.outcome != "ignore":
            asyncio.get_running_loop().create_task(self._act(url))
        return True

    async def _deliver(self, url: str) -> None:
        async with httpx2.AsyncClient() as local:
            await local.get(url)

    async def _act(self, url: str) -> None:
        query = parse_qs(urlparse(url).query)
        if self.outcome == "deny":
            params = {"error": "access_denied", "state": query["state"][0]}
            await self._deliver(query["redirect_uri"][0] + "?" + urlencode(params))
            return
        response = await self.http.get(url, headers=NAVIGATION)
        response = await self.http.get(response.headers["location"], headers=NAVIGATION)
        if response.status_code == 200:  # noqa: PLR2004
            response = await self.http.post(
                "/consent",
                data={
                    "txn_id": _form_value(response.text, "txn_id"),
                    "csrf_token": _form_value(response.text, "csrf_token"),
                    "action": "approve",
                },
                headers=NAVIGATION,
            )
        state = parse_qs(urlparse(response.headers["location"]).query)["state"][0]
        response = await self.http.get(f"/auth/callback?code={self.person.code}&state={state}")
        await self._deliver(response.headers["location"])
