# SPDX-License-Identifier: Apache-2.0
"""Login Google riusabile da altri pacchetti: flusso generico e sessione salvata (spec 19).

Per chi sviluppa un pacchetto che dipende da ``pynteracta[google]`` e deve autenticare una
persona presso un servizio Google diverso da Interacta. Il flusso generico (consenso, ritorno,
scambio del codice, email dell'account) non salva nulla e non conosce Interacta: salvare la
sessione è un passo distinto, che chi chiama fa dopo la propria convalida, nel portachiavi di
sistema, con un nome di servizio e di voce propri.

Nessuna funzione di questo modulo scrive sullo standard output o legge lo standard input, e
nessun log contiene token, segreti o l'email dell'account.

I nomi in ``__all__`` sono interfaccia pubblica: una modifica incompatibile passa da una spec
e da una nota di rottura nel changelog.
"""

from __future__ import annotations

import json
import webbrowser
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import structlog

from pynteracta import google_oauth, keychain
from pynteracta.exceptions import AuthenticationError, ConfigurationError
from pynteracta.google_oauth import DEFAULT_SCOPES, GoogleTokens, LoginHints, Pkce
from pynteracta.keychain import Keychain
from pynteracta.transport import HttpTransport

__all__ = [
    "KEYCHAIN_AVAILABLE",
    "GoogleSession",
    "GoogleSignIn",
    "ManualSignIn",
    "SessionStatus",
    "begin_manual_sign_in",
    "complete_sign_in",
    "delete_client_secret",
    "delete_session",
    "read_client_secret",
    "read_session",
    "renew_session",
    "revoke_session",
    "save_client_secret",
    "save_session",
    "session_status",
    "sign_in",
]

_log = structlog.get_logger("pynteracta.google_session")


@dataclass(frozen=True)
class GoogleSignIn:
    """Esito di un login Google; token ed email non compaiono in ``repr``.

    Attributes:
        access_token: access token Google, valido per ``expires_in`` secondi.
        refresh_token: refresh token, da custodire: nel portachiavi con
            :func:`save_session`, o altrove con regole proprie di chi chiama.
        email: email dell'account, o ``None`` se gli scope chiesti non consentono di leggerla.
        scope: scope concessi, così come li scrive Google; ``None`` se Google non li manda.
            Se bastano lo decide chi chiama.
        expires_in: durata dell'access token in secondi; ``None`` se Google non la manda.
    """

    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    email: str | None = field(repr=False)
    scope: str | None = None
    expires_in: int | None = None


@dataclass(frozen=True)
class ManualSignIn:
    """Un login senza browser sulla stessa macchina, appena avviato.

    Attributes:
        auth_url: indirizzo di consenso da mostrare alla persona, che lo apre nel browser di
            un'altra macchina. Contiene lo ``state``, quindi resta fuori dal ``repr``.
        redirect_uri: indirizzo di ritorno su loopback, su cui nessuno ascolta; serve a
            :func:`pynteracta.google_oauth.read_redirect_url` e a :func:`complete_sign_in`.
        pkce: verificatore, challenge e ``state`` di questo login.
    """

    auth_url: str = field(repr=False)
    redirect_uri: str
    pkce: Pkce


def _open_auth_url(
    url: str, *, open_browser: bool, on_auth_url: Callable[[str], Any] | None
) -> None:
    opened = False
    if open_browser:
        try:
            opened = bool(webbrowser.open(url))
        except Exception:
            opened = False
    if not opened and on_auth_url is not None:
        on_auth_url(url)


def complete_sign_in(  # noqa: PLR0913
    transport: HttpTransport,
    *,
    code: str,
    verifier: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    hints: LoginHints | None = None,
) -> GoogleSignIn:
    """Scambia il codice di autorizzazione e legge l'email dell'account.

    È l'ultimo passo del login, uguale con e senza browser: una richiesta al token endpoint e
    una a userinfo, nessun nuovo tentativo. Non salva nulla.

    Raises:
        AuthenticationError: client rifiutato da Google, risposta senza refresh token.
        TransportError: timeout o errore di rete.
    """
    tokens = google_oauth.exchange_code(
        transport,
        code=code,
        verifier=verifier,
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        hints=hints,
    )
    assert tokens.refresh_token is not None  # garantito da exchange_code
    email = google_oauth.fetch_email(transport, tokens.access_token)
    return GoogleSignIn(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        email=email,
        scope=tokens.scope,
        expires_in=tokens.expires_in,
    )


