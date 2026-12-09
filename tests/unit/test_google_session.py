# SPDX-License-Identifier: Apache-2.0
"""Test del login Google riusabile da altri pacchetti: flusso generico e sessione (spec 19)."""

from __future__ import annotations

import socket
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
    AUTH_CODE,
    CLIENT_ID,
    CLIENT_SECRET,
    EMAIL,
    EXPIRES_IN,
    GRANTED_SCOPE,
    REFRESH_TOKEN,
    FakeBrowser,
    error_response,
    pasted_redirect,
    token_response,
    userinfo_response,
)
from structlog.testing import capture_logs

from pynteracta import config, google_oauth, google_session, keychain
from pynteracta.exceptions import AuthenticationError, ConfigurationError, TransportError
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
