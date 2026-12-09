# SPDX-License-Identifier: Apache-2.0
"""Fake condivisi dai test del login Google (spec 10): portachiavi, browser, risposte di Google.

Nessuno di questi oggetti fa richieste di rete reali né apre un browser: ``MemoryKeychain``
tiene le voci in un dizionario, ``FakeBrowser`` segue il redirect verso il listener su loopback.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import httpx

from pynteracta.keychain import SERVICE, Keychain, client_secret_entry, session_entry
from pynteracta.urls import build_api_base

# Valori finti e riconoscibili (regola "Segreti fuori dal repository").
CLIENT_ID = "000000000000-example.apps.googleusercontent.com"
CLIENT_SECRET = "GOCSPX-example-not-a-secret"
REFRESH_TOKEN = "1//example-refresh-token"
ACCESS_TOKEN = "ya29.example-access-token"
EMAIL = "mario.rossi@example.org"


class _MemoryBackend:
    """Backend di ``keyring`` in memoria, con le tre operazioni che usa :class:`Keychain`."""

    def __init__(self, max_chars: int | None = None) -> None:
        self.store: dict[tuple[str, str], str] = {}
        self.max_chars = max_chars

    def get_password(self, service: str, username: str) -> str | None:
        return self.store.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        if self.max_chars is not None and len(password) > self.max_chars:
            # Come Gestione credenziali di Windows oltre 2560 byte (1280 caratteri UTF-16).
            raise OSError(1783, "The stub received bad data")
        self.store[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        from keyring.errors import PasswordDeleteError  # noqa: PLC0415

        if (service, username) not in self.store:
            raise PasswordDeleteError("not found")
        del self.store[(service, username)]


class MemoryKeychain(Keychain):
    """Un :class:`Keychain` vero su un backend in memoria: passa dalla stessa mappatura errori."""

    def __init__(
        self,
        max_chars: int | None = None,
        *,
        service: str = SERVICE,
        backend: _MemoryBackend | None = None,
    ) -> None:
        """``max_chars``: limite di caratteri per voce, oltre il quale la scrittura fallisce."""
        self._memory = backend if backend is not None else _MemoryBackend(max_chars)
        super().__init__(self._memory, service)

    def for_service(self, service: str) -> MemoryKeychain:
        """Il portachiavi di un altro servizio sullo stesso backend in memoria (spec 19)."""
        return MemoryKeychain(service=service, backend=self._memory)

    def entries_of(self, service: str) -> dict[str, str]:
        """Le voci salvate nel servizio ``service``, per nome."""
        return {name: value for (svc, name), value in self._memory.store.items() if svc == service}

    @property
    def entries(self) -> dict[str, str]:
        """Le voci salvate nel servizio di questo portachiavi, per nome."""
        return self.entries_of(self.service)


AUTH_CODE = "4/example-authorization-code"
ID_TOKEN = "eyJexample.id-token.signature"
BASE = "https://api.example.com"
API_BASE = build_api_base(BASE, "/portal", 2)
LOGIN_AT = "2026-11-21T09:00:00+00:00"


def save_session(  # noqa: PLR0913
    kc: MemoryKeychain,
    profile_name: str = "default",
    *,
    refresh_token: str = REFRESH_TOKEN,
    email: str | None = EMAIL,
    api_base: str = API_BASE,
    secret: str | None = CLIENT_SECRET,
) -> str:
    """Scrive nel portachiavi finto una sessione come la scrive ``login()``."""
    entry = session_entry(api_base, profile_name)
    kc.set(
        entry,
        json.dumps({"refresh_token": refresh_token, "email": email, "login_at": LOGIN_AT}),
    )
    if secret is not None:
        kc.set(client_secret_entry(CLIENT_ID), secret)
    return entry


GRANTED_SCOPE = "openid https://www.googleapis.com/auth/userinfo.email"
EXPIRES_IN = 3599


def token_response(
    *,
    access_token: str = ACCESS_TOKEN,
    refresh_token: str | None = REFRESH_TOKEN,
    id_token: str | None = ID_TOKEN,
    scope: object = GRANTED_SCOPE,
    expires_in: object = EXPIRES_IN,
) -> httpx.Response:
    """Risposta ``200`` del token endpoint di Google.

    ``scope`` ed ``expires_in`` a ``None`` tolgono il campo dalla risposta; un valore di un
    altro tipo è mandato così com'è.
    """
    body: dict[str, object] = {"access_token": access_token, "token_type": "Bearer"}
    if expires_in is not None:
        body["expires_in"] = expires_in
    if scope is not None:
        body["scope"] = scope
    if refresh_token is not None:
        body["refresh_token"] = refresh_token
    if id_token is not None:
        body["id_token"] = id_token
    return httpx.Response(200, json=body)


def error_response(error: str, *, status: int = 400, description: str = "") -> httpx.Response:
    """Risposta d'errore OAuth di Google (``invalid_grant``, ``invalid_client``…)."""
    return httpx.Response(status, json={"error": error, "error_description": description})


