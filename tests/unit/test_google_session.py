# SPDX-License-Identifier: Apache-2.0
"""Test del login Google riusabile da altri pacchetti: flusso generico e sessione (spec 19)."""

from __future__ import annotations

import json
import socket
import sys
import urllib.parse
import webbrowser
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from google_fakes import (
    ACCESS_TOKEN,
    API_BASE,
    AUTH_CODE,
    BASE,
    CLIENT_ID,
    CLIENT_SECRET,
    EMAIL,
    EXPIRES_IN,
    GRANTED_SCOPE,
    REFRESH_TOKEN,
    FakeBrowser,
    MemoryKeychain,
    error_response,
    pasted_redirect,
    save_session,
    token_response,
    userinfo_response,
)
from leak_helpers import EverythingHooks, LeakEnvironment, leak_environment, leaked_text
from structlog.testing import capture_logs

from pynteracta import config, google_login, google_oauth, google_session, keychain
from pynteracta.exceptions import (
    AuthenticationError,
    ConfigurationError,
    InteractaError,
    TransportError,
)
from pynteracta.keychain import client_secret_entry, session_entry
from pynteracta.transport import HttpTransport

_SHORT = 0.3
BIGQUERY = "https://www.googleapis.com/auth/bigquery.readonly"
SCOPES = ("email", BIGQUERY)

# Stringhe dei messaggi di pynteracta che un altro pacchetto non deve vedere (19-C20).
PYNTERACTA_TEXTS = (
    "pynteracta auth login",
    "--replace-client-secret",
    "--google-token",
    "pynteracta[google]",
)
CALLER_HINTS = google_oauth.LoginHints(
    login="run `example login` again.",
    replace_secret="run `example login --new-secret` with the current client secret.",
    install_keyring="install example[extra].",
    no_keychain="set EXAMPLE_TOKEN instead.",
)


@pytest.fixture
def transport() -> Iterator[HttpTransport]:
    with google_oauth.google_transport(user_agent="dtm-example/0.0") as t:
        yield t


@pytest.fixture
def google_mock() -> Iterator[respx.MockRouter]:
    # assert_all_mocked: una richiesta verso un indirizzo non previsto (Interacta compreso) fa
    # fallire il test.
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as router:
        yield router


@pytest.fixture
def browser(monkeypatch: pytest.MonkeyPatch) -> FakeBrowser:
    fake = FakeBrowser()
    monkeypatch.setattr(webbrowser, "open", fake)
    return fake


