# SPDX-License-Identifier: Apache-2.0
"""Protocollo OAuth 2.0 di Google per il login integrato (spec 10).

PKCE, indirizzo di consenso, listener del redirect su loopback, lettura di un indirizzo di
ritorno incollato, chiamate a token endpoint, userinfo e revoca. Nessuna funzione di questo
modulo scrive sullo standard output né registra codici, verificatori o token.

I nomi in ``__all__`` sono l'interfaccia pubblica per gli altri pacchetti (spec 19): una
modifica incompatibile passa da una spec e da una nota di rottura nel changelog. Il resto del
modulo è interno.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import socketserver
import time
import urllib.parse
from collections.abc import Sequence
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import TracebackType
from typing import Any, cast

import httpx
import structlog

from pynteracta.exceptions import (
    AuthenticationError,
    ConfigurationError,
    InteractaError,
    ServerError,
)
from pynteracta.hooks import ClientHooks
from pynteracta.transport import HttpTransport

__all__ = [
    "DEFAULT_SCOPES",
    "GoogleTokens",
    "LoginHints",
    "LoopbackReceiver",
    "OAuthClient",
    "Pkce",
    "build_auth_url",
    "exchange_code",
    "fetch_email",
    "google_transport",
    "loopback_redirect_uri",
    "new_pkce",
    "read_client_file",
    "read_redirect_url",
    "refresh_access_token",
    "revoke",
]

_log = structlog.get_logger("pynteracta.google_oauth")

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
# Base del transport dedicato agli endpoint di Google: request_external usa URL assoluti.
GOOGLE_OAUTH_BASE = "https://oauth2.googleapis.com"
SCOPE = "email"
DEFAULT_SCOPES: tuple[str, ...] = (SCOPE,)
"""Gli scope chiesti al consenso quando chi chiama non li indica: il solo ``email``."""

_LOOPBACK = "127.0.0.1"
# Porte dinamiche (IANA): da qui si sceglie quella di un ritorno senza ascolto.
_DYNAMIC_PORT_MIN = 49152
_PORT_END = 65536
_PAGE_OK = "Sign-in complete. You can close this window.\n"
_PAGE_FAILED = "Sign-in failed. Return to the terminal for details.\n"
_SAFE_ERROR = re.compile(r"[a-z_]{1,64}")


@dataclass(frozen=True)
class Pkce:
    """Verificatore e challenge PKCE (S256) più il parametro ``state`` di un login."""

    verifier: str = field(repr=False)
    challenge: str
    state: str = field(repr=False)


def new_pkce() -> Pkce:
    """Valori nuovi a ogni login: verificatore di 86 caratteri e ``state`` casuale."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return Pkce(verifier=verifier, challenge=challenge, state=secrets.token_urlsafe(32))


def _check_scopes(scopes: Sequence[str]) -> tuple[str, ...]:
    """Gli scope da chiedere, così come sono indicati, o un errore di configurazione.

    Una stringa nuda è rifiutata: è una sequenza di caratteri, e accettarla chiederebbe a Google
    uno scope per lettera. Il messaggio non riporta mai il valore ricevuto.
    """
    if isinstance(scopes, str):
        raise ConfigurationError("Invalid OAuth scope.")
    checked = tuple(scopes)
    if not checked:
        raise ConfigurationError("No OAuth scope requested.")
    for scope in checked:
        if not isinstance(scope, str) or not scope or any(ch.isspace() for ch in scope):
            raise ConfigurationError("Invalid OAuth scope.")
    return checked


def build_auth_url(
    *,
    client_id: str,
    redirect_uri: str,
    challenge: str,
    state: str,
    scopes: Sequence[str] = DEFAULT_SCOPES,
) -> str:
    """L'indirizzo di consenso: PKCE ``S256``, refresh token chiesto, scope di chi chiama.

    Il consenso chiede esattamente ``scopes``, nell'ordine dato, e nessun altro; senza
    indicazione il solo ``email``. ``access_type=offline`` e ``prompt=consent`` fanno
    restituire il refresh token anche quando il consenso è già stato dato.

    Raises:
        ConfigurationError: elenco vuoto, scope vuoto o con spazi, stringa al posto
            dell'elenco.
    """
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(_check_scopes(scopes)),
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state,
        "access_type": "offline",
        "prompt": "consent",
    }
    return f"{AUTH_URL}?{urllib.parse.urlencode(params)}"


