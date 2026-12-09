# SPDX-License-Identifier: Apache-2.0
"""Login Google riusabile da altri pacchetti: flusso generico e sessione salvata (spec 19).

Per chi sviluppa un pacchetto che dipende da ``pynteracta[google]`` e deve autenticare una
persona presso un servizio Google diverso da Interacta. Il flusso generico (consenso, ritorno,
scambio del codice, email dell'account) non salva nulla e non conosce Interacta: salvare la
sessione è un passo distinto, che chi chiama fa dopo la propria convalida, nel portachiavi di
sistema, con un nome di servizio e di voce propri.

Nessuna funzione di questo modulo scrive sullo standard output o legge lo standard input, e
nessun log contiene token, segreti o l'email dell'account.
"""

from __future__ import annotations

import webbrowser
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import structlog

from pynteracta import google_oauth
from pynteracta.google_oauth import DEFAULT_SCOPES, LoginHints, Pkce
from pynteracta.transport import HttpTransport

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
        port: porta dell'indirizzo di ritorno; casuale se non indicata.

    Raises:
        ConfigurationError: scope non validi.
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