@pytest.fixture
def no_listening_socket(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Sonda: nessun socket deve mettersi in ascolto. Restituisce le chiamate viste."""
    seen: list[str] = []

    def bind(self: socket.socket, *args: object) -> None:
        seen.append("bind")
        pytest.fail("a socket was bound")

    def listen(self: socket.socket, *args: object) -> None:
        seen.append("listen")
        pytest.fail("a socket started listening")

    monkeypatch.setattr(socket.socket, "bind", bind)
    monkeypatch.setattr(socket.socket, "listen", listen)
    return seen


def _form(call: respx.models.Call) -> dict[str, str]:
    return dict(urllib.parse.parse_qsl(call.request.content.decode("ascii")))


def _mock_google(
    router: respx.MockRouter,
    *,
    token: httpx.Response | None = None,
    userinfo: httpx.Response | None = None,
) -> dict[str, respx.Route]:
    return {
        "token": router.post(google_oauth.TOKEN_URL).mock(return_value=token or token_response()),
        "userinfo": router.get(google_oauth.USERINFO_URL).mock(
            return_value=userinfo or userinfo_response()
        ),
    }


def _sign_in(transport: HttpTransport, **kwargs: Any) -> google_session.GoogleSignIn:
    options: dict[str, Any] = {"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET}
    options.update(kwargs)
    return google_session.sign_in(transport, **options)


# ---------------------------------------------------------------------------
# Flusso generico con il browser
# ---------------------------------------------------------------------------


class TestSignIn:
    # criterio: 19-C03
    def test_returns_tokens_account_scope_and_lifetime(  # noqa: PLR0913, PLR0917
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        browser: FakeBrowser,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        routes = _mock_google(google_mock)
        config_file = tmp_path / "isolated_config.toml"

        def forbidden(*_args: object, **_kwargs: object) -> None:
            pytest.fail("the generic sign-in touched the keychain or the configuration")

        monkeypatch.setattr(keychain, "open_keychain", forbidden)
        monkeypatch.setattr(keychain, "open_service_keychain", forbidden)
        monkeypatch.setattr(config, "load_config", forbidden)
        monkeypatch.setattr(config, "write_profile_fields", forbidden)
        assert not config_file.exists()

        # I log vanno su capture_logs: structlog non configurato stamperebbe su stdout.
        with capture_logs():
            signed = _sign_in(transport, scopes=SCOPES)
        browser.join()

        assert signed.access_token == ACCESS_TOKEN
        assert signed.refresh_token == REFRESH_TOKEN
        assert signed.email == EMAIL
        assert signed.scope == GRANTED_SCOPE  # così come lo scrive Google
        assert signed.expires_in == EXPIRES_IN
        # Il consenso ha chiesto gli scope di chi chiama, e lo scambio ha usato il suo client.
        consent = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(browser.urls[0]).query))
        assert consent["scope"] == f"email {BIGQUERY}"
        assert consent["client_id"] == CLIENT_ID
        form = _form(routes["token"].calls[0])
        assert form["client_secret"] == CLIENT_SECRET
        assert form["code"] == AUTH_CODE
        assert form["redirect_uri"] == consent["redirect_uri"]
        # Solo Google: token endpoint e userinfo, una volta ciascuno. Niente Interacta.
        assert [str(c.request.url) for c in google_mock.calls] == [
            google_oauth.TOKEN_URL,
            google_oauth.USERINFO_URL,
        ]
        assert not config_file.exists()
        assert capsys.readouterr() == ("", "")

    # criterio: 19-C01
    def test_default_scope_is_email(
        self, transport: HttpTransport, google_mock: respx.MockRouter, browser: FakeBrowser
    ) -> None:
        _mock_google(google_mock)
        _sign_in(transport)
        browser.join()
        consent = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(browser.urls[0]).query))
        assert consent["scope"] == "email"

    # criterio: 19-C04
    @pytest.mark.parametrize(
        "userinfo",
        [httpx.Response(403, json={"error": "insufficient_scope"}), userinfo_response(None)],
        ids=["userinfo-error", "no-email"],
    )
    def test_unknown_account_does_not_fail_the_sign_in(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        browser: FakeBrowser,
        userinfo: httpx.Response,
    ) -> None:
        _mock_google(google_mock, userinfo=userinfo)
        signed = _sign_in(transport, scopes=[BIGQUERY])
        browser.join()
        assert signed.email is None
        assert signed.refresh_token == REFRESH_TOKEN

    # criterio: 19-C04
    def test_scope_and_lifetime_absent_from_the_response(
        self, transport: HttpTransport, google_mock: respx.MockRouter, browser: FakeBrowser
    ) -> None:
        _mock_google(google_mock, token=token_response(scope=None, expires_in=None))
        signed = _sign_in(transport)
        browser.join()
        assert signed.scope is None
        assert signed.expires_in is None
        assert signed.access_token == ACCESS_TOKEN

    # criterio: 19-C05
    def test_repr_has_no_token_and_no_email(self) -> None:
        signed = google_session.GoogleSignIn(
            access_token=ACCESS_TOKEN,
            refresh_token=REFRESH_TOKEN,
            email=EMAIL,
            scope=GRANTED_SCOPE,
            expires_in=EXPIRES_IN,
        )
        for value in (ACCESS_TOKEN, REFRESH_TOKEN, EMAIL):
            assert value not in repr(signed)
            assert value not in str(signed)

    # criterio: 19-C06
    @pytest.mark.parametrize(
        ("query", "fragment"),
        [
            ({"error": "access_denied", "state": "x"}, "access_denied"),
            ({"code": AUTH_CODE, "state": "not-the-state-of-this-login"}, "state mismatch"),
        ],
        ids=["consent-denied", "state-mismatch"],
    )
    def test_rejected_consent(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        monkeypatch: pytest.MonkeyPatch,
        query: dict[str, str],
        fragment: str,
    ) -> None:
        fake = FakeBrowser(query=query)
        monkeypatch.setattr(webbrowser, "open", fake)
        with pytest.raises(AuthenticationError, match=fragment):
            _sign_in(transport)
        fake.join()
        assert google_mock.calls.call_count == 0

    # criterio: 19-C06
    def test_no_response_within_the_timeout(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        fake = FakeBrowser(follow=False)
        monkeypatch.setattr(webbrowser, "open", fake)
        with pytest.raises(AuthenticationError, match="No sign-in response"):
            _sign_in(transport, timeout=_SHORT)
        assert google_mock.calls.call_count == 0
        # L'ascolto è chiuso: la porta del ritorno non accetta più connessioni.
        port = urllib.parse.urlsplit(
            dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(fake.urls[0]).query))["redirect_uri"]
        ).port
        with (
            pytest.raises(ConnectionRefusedError),
            socket.create_connection(("127.0.0.1", port), timeout=1),
        ):
            pass

    # criterio: 19-C06
    def test_response_without_refresh_token(
        self, transport: HttpTransport, google_mock: respx.MockRouter, browser: FakeBrowser
    ) -> None:
        routes = _mock_google(google_mock, token=token_response(refresh_token=None))
        with pytest.raises(AuthenticationError, match="refresh token"):
            _sign_in(transport)
        browser.join()
        assert routes["token"].call_count == 1
        assert routes["userinfo"].call_count == 0

    # criterio: 19-C06
    @pytest.mark.parametrize(
        "exc", [httpx.ConnectTimeout("timeout"), httpx.ConnectError("refused")]
    )
    @pytest.mark.parametrize("endpoint", ["token", "userinfo"])
    def test_network_error_after_a_single_request(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        browser: FakeBrowser,
        exc: Exception,
        endpoint: str,
    ) -> None:
        routes = _mock_google(google_mock)
        routes[endpoint].mock(side_effect=exc)
        with pytest.raises(TransportError):
            _sign_in(transport)
        browser.join()
        assert routes[endpoint].call_count == 1
        assert routes["token"].call_count == 1

    # criterio: 19-C20
    def test_rejected_client_carries_the_caller_hint(
        self, transport: HttpTransport, google_mock: respx.MockRouter, browser: FakeBrowser
    ) -> None:
        _mock_google(google_mock, token=error_response("invalid_client", status=401))
        with pytest.raises(AuthenticationError) as info:
            _sign_in(transport, hints=CALLER_HINTS)
        browser.join()
        message = info.value.args[0]
        assert message.endswith(
            ": run `example login --new-secret` with the current client secret."
        )
        assert not any(text in message for text in PYNTERACTA_TEXTS)

    # criterio: 19-C02
    @pytest.mark.parametrize(
        "scopes", [[], [""], ["email profile"], "email"], ids=["empty", "blank", "space", "str"]
    )
    @pytest.mark.usefixtures("no_listening_socket")
    def test_invalid_scopes_before_browser_socket_and_network(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        browser: FakeBrowser,
        scopes: Any,
    ) -> None:
        seen: list[str] = []
        with pytest.raises(ConfigurationError, match="OAuth scope"):
            _sign_in(transport, scopes=scopes, on_auth_url=seen.append)
        assert not browser.called
        assert seen == []
        assert google_mock.calls.call_count == 0

    def test_consent_address_goes_to_the_caller_without_browser(
        self, transport: HttpTransport, google_mock: respx.MockRouter
    ) -> None:
        # Il fixture automatico _no_real_browser fa fallire il test se il browser è aperto.
        _mock_google(google_mock)
        follower = FakeBrowser()
        seen: list[str] = []

        def on_auth_url(url: str) -> None:
            seen.append(url)
            follower.start(url)

        signed = _sign_in(transport, open_browser=False, on_auth_url=on_auth_url)
        follower.join()
        assert signed.refresh_token == REFRESH_TOKEN
        assert len(seen) == 1
        assert seen[0].startswith(google_oauth.AUTH_URL + "?")

    def test_consent_address_goes_to_the_caller_when_the_browser_fails(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _mock_google(google_mock)
        follower = FakeBrowser()

        def broken(_url: str) -> bool:
            raise webbrowser.Error("no browser")

        monkeypatch.setattr(webbrowser, "open", broken)
        seen: list[str] = []

        def on_auth_url(url: str) -> None:
            seen.append(url)
            follower.start(url)

        assert _sign_in(transport, on_auth_url=on_auth_url).email == EMAIL
        follower.join()
        assert len(seen) == 1


# ---------------------------------------------------------------------------
# Login senza browser sulla stessa macchina
# ---------------------------------------------------------------------------


class TestManualSignIn:
    # criterio: 19-C15
    @pytest.mark.usefixtures("no_listening_socket")
    def test_pasted_address_gives_the_same_result_as_the_browser_flow(
        self, transport: HttpTransport, google_mock: respx.MockRouter
    ) -> None:
        # Il fixture automatico _no_real_browser fa fallire il test se il browser è aperto.
        routes = _mock_google(google_mock)
        manual = google_session.begin_manual_sign_in(client_id=CLIENT_ID, scopes=SCOPES)
        consent = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(manual.auth_url).query))
        assert manual.auth_url.startswith(google_oauth.AUTH_URL + "?")
        assert consent["redirect_uri"] == manual.redirect_uri
        assert consent["state"] == manual.pkce.state
        assert consent["code_challenge"] == manual.pkce.challenge
        assert consent["scope"] == f"email {BIGQUERY}"
        assert google_mock.calls.call_count == 0  # fin qui nessuna richiesta

        pasted = pasted_redirect(manual.redirect_uri, code=AUTH_CODE, state=manual.pkce.state)
        code = google_oauth.read_redirect_url(
            f"  {pasted}\n", redirect_uri=manual.redirect_uri, state=manual.pkce.state
        )
        signed = google_session.complete_sign_in(
            transport,
            code=code,
            verifier=manual.pkce.verifier,
            client_id=CLIENT_ID,
            client_secret=CLIENT_SECRET,
            redirect_uri=manual.redirect_uri,
        )
        assert signed == google_session.GoogleSignIn(
            access_token=ACCESS_TOKEN,
            refresh_token=REFRESH_TOKEN,
            email=EMAIL,
            scope=GRANTED_SCOPE,
            expires_in=EXPIRES_IN,
        )
        assert _form(routes["token"].calls[0]) == {
            "grant_type": "authorization_code",
            "code": AUTH_CODE,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "redirect_uri": manual.redirect_uri,
            "code_verifier": manual.pkce.verifier,
        }

    # criterio: 19-C15
    def test_same_fields_as_the_browser_flow(
        self, transport: HttpTransport, google_mock: respx.MockRouter, browser: FakeBrowser
    ) -> None:
        _mock_google(google_mock)
        with_browser = _sign_in(transport, scopes=SCOPES)
        browser.join()
        manual = google_session.begin_manual_sign_in(client_id=CLIENT_ID, scopes=SCOPES)
        without_browser = google_session.complete_sign_in(
            transport,
            code=AUTH_CODE,
            verifier=manual.pkce.verifier,
            client_id=CLIENT_ID,
            client_secret=CLIENT_SECRET,
            redirect_uri=manual.redirect_uri,
        )
        assert without_browser == with_browser

    def test_every_login_has_its_own_values(self) -> None:
        a = google_session.begin_manual_sign_in(client_id=CLIENT_ID)
        b = google_session.begin_manual_sign_in(client_id=CLIENT_ID)
        assert a.pkce.state != b.pkce.state
        assert a.pkce.verifier != b.pkce.verifier
        assert a.redirect_uri.startswith("http://127.0.0.1:")
        fixed = google_session.begin_manual_sign_in(client_id=CLIENT_ID, port=53124)
        assert fixed.redirect_uri == "http://127.0.0.1:53124"
        consent = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(fixed.auth_url).query))
        assert consent["scope"] == "email"

    def test_invalid_port_is_refused(self) -> None:
        with pytest.raises(ConfigurationError, match="Invalid loopback port"):
            google_session.begin_manual_sign_in(client_id=CLIENT_ID, port=70000)

    # criterio: 19-C02
    @pytest.mark.parametrize(
        "scopes", [[], [""], ["email profile"], "email"], ids=["empty", "blank", "space", "str"]
    )
    @pytest.mark.usefixtures("no_listening_socket")
    def test_invalid_scopes(self, google_mock: respx.MockRouter, scopes: Any) -> None:
        with pytest.raises(ConfigurationError, match="OAuth scope"):
            google_session.begin_manual_sign_in(client_id=CLIENT_ID, scopes=scopes)
        assert google_mock.calls.call_count == 0

    # criterio: 19-C05
    def test_repr_has_no_verifier_and_no_state(self) -> None:
        manual = google_session.begin_manual_sign_in(client_id=CLIENT_ID)
        assert manual.pkce.verifier not in repr(manual)
        assert manual.pkce.state not in repr(manual)
        assert manual.redirect_uri in repr(manual)

    # criterio: 19-C20
    def test_rejected_client_carries_the_caller_hint(
        self, transport: HttpTransport, google_mock: respx.MockRouter
    ) -> None:
        _mock_google(google_mock, token=error_response("invalid_client", status=401))
        with pytest.raises(AuthenticationError) as info:
            google_session.complete_sign_in(
                transport,
                code=AUTH_CODE,
                verifier="v",
                client_id=CLIENT_ID,
                client_secret=CLIENT_SECRET,
                redirect_uri="http://127.0.0.1:53124",
                hints=CALLER_HINTS,
            )
        assert "example login --new-secret" in info.value.args[0]
        assert not any(text in info.value.args[0] for text in PYNTERACTA_TEXTS)


# ---------------------------------------------------------------------------
# Sessione e client secret nel portachiavi di chi chiama
# ---------------------------------------------------------------------------

ENTRY = "example-session:default"
NEW_REFRESH = "1//example-rotated-refresh-token"
SIGNED = google_session.GoogleSignIn(
    access_token=ACCESS_TOKEN,
    refresh_token=REFRESH_TOKEN,
    email=EMAIL,
    scope=GRANTED_SCOPE,
    expires_in=EXPIRES_IN,
)


@pytest.fixture
def svc_a(memory_keychain: MemoryKeychain) -> MemoryKeychain:
    """Il portachiavi del servizio di un altro pacchetto, sullo stesso backend di pynteracta."""
    return memory_keychain.for_service("svc-a")


def _saved(kc: MemoryKeychain, entry: str = ENTRY, *, secret: bool = True) -> str:
    """Una sessione salvata con le funzioni pubbliche; restituisce il contenuto della voce."""
    google_session.save_session(kc, entry, SIGNED)
    if secret:
        google_session.save_client_secret(kc, CLIENT_ID, CLIENT_SECRET)
    return kc.entries[entry]


class _CountingBackend:
    """Backend che conta le chiamate: serve a provare che non ne arriva nessuna."""

    def __init__(self) -> None:
        self.calls = 0

    def get_password(self, service: str, username: str) -> str | None:
        self.calls += 1
        return None

    def set_password(self, service: str, username: str, password: str) -> None:
        self.calls += 1

    def delete_password(self, service: str, username: str) -> None:
        self.calls += 1


class TestSessionEntries:
    def test_save_returns_the_session_and_replaces_the_previous_one(
        self, svc_a: MemoryKeychain
    ) -> None:
        first = google_session.save_session(svc_a, ENTRY, SIGNED)
        assert (first.refresh_token, first.email) == (REFRESH_TOKEN, EMAIL)
        assert first.login_at.endswith("+00:00")
        assert set(json.loads(svc_a.entries[ENTRY])) == {"refresh_token", "email", "login_at"}
        other = google_session.GoogleSignIn(
            access_token=ACCESS_TOKEN, refresh_token=NEW_REFRESH, email=None
        )
        google_session.save_session(svc_a, ENTRY, other)
        read = google_session.read_session(svc_a, ENTRY)
        assert read is not None
        assert (read.refresh_token, read.email) == (NEW_REFRESH, None)
        assert list(svc_a.entries) == [ENTRY]

    # criterio: 19-C07
    def test_session_is_seen_only_with_the_same_service_and_entry(
        self, memory_keychain: MemoryKeychain, svc_a: MemoryKeychain
    ) -> None:
        saved = google_session.save_session(svc_a, ENTRY, SIGNED)
        assert google_session.read_session(svc_a, ENTRY) == saved
        assert google_session.read_session(svc_a, "example-session:other") is None
        assert google_session.read_session(memory_keychain.for_service("svc-b"), ENTRY) is None
        assert google_session.read_session(memory_keychain, ENTRY) is None
        assert memory_keychain.entries == {}

    # criterio: 19-C07
    def test_pynteracta_session_is_not_seen_from_another_service(
        self, memory_keychain: MemoryKeychain, svc_a: MemoryKeychain
    ) -> None:
        entry = save_session(memory_keychain)
        assert google_session.read_session(memory_keychain, entry) is not None
        assert google_session.read_session(svc_a, entry) is None
        assert google_session.read_client_secret(svc_a, CLIENT_ID) is None
        assert svc_a.entries == {}

    # criterio: 19-C08
    def test_client_secret_belongs_to_one_service(
        self, memory_keychain: MemoryKeychain, svc_a: MemoryKeychain
    ) -> None:
        svc_b = memory_keychain.for_service("svc-b")
        google_session.save_client_secret(svc_a, CLIENT_ID, "GOCSPX-example-secret-of-a")
        assert google_session.read_client_secret(svc_a, CLIENT_ID) == "GOCSPX-example-secret-of-a"
        assert google_session.read_client_secret(svc_b, CLIENT_ID) is None
        assert google_session.read_client_secret(memory_keychain, CLIENT_ID) is None
        assert google_session.read_client_secret(svc_a, "another-client-id") is None

    # criterio: 19-C08
    def test_forgetting_the_secret_in_one_service_leaves_the_other(
        self, memory_keychain: MemoryKeychain, svc_a: MemoryKeychain, tmp_path: Path
    ) -> None:
        save_session(memory_keychain)  # sessione e secret di pynteracta
        google_session.save_client_secret(svc_a, CLIENT_ID, "GOCSPX-example-secret-of-a")
        assert google_session.delete_client_secret(svc_a, CLIENT_ID) is True
        assert google_session.delete_client_secret(svc_a, CLIENT_ID) is False
        assert memory_keychain.get(client_secret_entry(CLIENT_ID)) == CLIENT_SECRET
        # E viceversa: il logout di pynteracta che dimentica il secret lascia quello dell'altro.
        google_session.save_client_secret(svc_a, CLIENT_ID, "GOCSPX-example-secret-of-a")
        config_file = tmp_path / "config.toml"
        config_file.write_text(
            'current_profile = "default"\n\n[profiles.default]\n'
            f'base_url = "{BASE}"\nauth_method = "google_oauth2"\n'
            f'google_client_id = "{CLIENT_ID}"\ntoken_cache_dir = "{tmp_path / "tokens"}"\n',
            encoding="utf-8",
        )
        result = google_login.logout(config_file=config_file, forget_client_secret=True)
        assert result.client_secret_removed is True
        assert memory_keychain.entries == {}
        assert google_session.read_client_secret(svc_a, CLIENT_ID) == "GOCSPX-example-secret-of-a"

    # criterio: 19-C10
    def test_empty_entry_never_reaches_the_keychain(self, transport: HttpTransport) -> None:
        backend = _CountingBackend()
        kc = keychain.Keychain(backend, "svc-a")
        calls = (
            lambda: google_session.save_session(kc, "", SIGNED),
            lambda: google_session.read_session(kc, " "),
            lambda: google_session.renew_session(transport, kc, "", client_id=CLIENT_ID),
            lambda: google_session.delete_session(kc, ""),
            lambda: google_session.revoke_session(transport, kc, "  "),
        )
        for call in calls:
            with pytest.raises(ConfigurationError) as info:
                call()
            assert info.value.args[0] == "Keychain entry name is empty."
        assert backend.calls == 0

    # criterio: 19-C10
    @pytest.mark.parametrize(
        ("service", "entry", "message"),
        [
            ("", ENTRY, "Keychain service name is empty."),
            ("  ", ENTRY, "Keychain service name is empty."),
            ("svc-a", "", "Keychain entry name is empty."),
        ],
    )
    def test_status_with_empty_names_never_opens_the_keychain(
        self, monkeypatch: pytest.MonkeyPatch, service: str, entry: str, message: str
    ) -> None:
        def forbidden(*_args: object, **_kwargs: object) -> None:
            pytest.fail("the keychain was opened for an empty name")

        monkeypatch.setattr(keychain, "open_service_keychain", forbidden)
        with pytest.raises(ConfigurationError) as info:
            google_session.session_status(service, entry)
        assert info.value.args[0] == message

    # criterio: 19-C05
    def test_repr_has_no_token_and_no_email(self, svc_a: MemoryKeychain) -> None:
        session = google_session.save_session(svc_a, ENTRY, SIGNED)
        status = google_session.SessionStatus(
            keychain=google_session.KEYCHAIN_AVAILABLE,
            session=True,
            account=EMAIL,
            login_at=session.login_at,
        )
        for value in (REFRESH_TOKEN, EMAIL):
            assert value not in repr(session)
            assert value not in repr(status)


class TestSessionStatus:
    # criterio: 19-C11
    def test_saved_session(
        self,
        svc_a: MemoryKeychain,
        service_keychains: list[dict[str, str | None]],
        google_mock: respx.MockRouter,
    ) -> None:
        saved = google_session.save_session(svc_a, ENTRY, SIGNED)
        google_session.save_client_secret(svc_a, CLIENT_ID, CLIENT_SECRET)
        status = google_session.session_status("svc-a", ENTRY, hints=CALLER_HINTS)
        assert status == google_session.SessionStatus(
            keychain="available", session=True, account=EMAIL, login_at=saved.login_at
        )
        assert google_session.KEYCHAIN_AVAILABLE == "available"
        # Senza rete, senza segreti tra i campi, e con i suggerimenti di chi chiama.
        assert google_mock.calls.call_count == 0
        assert REFRESH_TOKEN not in f"{status!r} {vars(status)!r}"
        assert CLIENT_SECRET not in f"{status!r} {vars(status)!r}"
        assert service_keychains == [
            {
                "service": "svc-a",
                "install_hint": "install example[extra].",
                "unavailable_hint": "set EXAMPLE_TOKEN instead.",
            }
        ]

    # criterio: 19-C11
    @pytest.mark.usefixtures("service_keychains")
    def test_no_session_and_unknown_account(
        self, memory_keychain: MemoryKeychain, svc_a: MemoryKeychain
    ) -> None:
        save_session(memory_keychain)  # quella di pynteracta non conta
        absent = google_session.session_status("svc-a", ENTRY)
        assert absent == google_session.SessionStatus(
            keychain="available", session=False, account=None, login_at=None
        )
        unknown = google_session.GoogleSignIn(
            access_token=ACCESS_TOKEN, refresh_token=REFRESH_TOKEN, email=None
        )
        saved = google_session.save_session(svc_a, ENTRY, unknown)
        status = google_session.session_status("svc-a", ENTRY)
        assert (status.session, status.account, status.login_at) == (True, None, saved.login_at)

    # criterio: 19-C11
    @pytest.mark.usefixtures("service_keychains")
    @pytest.mark.parametrize(
        "content", ["not json", "[1, 2]", '{"email": "x"}', '{"refresh_token": 7}']
    )
    def test_unreadable_entry_counts_as_absent(self, svc_a: MemoryKeychain, content: str) -> None:
        svc_a.set(ENTRY, content)
        status = google_session.session_status("svc-a", ENTRY)
        assert (status.session, status.account, status.login_at) == (False, None, None)
        assert google_session.read_session(svc_a, ENTRY) is None

    # criterio: 19-C11
    def test_keyring_not_installed(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setitem(sys.modules, "keyring", None)
        status = google_session.session_status("svc-a", ENTRY, hints=CALLER_HINTS)
        assert status == google_session.SessionStatus(
            keychain=(
                "The integrated Google login needs the system keychain support: "
                "install example[extra]."
            ),
            session=None,
            account=None,
            login_at=None,
        )

    # criterio: 19-C11, 19-C20
    def test_keychain_not_available(self) -> None:
        # Il fixture automatico _no_system_keychain dà il backend "fail".
        with_hint = google_session.session_status("svc-a", ENTRY, hints=CALLER_HINTS)
        assert with_hint.keychain == "No system keychain available: set EXAMPLE_TOKEN instead."
        assert (with_hint.session, with_hint.account, with_hint.login_at) == (None, None, None)
        without = google_session.session_status("svc-a", ENTRY)
        assert without.keychain == "No system keychain available."
        assert not any(text in without.keychain for text in PYNTERACTA_TEXTS)


class TestRenewSession:
    # criterio: 19-C12
    @pytest.mark.usefixtures("fresh_loggers")
    def test_one_request_with_scope_and_lifetime(
        self, transport: HttpTransport, google_mock: respx.MockRouter, svc_a: MemoryKeychain
    ) -> None:
        before = _saved(svc_a)
        route = google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=token_response(refresh_token=None)
        )
        with capture_logs() as logs:
            tokens = google_session.renew_session(transport, svc_a, ENTRY, client_id=CLIENT_ID)
        assert tokens.access_token == ACCESS_TOKEN
        assert tokens.scope == GRANTED_SCOPE
        assert tokens.expires_in == EXPIRES_IN
        assert route.call_count == 1
        assert google_mock.calls.call_count == 1
        assert _form(route.calls[0]) == {
            "grant_type": "refresh_token",
            "refresh_token": REFRESH_TOKEN,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        }
        assert svc_a.entries[ENTRY] == before  # nessun refresh token nuovo: voce non riscritta
        assert [e for e in logs if e["event"].startswith("google.")] == [
            {"event": "google.token_refreshed", "session": ENTRY, "log_level": "info"}
        ]

    # criterio: 19-C12
    def test_rotated_refresh_token_is_saved(
        self, transport: HttpTransport, google_mock: respx.MockRouter, svc_a: MemoryKeychain
    ) -> None:
        before = json.loads(_saved(svc_a))
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=token_response(refresh_token=NEW_REFRESH)
        )
        google_session.renew_session(transport, svc_a, ENTRY, client_id=CLIENT_ID)
        after = json.loads(svc_a.entries[ENTRY])
        assert after == {**before, "refresh_token": NEW_REFRESH}
        assert (after["email"], after["login_at"]) == (EMAIL, before["login_at"])

    # criterio: 19-C12
    def test_same_refresh_token_does_not_rewrite_the_entry(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        svc_a: MemoryKeychain,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _saved(svc_a)
        google_mock.post(google_oauth.TOKEN_URL).mock(return_value=token_response())

        def forbidden(*_args: object) -> None:
            pytest.fail("the entry was rewritten")

        monkeypatch.setattr(svc_a, "set", forbidden)
        google_session.renew_session(transport, svc_a, ENTRY, client_id=CLIENT_ID)

    # criterio: 19-C13, 19-C20
    @pytest.mark.parametrize("missing", ["session", "secret", "both"])
    def test_missing_session_or_secret(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        svc_a: MemoryKeychain,
        missing: str,
    ) -> None:
        _saved(svc_a)
        if missing in {"session", "both"}:
            svc_a.delete(ENTRY)
        if missing in {"secret", "both"}:
            google_session.delete_client_secret(svc_a, CLIENT_ID)
        with pytest.raises(AuthenticationError) as info:
            google_session.renew_session(
                transport, svc_a, ENTRY, client_id=CLIENT_ID, hints=CALLER_HINTS
            )
        assert info.value.args[0] == "No saved Google session: run `example login` again."
        with pytest.raises(AuthenticationError) as info:
            google_session.renew_session(transport, svc_a, ENTRY, client_id=CLIENT_ID)
        assert info.value.args[0] == "No saved Google session."
        assert not any(text in info.value.args[0] for text in PYNTERACTA_TEXTS)
        assert google_mock.calls.call_count == 0

    # criterio: 19-C13
    def test_session_of_another_service_is_missing(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        memory_keychain: MemoryKeychain,
        svc_a: MemoryKeychain,
    ) -> None:
        entry = save_session(memory_keychain)
        with pytest.raises(AuthenticationError, match="No saved Google session"):
            google_session.renew_session(transport, svc_a, entry, client_id=CLIENT_ID)
        assert google_mock.calls.call_count == 0

    # criterio: 19-C13, 19-C20
    @pytest.mark.parametrize(
        ("error", "status", "hint"),
        [
            ("invalid_grant", 400, "run `example login` again."),
            ("invalid_client", 401, "run `example login --new-secret`"),
        ],
    )
    def test_rejected_by_google_keeps_the_entry(  # noqa: PLR0913, PLR0917
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        svc_a: MemoryKeychain,
        error: str,
        status: int,
        hint: str,
    ) -> None:
        before = _saved(svc_a)
        route = google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=error_response(error, status=status)
        )
        with pytest.raises(AuthenticationError) as info:
            google_session.renew_session(
                transport, svc_a, ENTRY, client_id=CLIENT_ID, hints=CALLER_HINTS
            )
        assert error in info.value.args[0]
        assert hint in info.value.args[0]
        assert not any(text in info.value.args[0] for text in PYNTERACTA_TEXTS)
        assert route.call_count == 1
        assert svc_a.entries[ENTRY] == before

    # criterio: 19-C13
    @pytest.mark.parametrize(
        "exc", [httpx.ConnectTimeout("timeout"), httpx.ConnectError("refused")]
    )
    def test_network_error_after_a_single_request(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        svc_a: MemoryKeychain,
        exc: Exception,
    ) -> None:
        before = _saved(svc_a)
        route = google_mock.post(google_oauth.TOKEN_URL).mock(side_effect=exc)
        with pytest.raises(TransportError):
            google_session.renew_session(transport, svc_a, ENTRY, client_id=CLIENT_ID)
        assert route.call_count == 1
        assert svc_a.entries[ENTRY] == before


class TestDeleteAndRevoke:
    # criterio: 19-C14
    @pytest.mark.usefixtures("fresh_loggers")
    def test_delete_removes_that_entry_only_without_network(
        self, google_mock: respx.MockRouter, memory_keychain: MemoryKeychain, svc_a: MemoryKeychain
    ) -> None:
        _saved(svc_a)
        _saved(svc_a, "example-session:other", secret=False)
        mine = save_session(memory_keychain)
        with capture_logs() as logs:
            assert google_session.delete_session(svc_a, ENTRY) is True
            assert google_session.delete_session(svc_a, ENTRY) is False
        assert set(svc_a.entries) == {"example-session:other", client_secret_entry(CLIENT_ID)}
        assert mine in memory_keychain.entries
        assert google_mock.calls.call_count == 0
        assert [e for e in logs if e["event"].startswith("google.")] == [
            {"event": "google.session_removed", "session": ENTRY, "log_level": "info"}
        ]

    # criterio: 19-C14
    def test_delete_removes_an_unreadable_entry(self, svc_a: MemoryKeychain) -> None:
        svc_a.set(ENTRY, "not json")
        assert google_session.delete_session(svc_a, ENTRY) is True
        assert svc_a.entries == {}

    # criterio: 19-C14
    def test_revoke_then_delete(
        self, transport: HttpTransport, google_mock: respx.MockRouter, svc_a: MemoryKeychain
    ) -> None:
        _saved(svc_a)
        route = google_mock.post(google_oauth.REVOKE_URL).mock(return_value=httpx.Response(200))
        assert google_session.revoke_session(transport, svc_a, ENTRY) is True
        assert _form(route.calls[0]) == {"token": REFRESH_TOKEN}
        assert google_mock.calls.call_count == 1
        assert ENTRY not in svc_a.entries
        # Il client secret resta: è di chi chiama decidere se dimenticarlo.
        assert google_session.read_client_secret(svc_a, CLIENT_ID) == CLIENT_SECRET

    # criterio: 19-C14
    @pytest.mark.parametrize(
        ("response", "error"),
        [
            (httpx.ConnectError("refused"), TransportError),
            (httpx.Response(400, json={"error": "invalid_request"}), AuthenticationError),
        ],
        ids=["network", "refused-by-google"],
    )
    def test_failed_revoke_still_deletes_and_raises(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        svc_a: MemoryKeychain,
        response: Any,
        error: type[Exception],
    ) -> None:
        _saved(svc_a)
        route = google_mock.post(google_oauth.REVOKE_URL)
        if isinstance(response, Exception):
            route.mock(side_effect=response)
        else:
            route.mock(return_value=response)
        with pytest.raises(error):
            google_session.revoke_session(transport, svc_a, ENTRY, hints=CALLER_HINTS)
        assert route.call_count == 1
        assert ENTRY not in svc_a.entries

    # criterio: 19-C14
    @pytest.mark.parametrize("content", [None, "not json"], ids=["absent", "unreadable"])
    def test_revoke_without_session_makes_no_request(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        svc_a: MemoryKeychain,
        content: str | None,
    ) -> None:
        if content is not None:
            svc_a.set(ENTRY, content)
        assert google_session.revoke_session(transport, svc_a, ENTRY) is False
        assert google_mock.calls.call_count == 0

    # criterio: 19-C14
    def test_revoke_removes_an_unreadable_entry_without_a_request(
        self, transport: HttpTransport, google_mock: respx.MockRouter, svc_a: MemoryKeychain
    ) -> None:
        # Non c'è nulla da revocare, ma "eliminarla comunque" vale anche qui: la voce non resta.
        svc_a.set(ENTRY, "not json")
        other = svc_a.for_service("svc-b")
        other.set(ENTRY, "not json")
        assert google_session.revoke_session(transport, svc_a, ENTRY) is False
        assert google_mock.calls.call_count == 0
        assert svc_a.entries == {}
        assert ENTRY in other.entries  # solo quella voce, solo in quel servizio

    def test_pynteracta_entry_names_are_untouched(self, memory_keychain: MemoryKeychain) -> None:
        # Le funzioni pubbliche lavorano anche sulle voci di pynteracta, con gli stessi nomi.
        entry = save_session(memory_keychain)
        assert entry == session_entry(API_BASE, "default")
        session = google_session.read_session(memory_keychain, entry)
        assert session is not None
        assert session.refresh_token == REFRESH_TOKEN
        assert google_session.read_client_secret(memory_keychain, CLIENT_ID) == CLIENT_SECRET


# ---------------------------------------------------------------------------
# Segreti ed email fuori da log, audit, hook ed eccezioni
# ---------------------------------------------------------------------------

S_REFRESH = "1//sentinel-refresh-token"
S_ROTATED = "1//sentinel-rotated-refresh-token"
S_CODE = "4/sentinel-authorization-code"
S_MANUAL_CODE = "4/sentinel-pasted-authorization-code"
S_VERIFIER = "sentinel-pkce-verifier-0123456789abcdefghijklmnopqrstuvwxyz"
S_STATE = "sentinel-STATE-of-this-login-0123456789"
S_ID_TOKEN = "sentinel-id-token"
S_SECRET = "GOCSPX-sentinel-client-secret"
S_ACCESS = "ya29.sentinel-google-access-token"
S_EMAIL = "sentinel.person@example.org"
SECRETS = (
    S_REFRESH,
    S_ROTATED,
    S_CODE,
    S_MANUAL_CODE,
    S_VERIFIER,
    S_STATE,
    S_ID_TOKEN,
    S_SECRET,
    S_ACCESS,
)

_REAL_NEW_PKCE = google_oauth.new_pkce


def _sentinel_pkce() -> google_oauth.Pkce:
    real = _REAL_NEW_PKCE()
    return google_oauth.Pkce(verifier=S_VERIFIER, challenge=real.challenge, state=S_STATE)


def _sentinel_error(error: str, status: int = 400) -> httpx.Response:
    """Errore di Google con le sentinelle nei campi che la libreria non deve riportare."""
    return httpx.Response(
        status,
        json={
            "error": error,
            "error_description": "Bad Request",
            "refresh_token": S_REFRESH,
            "client_secret": S_SECRET,
            "access_token": S_ACCESS,
            "id_token": S_ID_TOKEN,
        },
    )


def _sentinel_tokens(refresh_token: str | None = S_REFRESH) -> httpx.Response:
    return token_response(access_token=S_ACCESS, refresh_token=refresh_token, id_token=S_ID_TOKEN)


@pytest.fixture
def leak_env(tmp_path: Path, fresh_loggers: None) -> Iterator[LeakEnvironment]:
    with leak_environment(tmp_path) as env:
        yield env


class TestNoSecretsLeak:
    # criterio: 19-C23, 19-C24
    def test_sign_in_manual_sign_in_renewal_revoke_and_errors(  # noqa: PLR0915
        self,
        leak_env: LeakEnvironment,
        monkeypatch: pytest.MonkeyPatch,
        google_mock: respx.MockRouter,
        svc_a: MemoryKeychain,
        service_keychains: list[dict[str, str | None]],
    ) -> None:
        monkeypatch.setattr(google_oauth, "new_pkce", _sentinel_pkce)
        hooks = EverythingHooks()
        errors: list[BaseException] = []
        token_route = google_mock.post(google_oauth.TOKEN_URL)
        token_route.side_effect = [
            _sentinel_error("invalid_client", 401),  # login con secret sbagliato
            _sentinel_tokens(),  # login dal browser riuscito
            _sentinel_tokens(),  # login senza browser riuscito
            _sentinel_tokens(S_ROTATED),  # rinnovo con refresh token nuovo
            _sentinel_error("invalid_grant"),  # rinnovo rifiutato
            _sentinel_error("server_error", 500),  # Google in errore
            _sentinel_error("unauthorized_client"),  # un altro errore OAuth
        ]
        google_mock.get(google_oauth.USERINFO_URL).mock(return_value=userinfo_response(S_EMAIL))
        google_mock.post(google_oauth.REVOKE_URL).mock(
            return_value=_sentinel_error("server_error", 503)
        )

        def _browser_sign_in(t: HttpTransport) -> google_session.GoogleSignIn:
            fake = FakeBrowser(code=S_CODE)
            monkeypatch.setattr(webbrowser, "open", fake)
            try:
                return google_session.sign_in(
                    t,
                    client_id=CLIENT_ID,
                    client_secret=S_SECRET,
                    scopes=SCOPES,
                    hints=CALLER_HINTS,
                )
            finally:
                fake.join()

        with google_oauth.google_transport(
            hooks=hooks, audit=True, audit_bodies=True, user_agent="dtm-example/0.0"
        ) as t:
            # 1. login con invalid_client, 2. login riuscito
            with pytest.raises(AuthenticationError) as rejected_client:
                _browser_sign_in(t)
            errors.append(rejected_client.value)
            signed = _browser_sign_in(t)
            assert (signed.refresh_token, signed.email) == (S_REFRESH, S_EMAIL)

            # 3. login senza browser: indirizzo rifiutato, poi quello giusto
            manual = google_session.begin_manual_sign_in(client_id=CLIENT_ID, scopes=SCOPES)
            wrong = pasted_redirect(manual.redirect_uri, code=S_MANUAL_CODE, state="not-this-one")
            with pytest.raises(AuthenticationError) as rejected_address:
                google_oauth.read_redirect_url(
                    wrong, redirect_uri=manual.redirect_uri, state=manual.pkce.state
                )
            errors.append(rejected_address.value)
            pasted = pasted_redirect(manual.redirect_uri, code=S_MANUAL_CODE, state=S_STATE)
            code = google_oauth.read_redirect_url(
                pasted, redirect_uri=manual.redirect_uri, state=manual.pkce.state
            )
            pasted_in = google_session.complete_sign_in(
                t,
                code=code,
                verifier=manual.pkce.verifier,
                client_id=CLIENT_ID,
                client_secret=S_SECRET,
                redirect_uri=manual.redirect_uri,
            )
            assert pasted_in == signed

            # 4. salvataggio e stato
            google_session.save_session(svc_a, ENTRY, signed)
            google_session.save_client_secret(svc_a, CLIENT_ID, S_SECRET)
            status = google_session.session_status("svc-a", ENTRY, hints=CALLER_HINTS)
            assert status.account == S_EMAIL
            assert len(service_keychains) == 1

            # 5. rinnovo riuscito con refresh token nuovo, poi invalid_grant, 500 e un altro
            # errore OAuth
            renewed = google_session.renew_session(t, svc_a, ENTRY, client_id=CLIENT_ID)
            assert renewed.access_token == S_ACCESS
            assert json.loads(svc_a.entries[ENTRY])["refresh_token"] == S_ROTATED
            for _ in range(3):
                with pytest.raises(InteractaError) as failed_renewal:
                    google_session.renew_session(
                        t, svc_a, ENTRY, client_id=CLIENT_ID, hints=CALLER_HINTS
                    )
                errors.append(failed_renewal.value)

            # 6. revoca fallita (503): la voce è eliminata lo stesso
            with pytest.raises(InteractaError) as failed_revoke:
                google_session.revoke_session(t, svc_a, ENTRY, hints=CALLER_HINTS)
            errors.append(failed_revoke.value)
            assert google_session.delete_session(svc_a, ENTRY) is False

        assert token_route.call_count == 7  # noqa: PLR2004
        assert len(errors) == 6  # noqa: PLR2004
        leaked = leaked_text(leak_env, hooks, errors)
        for secret in (*SECRETS, wrong, pasted, "not-this-one"):
            assert secret not in leaked, f"{secret} trapelato"
        # 19-C24: l'email non è nei log applicativi (e nemmeno in audit, hook ed eccezioni).
        assert S_EMAIL not in leak_env.app_log()
        assert S_EMAIL not in leaked
        # Qualcosa è stato registrato davvero: gli hook hanno visto le chiamate, e i log
        # applicativi hanno gli eventi del rinnovo e dell'eliminazione, con il nome della voce.
        assert hooks.seen
        assert "google.token_refreshed" in leak_env.app_log()
        assert "google.session_removed" in leak_env.app_log()
        assert "google.token_error" in leak_env.app_log()

        # 19-C23: le chiamate a Google sono nell'audit con metodo, URL e stato, senza corpo.
        events = leak_env.audit_events()
        assert events
        assert all("googleapis.com" in str(e.get("url", "")) for e in events)
        for url in (google_oauth.TOKEN_URL, google_oauth.USERINFO_URL, google_oauth.REVOKE_URL):
            requests = [e for e in events if e["event"] == "audit.request" and e["url"] == url]
            responses = [e for e in events if e["event"] == "audit.response" and e["url"] == url]
            assert requests, url
            assert responses, url
            assert all(e.get("method") in {"GET", "POST"} for e in requests)
            assert all(isinstance(e.get("status"), int) for e in responses)
        assert all(e.get("body") is None for e in events)
        # Gli hook ricevono le stesse chiamate, anche loro senza corpo.
        hook_text = "\n".join(hooks.seen)
        for url in (google_oauth.TOKEN_URL, google_oauth.USERINFO_URL, google_oauth.REVOKE_URL):
            assert url in hook_text
        assert "grant_type" not in hook_text
        assert "grant_type" not in leaked

    # criterio: 19-C24
    @pytest.mark.usefixtures("fresh_loggers", "service_keychains")
    def test_account_email_is_never_in_application_logs(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        monkeypatch: pytest.MonkeyPatch,
        svc_a: MemoryKeychain,
    ) -> None:
        google_mock.post(google_oauth.TOKEN_URL).mock(return_value=token_response())
        google_mock.get(google_oauth.USERINFO_URL).mock(return_value=userinfo_response(S_EMAIL))
        google_mock.post(google_oauth.REVOKE_URL).mock(return_value=httpx.Response(200))
        fake = FakeBrowser()
        monkeypatch.setattr(webbrowser, "open", fake)
        with capture_logs() as logs:
            signed = _sign_in(transport)
            fake.join()
            google_session.save_session(svc_a, ENTRY, signed)
            google_session.save_client_secret(svc_a, CLIENT_ID, CLIENT_SECRET)
            assert google_session.session_status("svc-a", ENTRY).account == S_EMAIL
            google_session.renew_session(transport, svc_a, ENTRY, client_id=CLIENT_ID)
            assert google_session.revoke_session(transport, svc_a, ENTRY) is True
            google_session.save_session(svc_a, ENTRY, signed)
            assert google_session.delete_session(svc_a, ENTRY) is True
        assert signed.email == S_EMAIL
        assert {e["event"] for e in logs} >= {"google.token_refreshed", "google.session_removed"}
        assert S_EMAIL not in repr(logs)
        assert REFRESH_TOKEN not in repr(logs)
        assert CLIENT_SECRET not in repr(logs)