def sign_in(  # noqa: PLR0913
    transport: HttpTransport,
    *,
    client_id: str,
    client_secret: str,
    scopes: Sequence[str] = DEFAULT_SCOPES,
    open_browser: bool = True,
    timeout: float = 300.0,
    on_auth_url: Callable[[str], Any] | None = None,
    hints: LoginHints | None = None,
) -> GoogleSignIn:
    """Login Google dal browser: consenso, ritorno su loopback, scambio, email dell'account.

    Il consenso chiede esattamente ``scopes``. L'indirizzo di consenso è aperto nel browser;
    se il browser non si apre, o con ``open_browser=False``, è passato a ``on_auth_url``.
    Il flusso non salva nulla: non apre il portachiavi, non legge né scrive ``config.toml``,
    non chiama Interacta. Chi chiama convalida l'account presso il proprio servizio e poi, se
    vuole, salva con :func:`save_session`.

    Args:
        transport: da :func:`pynteracta.google_oauth.google_transport`.
        client_id: id del client OAuth "Desktop app" dell'ente.
        client_secret: il suo client secret.
        scopes: scope da chiedere; il solo ``email`` se non indicati.
        open_browser: ``False`` per non aprire il browser.
        timeout: secondi di attesa del ritorno dal consenso.
        on_auth_url: riceve l'indirizzo di consenso quando il browser non si apre.
        hints: suggerimenti da aggiungere ai messaggi d'errore.

    Raises:
        ConfigurationError: scope non validi; prima di browser, ascolto e rete.
        AuthenticationError: consenso negato, ``state`` diverso, nessuna risposta entro
            ``timeout``, risposta senza refresh token, client rifiutato.
        TransportError: timeout o errore di rete verso Google.
    """
    checked = google_oauth._check_scopes(scopes)
    pkce = google_oauth.new_pkce()
    with google_oauth.LoopbackReceiver() as receiver:
        url = google_oauth.build_auth_url(
            client_id=client_id,
            redirect_uri=receiver.redirect_uri,
            challenge=pkce.challenge,
            state=pkce.state,
            scopes=checked,
        )
        _open_auth_url(url, open_browser=open_browser, on_auth_url=on_auth_url)
        code = receiver.wait(pkce.state, timeout)
        redirect_uri = receiver.redirect_uri
    return complete_sign_in(
        transport,
        code=code,
        verifier=pkce.verifier,
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        hints=hints,
    )


def begin_manual_sign_in(
    *, client_id: str, scopes: Sequence[str] = DEFAULT_SCOPES, port: int | None = None
) -> ManualSignIn:
    """Avvia un login senza browser sulla stessa macchina (per esempio su un server).

    Non apre socket e non fa richieste. Chi chiama mostra ``auth_url`` alla persona, che lo
    apre nel browser di un'altra macchina e dà il consenso: il browser non riesce a caricare
    la pagina di ritorno, ma la barra degli indirizzi contiene l'indirizzo a cui Google l'ha
    rimandata. La persona lo copia; chi chiama ne ricava il codice con
    :func:`pynteracta.google_oauth.read_redirect_url` e chiude con :func:`complete_sign_in`.

    Args:
        client_id: id del client OAuth "Desktop app" dell'ente.
        scopes: scope da chiedere; il solo ``email`` se non indicati.
        port: porta dell'indirizzo di ritorno, tra 1 e 65535; casuale se non indicata.

    Raises:
        ConfigurationError: scope non validi o porta fuori intervallo.
    """
    checked = google_oauth._check_scopes(scopes)
    pkce = google_oauth.new_pkce()
    redirect_uri = google_oauth.loopback_redirect_uri(port)
    auth_url = google_oauth.build_auth_url(
        client_id=client_id,
        redirect_uri=redirect_uri,
        challenge=pkce.challenge,
        state=pkce.state,
        scopes=checked,
    )
    return ManualSignIn(auth_url=auth_url, redirect_uri=redirect_uri, pkce=pkce)