@dataclass
class _Outcome:
    code: str | None = None
    error: str | None = None
    state_ok: bool = False


def _outcome_from_query(query: str, expected_state: str) -> _Outcome | None:
    """L'esito del ritorno letto dalla query, o ``None`` se non ha né ``code`` né ``error``.

    È l'unico punto che confronta lo ``state``: lo usano l'ascolto su loopback e la lettura
    dell'indirizzo incollato. Il confronto è a tempo costante e lavora sui byte, così uno
    ``state`` con caratteri non ASCII è soltanto diverso. Uno ``state`` atteso vuoto non
    corrisponde mai: altrimenti un ritorno senza ``state`` passerebbe il controllo.
    """
    params = urllib.parse.parse_qs(query)
    code = params.get("code", [None])[0]
    error = params.get("error", [None])[0]
    if code is None and error is None:
        return None
    state = params.get("state", [""])[0] or ""
    state_ok = bool(expected_state.strip()) and secrets.compare_digest(
        state.encode("utf-8", "replace"), expected_state.encode("utf-8", "replace")
    )
    return _Outcome(code=code, error=error, state_ok=state_ok)


def _code_from_outcome(outcome: _Outcome) -> str:
    """Il codice di autorizzazione, se l'esito è buono.

    Raises:
        AuthenticationError: errore restituito da Google (per esempio ``access_denied``) o
            ``state`` diverso da quello del login. Il messaggio non riporta ``state`` né
            codice; il nome dell'errore solo se ha la forma di un codice OAuth.
    """
    if outcome.error is not None:
        error = outcome.error if _SAFE_ERROR.fullmatch(outcome.error) else "unknown_error"
        raise AuthenticationError(f"Google sign-in failed: {error}.")
    if not outcome.state_ok:
        raise AuthenticationError("Sign-in response does not match this login (state mismatch).")
    assert outcome.code is not None  # senza errore c'è un codice: lo garantisce _outcome_from_query
    return outcome.code


class _Server(HTTPServer):
    """``HTTPServer`` su loopback che non risolve il nome dell'host (``getfqdn`` è lento)."""

    expected_state: str = ""
    outcome: _Outcome | None = None

    def server_bind(self) -> None:
        socketserver.TCPServer.server_bind(self)
        self.server_name = _LOOPBACK
        self.server_port = self.server_address[1]


class _Handler(BaseHTTPRequestHandler):
    @property
    def _receiver(self) -> _Server:
        """Il server che ha accettato la connessione, con il suo tipo.

        ``BaseHTTPRequestHandler`` dichiara ``server`` come ``BaseServer``; ridefinirlo nella
        sottoclasse con un tipo più stretto sarebbe un override non sicuro. Il listener crea
        sempre l'handler da un ``_Server``: il cast lo dice al verificatore.
        """
        return cast(_Server, self.server)

    def do_GET(self) -> None:
        query = urllib.parse.urlsplit(self.path).query
        outcome = _outcome_from_query(query, self._receiver.expected_state)
        if outcome is None:
            # Per esempio /favicon.ico: non è la risposta al redirect e non conta.
            self._reply(404, "Not found.\n")
            return
        self._receiver.outcome = outcome
        ok = outcome.code is not None and outcome.error is None and outcome.state_ok
        self._reply(200, _PAGE_OK if ok else _PAGE_FAILED)

    def _reply(self, status: int, text: str) -> None:
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        # La riga di richiesta contiene il codice di autorizzazione: non si registra nulla.
        return