def userinfo_response(email: str | None = EMAIL) -> httpx.Response:
    """Risposta ``200`` dell'endpoint userinfo."""
    body: dict[str, object] = {"sub": "123456789", "email_verified": True}
    if email is not None:
        body["email"] = email
    return httpx.Response(200, json=body)


def client_file_data(
    *,
    section: str = "installed",
    client_id: str | None = CLIENT_ID,
    client_secret: str | None = CLIENT_SECRET,
    project_id: str = "example-project",
) -> dict[str, object]:
    """Contenuto del JSON del client OAuth come lo fa scaricare la console Google."""
    body: dict[str, object] = {
        "project_id": project_id,
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
        "redirect_uris": ["http://localhost"],
    }
    if client_id is not None:
        body["client_id"] = client_id
    if client_secret is not None:
        body["client_secret"] = client_secret
    return {section: body}


def write_client_file(path: Path, **kwargs: Any) -> Path:
    """Scrive in ``path`` il JSON del client (argomenti di :func:`client_file_data`)."""
    path.write_text(json.dumps(client_file_data(**kwargs)), encoding="utf-8")
    return path


def pasted_redirect(
    redirect_uri: str,
    *,
    code: str | None = AUTH_CODE,
    state: str | None = None,
    error: str | None = None,
) -> str:
    """L'indirizzo a cui Google rimanda il browser, come la persona lo copia dalla barra.

    ``None`` toglie il parametro dall'indirizzo.
    """
    query = {"state": state, "code": code, "error": error, "scope": "email"}
    present = {key: value for key, value in query.items() if value is not None}
    return f"{redirect_uri}/?{urllib.parse.urlencode(present)}"


class FakeBrowser:
    """Al posto di ``webbrowser.open``: segue il redirect verso il listener su loopback.

    Legge ``redirect_uri`` e ``state`` dall'indirizzo di consenso e, in un thread, fa le
    richieste che farebbe il browser dopo il consenso (``urllib``, che ``respx`` non
    intercetta). ``query`` sostituisce i parametri della risposta (per esempio un ``state``
    diverso o ``error=access_denied``); ``before`` sono percorsi richiesti prima del redirect
    (per esempio ``/favicon.ico``) e ``after`` dopo; ``follow=False`` non fa alcuna richiesta
    (timeout); ``opens`` è il valore restituito, come ``webbrowser.open``.
    """

    def __init__(  # noqa: PLR0913
        self,
        *,
        opens: bool = True,
        follow: bool = True,
        query: dict[str, str] | None = None,
        before: tuple[str, ...] = (),
        after: tuple[str, ...] = (),
        code: str = AUTH_CODE,
    ) -> None:
        self.code = code
        self.opens = opens
        self.follow = follow
        self.query = query
        self.before = before
        self.after = after
        self.urls: list[str] = []
        self.pages: list[tuple[int, str]] = []
        self.refused_after: list[bool] = []
        self._thread: threading.Thread | None = None

    def __call__(self, url: str) -> bool:
        self.urls.append(url)
        if self.follow:
            self.start(url)
        return self.opens

    def start(self, url: str) -> None:
        """Segue il redirect di ``url`` (usato anche quando il browser "non si apre")."""
        params = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        query = self.query or {"code": self.code, "state": params["state"]}
        redirect = params["redirect_uri"]
        self._thread = threading.Thread(target=self._visit, args=(redirect, query), daemon=True)
        self._thread.start()

    def _get(self, url: str) -> None:
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                self.pages.append((resp.status, resp.read().decode("utf-8")))
        except urllib.error.HTTPError as exc:
            self.pages.append((exc.code, exc.read().decode("utf-8")))

    def _visit(self, redirect: str, query: dict[str, str]) -> None:
        for path in self.before:
            self._get(f"{redirect}{path}")
        self._get(f"{redirect}/?{urllib.parse.urlencode(query)}")
        for path in self.after:
            try:
                self._get(f"{redirect}{path}")
                self.refused_after.append(False)
            except (urllib.error.URLError, OSError):
                self.refused_after.append(True)

    def join(self) -> None:
        if self._thread is not None:
            self._thread.join(timeout=10)

    @property
    def called(self) -> bool:
        return bool(self.urls)