# ---------------------------------------------------------------------------
# Sessione e client secret nel portachiavi di chi chiama
# ---------------------------------------------------------------------------

KEYCHAIN_AVAILABLE = "available"
"""Il valore di ``SessionStatus.keychain`` quando il portachiavi è leggibile."""
_NO_SESSION = "No saved Google session"


@dataclass(frozen=True)
class GoogleSession:
    """Una sessione salvata nel portachiavi; refresh token ed email non compaiono in ``repr``.

    Attributes:
        refresh_token: il refresh token Google.
        email: email dell'account, o ``None`` se sconosciuta.
        login_at: data e ora del login, ISO 8601 in UTC.
    """

    refresh_token: str = field(repr=False)
    email: str | None = field(repr=False)
    login_at: str


@dataclass(frozen=True)
class SessionStatus:
    """Stato di una voce di sessione, letto senza rete e senza segreti.

    Attributes:
        keychain: :data:`KEYCHAIN_AVAILABLE`, oppure il motivo per cui il portachiavi non è
            leggibile; in quel caso gli altri campi sono ``None``.
        session: se la sessione c'è.
        account: email dell'account (fuori dal ``repr``); ``None`` se sconosciuta.
        login_at: data e ora del login.
    """

    keychain: str
    session: bool | None
    account: str | None = field(repr=False)
    login_at: str | None


def _dump(session: GoogleSession) -> str:
    """Il contenuto della voce: non è interfaccia pubblica, si usa solo da qui."""
    return json.dumps(
        {
            "refresh_token": session.refresh_token,
            "email": session.email,
            "login_at": session.login_at,
        }
    )


def save_session(kc: Keychain, entry: str, signed_in: GoogleSignIn) -> GoogleSession:
    """Salva nel portachiavi la sessione di un login riuscito, al posto di quella presente.

    È un passo distinto dal login: chi chiama lo fa dopo aver convalidato l'account presso il
    proprio servizio. Il nome della voce compare nei log: non deve contenere dati personali.

    Args:
        kc: da :func:`pynteracta.keychain.open_service_keychain`, con il servizio di chi chiama.
        entry: nome della voce della sessione, scelto da chi chiama.
        signed_in: l'esito di :func:`sign_in` o di :func:`complete_sign_in`.

    Raises:
        ConfigurationError: nome della voce vuoto, errore del portachiavi.
    """
    session = GoogleSession(
        refresh_token=signed_in.refresh_token,
        email=signed_in.email,
        login_at=datetime.now(tz=UTC).isoformat(timespec="seconds"),
    )
    kc.set(entry, _dump(session))
    return session


def read_session(kc: Keychain, entry: str) -> GoogleSession | None:
    """La sessione salvata, o ``None`` se la voce manca o non è leggibile."""
    raw = kc.get(entry)
    if raw is None:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("refresh_token"), str):
        return None
    email = data.get("email")
    login_at = data.get("login_at")
    return GoogleSession(
        refresh_token=data["refresh_token"],
        email=email if isinstance(email, str) else None,
        login_at=login_at if isinstance(login_at, str) else "",
    )


def session_status(service: str, entry: str, *, hints: LoginHints | None = None) -> SessionStatus:
    """Lo stato di una voce di sessione, senza richieste di rete.

    Apre da sé il portachiavi del servizio: se non è leggibile (``keyring`` non installato,
    nessun portachiavi accettato) non solleva, e riporta il motivo in ``keychain`` con i
    suggerimenti ``hints.install_keyring`` e ``hints.no_keychain``.

    Raises:
        ConfigurationError: nome del servizio o della voce vuoto.
    """
    keychain._check_service(service)
    keychain._check_entry(entry)
    hints = hints or LoginHints()
    try:
        kc = keychain.open_service_keychain(
            service, install_hint=hints.install_keyring, unavailable_hint=hints.no_keychain
        )
        session = read_session(kc, entry)
    except ConfigurationError as exc:
        return SessionStatus(keychain=str(exc), session=None, account=None, login_at=None)
    if session is None:
        return SessionStatus(
            keychain=KEYCHAIN_AVAILABLE, session=False, account=None, login_at=None
        )
    return SessionStatus(
        keychain=KEYCHAIN_AVAILABLE,
        session=True,
        account=session.email,
        login_at=session.login_at or None,
    )