@dataclass(frozen=True)
class GoogleTokens:
    """Risposta del token endpoint; i due token non compaiono in ``repr``.

    ``scope`` sono gli scope concessi così come li scrive Google (per ``email`` l'indirizzo
    esteso), ``expires_in`` la durata dell'access token in secondi: ``None`` quando Google non
    li manda.
    """

    access_token: str = field(repr=False)
    refresh_token: str | None = field(default=None, repr=False)
    scope: str | None = None
    expires_in: int | None = None


@dataclass(frozen=True)
class LoginHints:
    """Suggerimenti di chi chiama, aggiunti ai messaggi d'errore del login.

    Ogni suggerimento è una frase completa, con il punto finale: il messaggio è il problema,
    due punti e il suggerimento. Senza suggerimento il messaggio dice solo il problema e non
    cita alcun comando né alcun pacchetto.

    Attributes:
        login: come rifare il login (sessione assente o rifiutata, ``invalid_grant``).
        replace_secret: come sostituire il client secret (``invalid_client``).
        install_keyring: cosa installare quando ``keyring`` manca.
        no_keychain: cosa usare quando il sistema non ha un portachiavi accettato.
    """

    login: str | None = None
    replace_secret: str | None = None
    install_keyring: str | None = None
    no_keychain: str | None = None


_INVALID_GRANT = "Google rejected the saved session (invalid_grant)"
_INVALID_CLIENT = "Google rejected the OAuth client (invalid_client)"
_HTTP_5XX = 500


def google_transport(
    *,
    timeout: float = 30.0,
    hooks: ClientHooks | None = None,
    audit: bool = False,
    audit_bodies: bool = False,
    user_agent: str | None = None,
) -> HttpTransport:
    """Il trasporto HTTP da passare alle funzioni che parlano con Google.

    Per chi chiama è un oggetto da passare e da chiudere (``with`` o ``close()``): gli altri
    suoi metodi non sono interfaccia pubblica. Qualunque scelta si faccia qui, le chiamate a
    token endpoint, userinfo e revoca arrivano a log, audit log e hook con metodo, URL e stato
    e mai con i corpi, e non portano mai un token Interacta.

    Args:
        timeout: tempo massimo di una richiesta, in secondi.
        hooks: hook di chi chiama (richiesta, risposta, errore).
        audit: registra le chiamate nell'audit log; spento se non chiesto.
        audit_bodies: con l'audit, i corpi delle chiamate a Interacta; per Google non vale.
        user_agent: ``User-Agent`` delle richieste; quello di ``pynteracta`` se non indicato.
    """
    return HttpTransport(
        GOOGLE_OAUTH_BASE,
        hooks=hooks,
        timeout=timeout,
        user_agent=user_agent,
        audit=audit,
        audit_bodies=audit_bodies,
    )


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _with_hint(problem: str, hint: str | None) -> str:
    """Il problema seguito dal suggerimento di chi chiama, o dal solo punto."""
    return f"{problem}: {hint}" if hint else f"{problem}."


def _raise_for_google_error(
    transport: HttpTransport,
    response: httpx.Response,
    url: str,
    hints: LoginHints | None = None,
) -> Any:
    """Restituisce il corpo JSON di una risposta riuscita, altrimenti solleva l'errore mappato.

    L'eccezione porta in ``response_body`` solo ``error`` ed ``error_description``, mai il corpo
    intero, e passa da ``hooks.on_error``. Il log ``google.token_error`` ha il solo codice.
    ``invalid_grant`` e ``invalid_client`` portano il suggerimento di chi chiama, se c'è.
    """
    hints = hints or LoginHints()
    body = _json_or_none(response)
    common: dict[str, Any] = {
        "status_code": response.status_code,
        "request_method": response.request.method,
        "request_url": url,
    }
    err: InteractaError
    if response.is_success and isinstance(body, dict):
        return body
    if response.status_code >= _HTTP_5XX:
        err = ServerError(f"Google server error {response.status_code}", **common)
    elif isinstance(body, dict) and isinstance(body.get("error"), str):
        raw = body["error"]
        code = raw if _SAFE_ERROR.fullmatch(raw) else "unknown_error"
        description = body.get("error_description")
        common["response_body"] = {
            "error": code,
            "error_description": description if isinstance(description, str) else None,
        }
        _log.warning("google.token_error", error=code)
        if code == "invalid_grant":
            err = AuthenticationError(_with_hint(_INVALID_GRANT, hints.login), **common)
        elif code == "invalid_client":
            message = _with_hint(_INVALID_CLIENT, hints.replace_secret)
            err = AuthenticationError(message, **common)
        else:
            err = AuthenticationError(f"Google OAuth error: {code}.", **common)
    else:
        err = AuthenticationError(
            f"Unexpected response from Google (HTTP {response.status_code}).", **common
        )
    transport.notify_error(err)
    raise err


def _tokens(transport: HttpTransport, body: dict[str, Any], url: str) -> GoogleTokens:
    access = body.get("access_token")
    refresh = body.get("refresh_token")
    if not isinstance(access, str) or not access:
        err = AuthenticationError("Google token response has no access token.", request_url=url)
        transport.notify_error(err)
        raise err
    scope = body.get("scope")
    expires_in = body.get("expires_in")
    lifetime = isinstance(expires_in, int) and not isinstance(expires_in, bool) and expires_in > 0
    return GoogleTokens(
        access_token=access,
        refresh_token=refresh if isinstance(refresh, str) else None,
        scope=scope if isinstance(scope, str) and scope else None,
        expires_in=expires_in if lifetime else None,
    )


def exchange_code(  # noqa: PLR0913
    transport: HttpTransport,
    *,
    code: str,
    verifier: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    hints: LoginHints | None = None,
) -> GoogleTokens:
    """Scambia il codice di autorizzazione con access e refresh token (una richiesta).

    Il risultato riporta anche gli scope concessi e la durata dell'access token, quando Google
    li manda.

    Raises:
        AuthenticationError: errore OAuth di Google (``invalid_client`` porta il suggerimento
            ``hints.replace_secret``) o risposta senza refresh token.
        ServerError: risposta ``5xx``. TransportError: timeout o rete.
    """
    form = {
        "grant_type": "authorization_code",
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "code_verifier": verifier,
    }
    response = transport.request_external("POST", TOKEN_URL, form=form)
    body = _raise_for_google_error(transport, response, TOKEN_URL, hints)
    tokens = _tokens(transport, body, TOKEN_URL)
    if tokens.refresh_token is None:
        err = AuthenticationError(
            "Google did not return a refresh token: sign in again.", request_url=TOKEN_URL
        )
        transport.notify_error(err)
        raise err
    return tokens


def refresh_access_token(
    transport: HttpTransport,
    *,
    refresh_token: str,
    client_id: str,
    client_secret: str,
    hints: LoginHints | None = None,
) -> GoogleTokens:
    """Un access token nuovo dal refresh token (una richiesta, nessun nuovo tentativo).

    ``refresh_token`` del risultato è valorizzato solo se Google ne restituisce uno nuovo;
    scope concessi e durata ci sono quando Google li manda.

    Raises:
        AuthenticationError: errore OAuth di Google (``invalid_grant`` porta il suggerimento
            ``hints.login``, ``invalid_client`` quello ``hints.replace_secret``).
        ServerError: risposta ``5xx``. TransportError: timeout o rete.
    """
    form = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client_id,
        "client_secret": client_secret,
    }
    response = transport.request_external("POST", TOKEN_URL, form=form)
    body = _raise_for_google_error(transport, response, TOKEN_URL, hints)
    return _tokens(transport, body, TOKEN_URL)


def fetch_email(transport: HttpTransport, access_token: str) -> str | None:
    """L'email dell'account dall'endpoint userinfo, o ``None`` se Google non la restituisce.

    L'email serve solo a ``auth status``: una risposta d'errore o senza email non fa fallire il
    login. Timeout ed errori di rete restano :class:`TransportError`.
    """
    response = transport.request_external("GET", USERINFO_URL, bearer_token=access_token)
    body = _json_or_none(response) if response.is_success else None
    if not isinstance(body, dict):
        _log.info("google.userinfo_unavailable", status=response.status_code)
        return None
    email = body.get("email")
    return email if isinstance(email, str) and email else None