def renew_session(
    transport: HttpTransport,
    kc: Keychain,
    entry: str,
    *,
    client_id: str,
    hints: LoginHints | None = None,
) -> GoogleTokens:
    """Un access token nuovo dalla sessione salvata (una richiesta, nessun nuovo tentativo).

    Il client secret è quello salvato con :func:`save_client_secret` nello stesso servizio.
    Se Google restituisce un refresh token nuovo la voce è aggiornata, con email e data del
    login invariate. Una sessione rifiutata da Google resta nel portachiavi finché non è
    sostituita o eliminata. Il nome della voce compare nei log (``google.token_refreshed``):
    non deve contenere dati personali.

    Returns:
        L'access token, con gli scope concessi e la durata quando Google li manda.

    Raises:
        AuthenticationError: sessione o client secret assenti (nessuna richiesta), sessione
            rifiutata (``invalid_grant``), client rifiutato (``invalid_client``).
        TransportError: timeout o errore di rete.
    """
    session = read_session(kc, entry)
    secret = read_client_secret(kc, client_id)
    if session is None or secret is None:
        login_hint = hints.login if hints is not None else None
        raise AuthenticationError(google_oauth._with_hint(_NO_SESSION, login_hint))
    tokens = google_oauth.refresh_access_token(
        transport,
        refresh_token=session.refresh_token,
        client_id=client_id,
        client_secret=secret,
        hints=hints,
    )
    if tokens.refresh_token is not None and tokens.refresh_token != session.refresh_token:
        updated = GoogleSession(
            refresh_token=tokens.refresh_token, email=session.email, login_at=session.login_at
        )
        kc.set(entry, _dump(updated))
    _log.info("google.token_refreshed", session=entry)
    return tokens


def delete_session(kc: Keychain, entry: str) -> bool:
    """Elimina la voce della sessione, senza rete; ``True`` se c'era.

    Toglie quella voce e nessun'altra: il client secret resta. Il nome della voce compare nei
    log (``google.session_removed``): non deve contenere dati personali.
    """
    if kc.get(entry) is None:
        return False
    kc.delete(entry)
    _log.info("google.session_removed", session=entry)
    return True


def revoke_session(
    transport: HttpTransport, kc: Keychain, entry: str, *, hints: LoginHints | None = None
) -> bool:
    """Revoca la sessione presso Google e la elimina comunque dal portachiavi.

    La revoca vale per il consenso dato al client OAuth: fa decadere anche le sessioni dello
    stesso account tenute da altri pacchetti o su altre postazioni con lo stesso client. Chi
    vuole solo togliere la propria sessione usa :func:`delete_session`.

    Returns:
        ``True`` se Google ha revocato; ``False``, senza richieste, se la sessione non c'è
        o il suo contenuto non è leggibile (in quel caso la voce è eliminata lo stesso).

    Raises:
        AuthenticationError, TransportError, ServerError: la revoca è fallita; la voce è
            eliminata lo stesso e l'errore è rilanciato.
    """
    session = read_session(kc, entry)
    if session is None:
        # Nulla da revocare. Una voce dal contenuto illeggibile si elimina comunque.
        delete_session(kc, entry)
        return False
    try:
        google_oauth.revoke(transport, session.refresh_token, hints=hints)
    finally:
        delete_session(kc, entry)
    return True


def save_client_secret(kc: Keychain, client_id: str, secret: str) -> None:
    """Salva il client secret nel servizio di ``kc``, in una voce legata all'id del client.

    Ogni pacchetto tiene il proprio: quello salvato qui non si vede da un altro servizio.
    """
    kc.set(keychain.client_secret_entry(client_id), secret)


def read_client_secret(kc: Keychain, client_id: str) -> str | None:
    """Il client secret salvato per ``client_id`` nel servizio di ``kc``, o ``None``."""
    return kc.get(keychain.client_secret_entry(client_id))


def delete_client_secret(kc: Keychain, client_id: str) -> bool:
    """Elimina il client secret di ``client_id`` dal servizio di ``kc``; ``True`` se c'era."""
    entry = keychain.client_secret_entry(client_id)
    if kc.get(entry) is None:
        return False
    kc.delete(entry)
    return True