def revoke(transport: HttpTransport, token: str, *, hints: LoginHints | None = None) -> None:
    """Revoca il refresh token presso Google (una richiesta).

    Un token già non valido (``invalid_token``) conta come revocato. La revoca vale per il
    consenso dato al client OAuth: fa decadere anche le altre sessioni dello stesso account
    con quel client.
    """
    response = transport.request_external("POST", REVOKE_URL, form={"token": token})
    if response.is_success:
        return
    body = _json_or_none(response)
    if (
        response.status_code < _HTTP_5XX
        and isinstance(body, dict)
        and body.get("error") == "invalid_token"
    ):
        return
    _raise_for_google_error(transport, response, REVOKE_URL, hints)


class LoopbackReceiver:
    """Listener del redirect OAuth su ``127.0.0.1``, porta scelta dal sistema.

    Accetta una sola risposta al redirect: dopo la prima chiude il socket. Le richieste senza
    ``code`` né ``error`` ricevono ``404`` e non contano. Va chiuso in ogni caso, anche su
    ``KeyboardInterrupt``: si usa come context manager o con :meth:`close` in un ``finally``.
    """

    def __init__(self) -> None:
        self._server = _Server((_LOOPBACK, 0), _Handler)
        self._closed = False

    @property
    def address(self) -> tuple[str, int]:
        host, port = self._server.server_address[:2]
        return str(host), int(port)

    @property
    def redirect_uri(self) -> str:
        return f"http://{_LOOPBACK}:{self.address[1]}"

    def wait(self, state: str, timeout: float) -> str:
        """Attende la risposta al redirect e restituisce il codice di autorizzazione.

        Raises:
            AuthenticationError: ``state`` diverso da quello inviato, errore restituito da
                Google (per esempio ``access_denied``), nessuna risposta entro ``timeout``.
        """
        self._server.expected_state = state
        deadline = time.monotonic() + timeout
        try:
            while self._server.outcome is None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    msg = f"No sign-in response within {timeout:g} seconds."
                    raise AuthenticationError(msg)
                self._server.timeout = remaining
                self._server.handle_request()
        finally:
            self.close()
        return _code_from_outcome(self._server.outcome)

    def close(self) -> None:
        """Chiude il socket; chiamarlo più volte non è un errore."""
        if not self._closed:
            self._closed = True
            self._server.server_close()

    def __enter__(self) -> LoopbackReceiver:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


def loopback_redirect_uri(port: int | None = None) -> str:
    """Un indirizzo di ritorno su loopback su cui nessuno ascolta (login senza browser).

    Serve quando la persona dà il consenso dal browser di un'altra macchina e poi incolla
    l'indirizzo a cui Google l'ha rimandata. Senza ``port`` la porta è casuale tra 49152 e
    65535: è improbabile che sia in uso, e l'indirizzo di un altro login non coincide.

    Raises:
        ConfigurationError: ``port`` non è un intero tra 1 e 65535.
    """
    if port is None:
        port = _DYNAMIC_PORT_MIN + secrets.randbelow(_PORT_END - _DYNAMIC_PORT_MIN)
    # ``bool`` è sottoclasse di ``int``: ``True`` non è una porta.
    elif isinstance(port, bool) or not isinstance(port, int) or not 0 < port < _PORT_END:
        raise ConfigurationError(f"Invalid loopback port: an integer from 1 to {_PORT_END - 1}.")
    return f"http://{_LOOPBACK}:{port}"


_NOT_REDIRECT = "The pasted address is not the sign-in redirect address."
_NO_CODE = "The pasted address has no authorization code."


def _pasted_outcome(url: str, redirect_uri: str, state: str) -> _Outcome | str:
    """L'esito contenuto nell'indirizzo incollato, oppure il motivo del rifiuto.

    Il motivo non riporta mai l'indirizzo né una sua parte.
    """
    try:
        pasted = urllib.parse.urlsplit(url.strip())
        expected = urllib.parse.urlsplit(redirect_uri)
    except ValueError:
        return _NOT_REDIRECT
    same_origin = (pasted.scheme.lower(), pasted.netloc.lower()) == (
        expected.scheme.lower(),
        expected.netloc.lower(),
    )
    if not same_origin or pasted.path.rstrip("/") != expected.path.rstrip("/"):
        return _NOT_REDIRECT
    return _outcome_from_query(pasted.query, state) or _NO_CODE


def read_redirect_url(url: str, *, redirect_uri: str, state: str) -> str:
    """Legge l'indirizzo di ritorno incollato dalla persona e restituisce il codice.

    Fa gli stessi controlli dell'ascolto su loopback, senza alcuna richiesta di rete:
    l'indirizzo deve essere quello di ritorno atteso (schema, host, porta e percorso di
    ``redirect_uri``), lo ``state`` quello del login, senza errori riportati da Google e con
    il codice. Spazi e a capo intorno all'indirizzo sono ignorati.

    L'indirizzo contiene codice e ``state``: non è registrato, e non compare nel messaggio
    d'errore né nella catena delle eccezioni.

    Raises:
        AuthenticationError: l'indirizzo non supera i controlli; il messaggio dice il motivo.
    """
    # Gli errori si sollevano fuori dai blocchi ``except``: così né ``__cause__`` né
    # ``__context__`` portano con sé l'indirizzo o l'eccezione del parser.
    outcome = _pasted_outcome(url, redirect_uri, state)
    if isinstance(outcome, str):
        raise AuthenticationError(outcome)
    return _code_from_outcome(outcome)


@dataclass(frozen=True)
class OAuthClient:
    """Id e secret di un client OAuth "Desktop app"; il secret resta fuori dal ``repr``."""

    client_id: str
    client_secret: str = field(repr=False)


_FILE_NOT_JSON = "The OAuth client file is not valid JSON."
_FILE_NOT_DESKTOP = (
    'The OAuth client file is not for a "Desktop app" client: create one of that type in the '
    "Google Cloud console."
)


def _parse_client_file(raw: bytes) -> OAuthClient | str:
    """Il client contenuto nel file, oppure il messaggio d'errore (mai con il contenuto)."""
    try:
        data = json.loads(raw)
    except ValueError:
        return _FILE_NOT_JSON
    installed = data.get("installed") if isinstance(data, dict) else None
    if not isinstance(installed, dict):
        return _FILE_NOT_DESKTOP
    client_id = installed.get("client_id")
    if not isinstance(client_id, str) or not client_id.strip():
        return "The OAuth client file has no client_id."
    client_secret = installed.get("client_secret")
    if not isinstance(client_secret, str) or not client_secret.strip():
        return "The OAuth client file has no client_secret."
    return OAuthClient(client_id=client_id.strip(), client_secret=client_secret.strip())


def read_client_file(path: str | os.PathLike[str]) -> OAuthClient:
    """Legge id e secret dal JSON del client scaricato dalla console Google.

    Accetta solo i client "Desktop app" (sezione ``installed``). Il file non è modificato e il
    suo contenuto non compare mai nei messaggi d'errore né nella catena delle eccezioni.

    Raises:
        ConfigurationError: file illeggibile, non JSON, non di un client "Desktop app", senza
            ``client_id`` o senza ``client_secret``.
    """
    # Gli errori si sollevano fuori dai blocchi ``except``: così né ``__cause__`` né
    # ``__context__`` portano con sé il documento letto o l'eccezione del parser.
    error: str | None = None
    raw = b""
    try:
        raw = Path(path).read_bytes()
    except OSError as exc:
        error = f"Cannot read the OAuth client file: {type(exc).__name__}."
    if error is None:
        parsed = _parse_client_file(raw)
        if isinstance(parsed, OAuthClient):
            return parsed
        error = parsed
    raise ConfigurationError(error)
