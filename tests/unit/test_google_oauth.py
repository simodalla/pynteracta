# SPDX-License-Identifier: Apache-2.0
"""Test del protocollo OAuth di Google: PKCE, consenso, listener, chiamate (spec 10)."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import socket
import urllib.parse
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
    write_client_file,
)
from structlog.testing import capture_logs

import pynteracta
from pynteracta import google_login, google_oauth
from pynteracta.exceptions import (
    AuthenticationError,
    ConfigurationError,
    ServerError,
    TransportError,
)
from pynteracta.google_login import _HINTS as PYNTERACTA_LOGIN_HINTS
from pynteracta.transport import HttpTransport

_SHORT = 0.3


def _query(url: str) -> dict[str, list[str]]:
    return urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)


class TestPkce:
    # criterio: 10-C01
    def test_challenge_is_sha256_of_verifier(self) -> None:
        pkce = google_oauth.new_pkce()
        digest = hashlib.sha256(pkce.verifier.encode("ascii")).digest()
        expected = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
        assert pkce.challenge == expected
        assert 43 <= len(pkce.verifier) <= 128  # noqa: PLR2004 (RFC 7636)

    # criterio: 10-C01
    def test_values_change_every_call(self) -> None:
        a, b = google_oauth.new_pkce(), google_oauth.new_pkce()
        assert a.verifier != b.verifier
        assert a.state != b.state

    def test_repr_hides_verifier(self) -> None:
        pkce = google_oauth.new_pkce()
        assert pkce.verifier not in repr(pkce)


class TestBuildAuthUrl:
    # criterio: 10-C01
    def test_parameters(self) -> None:
        url = google_oauth.build_auth_url(
            client_id=CLIENT_ID,
            redirect_uri="http://127.0.0.1:5555",
            challenge="chal",
            state="st",
        )
        assert url.startswith(google_oauth.AUTH_URL + "?")
        q = _query(url)
        assert q["client_id"] == [CLIENT_ID]
        assert q["scope"] == ["email"]
        assert q["response_type"] == ["code"]
        assert q["code_challenge"] == ["chal"]
        assert q["code_challenge_method"] == ["S256"]
        assert q["state"] == ["st"]
        assert q["redirect_uri"] == ["http://127.0.0.1:5555"]
        assert q["access_type"] == ["offline"]
        assert q["prompt"] == ["consent"]

    # criterio: 19-C01
    def test_scopes_given_by_the_caller(self) -> None:
        scopes = ["email", "https://www.googleapis.com/auth/bigquery.readonly", "email"]
        url = google_oauth.build_auth_url(
            client_id=CLIENT_ID,
            redirect_uri="http://127.0.0.1:5555",
            challenge="chal",
            state="st",
            scopes=scopes,
        )
        q = _query(url)
        # Esattamente quelli, nell'ordine dato, ripetizioni comprese; nessuno aggiunto.
        assert q["scope"] == ["email https://www.googleapis.com/auth/bigquery.readonly email"]
        assert set(q) == {
            "client_id",
            "redirect_uri",
            "response_type",
            "scope",
            "code_challenge",
            "code_challenge_method",
            "state",
            "access_type",
            "prompt",
        }
        assert q["client_id"] == [CLIENT_ID]
        assert q["redirect_uri"] == ["http://127.0.0.1:5555"]
        assert q["response_type"] == ["code"]
        assert q["code_challenge"] == ["chal"]
        assert q["code_challenge_method"] == ["S256"]
        assert q["state"] == ["st"]
        assert q["access_type"] == ["offline"]
        assert q["prompt"] == ["consent"]

    # criterio: 19-C01
    def test_default_scope_is_email_only(self) -> None:
        assert google_oauth.DEFAULT_SCOPES == ("email",)
        url = google_oauth.build_auth_url(
            client_id=CLIENT_ID, redirect_uri="http://127.0.0.1:5555", challenge="c", state="s"
        )
        assert _query(url)["scope"] == ["email"]
        one = google_oauth.build_auth_url(
            client_id=CLIENT_ID,
            redirect_uri="http://127.0.0.1:5555",
            challenge="c",
            state="s",
            scopes=("https://www.googleapis.com/auth/bigquery.readonly",),
        )
        assert _query(one)["scope"] == ["https://www.googleapis.com/auth/bigquery.readonly"]

    # criterio: 19-C02
    @pytest.mark.parametrize(
        ("scopes", "message"),
        [
            ([], "No OAuth scope requested."),
            ((), "No OAuth scope requested."),
            ([""], "Invalid OAuth scope."),
            (["email", ""], "Invalid OAuth scope."),
            (["email profile"], "Invalid OAuth scope."),
            (["email", " profile"], "Invalid OAuth scope."),
            (["email\n"], "Invalid OAuth scope."),
            ("email", "Invalid OAuth scope."),
            (["email", 7], "Invalid OAuth scope."),
        ],
        ids=[
            "empty-list",
            "empty-tuple",
            "empty-scope",
            "one-empty",
            "inner-space",
            "leading-space",
            "newline",
            "bare-string",
            "not-a-string",
        ],
    )
    def test_invalid_scopes_are_a_configuration_error(self, scopes: Any, message: str) -> None:
        with pytest.raises(ConfigurationError) as info:
            google_oauth.build_auth_url(
                client_id=CLIENT_ID,
                redirect_uri="http://127.0.0.1:5555",
                challenge="c",
                state="s",
                scopes=scopes,
            )
        assert info.value.args[0] == message


def _auth_url(receiver: google_oauth.LoopbackReceiver, state: str) -> str:
    return google_oauth.build_auth_url(
        client_id=CLIENT_ID, redirect_uri=receiver.redirect_uri, challenge="c", state=state
    )


class TestLoopbackReceiver:
    # criterio: 10-C10
    def test_listens_on_loopback_only(self) -> None:
        with google_oauth.LoopbackReceiver() as receiver:
            host, port = receiver.address
            assert host == "127.0.0.1"
            assert receiver.redirect_uri == f"http://127.0.0.1:{port}"

    # criterio: 10-C01
    def test_returns_code_with_matching_state(self) -> None:
        browser = FakeBrowser()
        with google_oauth.LoopbackReceiver() as receiver:
            browser(_auth_url(receiver, "giusto"))
            assert receiver.wait("giusto", timeout=5) == AUTH_CODE
        browser.join()
        assert browser.pages[0][0] == 200  # noqa: PLR2004

    # criterio: 10-C08
    def test_state_mismatch(self) -> None:
        browser = FakeBrowser(query={"code": AUTH_CODE, "state": "altro"})
        with google_oauth.LoopbackReceiver() as receiver:
            browser(_auth_url(receiver, "giusto"))
            with pytest.raises(AuthenticationError, match="state"):
                receiver.wait("giusto", timeout=5)
        browser.join()

    # criterio: 10-C09
    def test_access_denied(self) -> None:
        browser = FakeBrowser(query={"error": "access_denied", "state": "giusto"})
        with google_oauth.LoopbackReceiver() as receiver:
            browser(_auth_url(receiver, "giusto"))
            with pytest.raises(AuthenticationError, match="access_denied"):
                receiver.wait("giusto", timeout=5)
        browser.join()

    # criterio: 10-C09, 10-C10
    def test_timeout_closes_socket(self) -> None:
        receiver = google_oauth.LoopbackReceiver()
        _, port = receiver.address
        with pytest.raises(AuthenticationError, match="No sign-in response"):
            receiver.wait("giusto", timeout=_SHORT)
        with (
            pytest.raises(ConnectionRefusedError),
            socket.create_connection(("127.0.0.1", port), timeout=1),
        ):
            pass

    # criterio: 10-C10
    def test_request_without_code_is_ignored_with_404(self) -> None:
        browser = FakeBrowser(before=("/favicon.ico",))
        with google_oauth.LoopbackReceiver() as receiver:
            browser(_auth_url(receiver, "giusto"))
            assert receiver.wait("giusto", timeout=5) == AUTH_CODE
        browser.join()
        assert [status for status, _ in browser.pages] == [404, 200]

    # criterio: 10-C10
    def test_second_connection_refused_after_first_response(self) -> None:
        browser = FakeBrowser(after=("/?code=altro&state=giusto",))
        receiver = google_oauth.LoopbackReceiver()
        browser(_auth_url(receiver, "giusto"))
        assert receiver.wait("giusto", timeout=5) == AUTH_CODE
        browser.join()
        assert browser.refused_after == [True]

    # criterio: 10-C36
    @pytest.mark.parametrize(
        ("query", "ok"),
        [
            ({"code": AUTH_CODE, "state": "giusto"}, True),
            ({"code": AUTH_CODE, "state": "sbagliato"}, False),
            ({"error": "access_denied", "state": "giusto"}, False),
        ],
    )
    def test_result_page_has_no_secrets_and_nothing_is_logged(
        self, capfd: pytest.CaptureFixture[str], query: dict[str, str], ok: bool
    ) -> None:
        browser = FakeBrowser(query=query)
        with google_oauth.LoopbackReceiver() as receiver:
            browser(_auth_url(receiver, "giusto"))
            try:
                receiver.wait("giusto", timeout=5)
            except AuthenticationError:
                assert not ok
        browser.join()
        _status, page = browser.pages[-1]
        expected = "Sign-in complete" if ok else "Sign-in failed"
        assert expected in page
        for value in (AUTH_CODE, "giusto", "sbagliato", "access_denied"):
            assert value not in page
        out, err = capfd.readouterr()
        assert out == ""
        assert err == ""


class _RecordingHooks:
    def __init__(self) -> None:
        self.errors: list[BaseException] = []
        self.requests: list[object] = []

    def on_request(self, req: object) -> None:
        self.requests.append(req)

    def on_response(self, resp: object) -> None:
        return

    def on_error(self, exc: BaseException) -> None:
        self.errors.append(exc)


@pytest.fixture
def hooks() -> _RecordingHooks:
    return _RecordingHooks()


@pytest.fixture
def transport(hooks: _RecordingHooks) -> Iterator[HttpTransport]:
    with HttpTransport("https://oauth2.googleapis.com", hooks=hooks) as t:
        yield t


@pytest.fixture
def google_mock() -> Iterator[respx.MockRouter]:
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as router:
        yield router


def _form(route: respx.Route) -> dict[str, str]:
    return dict(urllib.parse.parse_qsl(route.calls[0].request.content.decode("ascii")))


class TestExchangeCode:
    # criterio: 10-C20
    def test_sends_form_and_returns_tokens(
        self, transport: HttpTransport, google_mock: respx.MockRouter
    ) -> None:
        route = google_mock.post(google_oauth.TOKEN_URL).mock(return_value=token_response())
        tokens = google_oauth.exchange_code(
            transport,
            code=AUTH_CODE,
            verifier="verificatore",
            client_id=CLIENT_ID,
            client_secret=CLIENT_SECRET,
            redirect_uri="http://127.0.0.1:5555",
        )
        assert tokens.access_token == ACCESS_TOKEN
        assert tokens.refresh_token == REFRESH_TOKEN
        assert _form(route) == {
            "grant_type": "authorization_code",
            "code": AUTH_CODE,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "redirect_uri": "http://127.0.0.1:5555",
            "code_verifier": "verificatore",
        }
        assert route.call_count == 1
        assert ACCESS_TOKEN not in repr(tokens)
        assert REFRESH_TOKEN not in repr(tokens)

    # criterio: 10-C09
    def test_missing_refresh_token(
        self, transport: HttpTransport, google_mock: respx.MockRouter
    ) -> None:
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=token_response(refresh_token=None)
        )
        with pytest.raises(AuthenticationError, match="refresh token"):
            google_oauth.exchange_code(
                transport,
                code=AUTH_CODE,
                verifier="v",
                client_id=CLIENT_ID,
                client_secret=CLIENT_SECRET,
                redirect_uri="http://127.0.0.1:1",
            )

    # criterio: 10-C20
    def test_invalid_client(
        self, transport: HttpTransport, google_mock: respx.MockRouter, hooks: _RecordingHooks
    ) -> None:
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=error_response("invalid_client", status=401)
        )
        with pytest.raises(AuthenticationError, match="--replace-client-secret") as info:
            google_oauth.exchange_code(
                transport,
                code=AUTH_CODE,
                verifier="v",
                client_id=CLIENT_ID,
                client_secret=CLIENT_SECRET,
                redirect_uri="http://127.0.0.1:1",
                hints=PYNTERACTA_LOGIN_HINTS,
            )
        assert hooks.errors == [info.value]


class TestRefreshAccessToken:
    # criterio: 10-C20
    def test_sends_refresh_grant(
        self, transport: HttpTransport, google_mock: respx.MockRouter
    ) -> None:
        route = google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=token_response(refresh_token=None)
        )
        tokens = google_oauth.refresh_access_token(
            transport,
            refresh_token=REFRESH_TOKEN,
            client_id=CLIENT_ID,
            client_secret=CLIENT_SECRET,
        )
        assert tokens.access_token == ACCESS_TOKEN
        assert tokens.refresh_token is None
        assert _form(route) == {
            "grant_type": "refresh_token",
            "refresh_token": REFRESH_TOKEN,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        }

    # criterio: 10-C20, 10-C21
    @pytest.mark.parametrize(
        ("error", "status", "fragment"),
        [
            ("invalid_grant", 400, "auth login --google"),
            ("invalid_client", 401, "--replace-client-secret"),
            ("unsupported_grant_type", 400, "unsupported_grant_type"),
        ],
    )
    @pytest.mark.usefixtures("fresh_loggers")
    def test_oauth_errors(  # noqa: PLR0913, PLR0917
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        hooks: _RecordingHooks,
        error: str,
        status: int,
        fragment: str,
    ) -> None:
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=error_response(error, status=status, description="Bad Request")
        )
        with capture_logs() as logs, pytest.raises(AuthenticationError) as info:
            google_oauth.refresh_access_token(
                transport,
                refresh_token=REFRESH_TOKEN,
                client_id=CLIENT_ID,
                client_secret="s",
                hints=PYNTERACTA_LOGIN_HINTS,
            )
        assert fragment in str(info.value)
        assert error in str(info.value)
        assert info.value.status_code == status
        assert info.value.request_url == google_oauth.TOKEN_URL
        assert info.value.response_body == {"error": error, "error_description": "Bad Request"}
        assert hooks.errors == [info.value]
        events = [e for e in logs if e["event"] == "google.token_error"]
        assert events == [{"event": "google.token_error", "error": error, "log_level": "warning"}]

    # criterio: 10-C21
    def test_server_error_without_body(
        self, transport: HttpTransport, google_mock: respx.MockRouter
    ) -> None:
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=httpx.Response(500, json={"refresh_token": REFRESH_TOKEN})
        )
        with pytest.raises(ServerError) as info:
            google_oauth.refresh_access_token(
                transport, refresh_token=REFRESH_TOKEN, client_id=CLIENT_ID, client_secret="s"
            )
        assert info.value.response_body is None
        assert REFRESH_TOKEN not in str(info.value)

    # criterio: 10-C21
    @pytest.mark.parametrize("status", [200, 400])
    def test_non_json_body(
        self, transport: HttpTransport, google_mock: respx.MockRouter, status: int
    ) -> None:
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=httpx.Response(status, text=f"<html>{REFRESH_TOKEN}</html>")
        )
        with pytest.raises(AuthenticationError, match="Unexpected response") as info:
            google_oauth.refresh_access_token(
                transport, refresh_token=REFRESH_TOKEN, client_id=CLIENT_ID, client_secret="s"
            )
        assert info.value.response_body is None

    # criterio: 10-C21
    @pytest.mark.parametrize(
        "exc", [httpx.ConnectTimeout("timeout"), httpx.ConnectError("refused")]
    )
    def test_network_error_single_request(
        self, transport: HttpTransport, google_mock: respx.MockRouter, exc: Exception
    ) -> None:
        route = google_mock.post(google_oauth.TOKEN_URL).mock(side_effect=exc)
        with pytest.raises(TransportError):
            google_oauth.refresh_access_token(
                transport, refresh_token=REFRESH_TOKEN, client_id=CLIENT_ID, client_secret="s"
            )
        assert route.call_count == 1


class TestFetchEmail:
    def test_bearer_and_email(
        self, transport: HttpTransport, google_mock: respx.MockRouter
    ) -> None:
        route = google_mock.get(google_oauth.USERINFO_URL).mock(return_value=userinfo_response())
        assert google_oauth.fetch_email(transport, ACCESS_TOKEN) == EMAIL
        assert route.calls[0].request.headers["Authorization"] == f"Bearer {ACCESS_TOKEN}"

    @pytest.mark.parametrize(
        "response",
        [userinfo_response(None), httpx.Response(401, json={}), httpx.Response(200, text="x")],
    )
    def test_missing_email_is_none(
        self, transport: HttpTransport, google_mock: respx.MockRouter, response: httpx.Response
    ) -> None:
        google_mock.get(google_oauth.USERINFO_URL).mock(return_value=response)
        assert google_oauth.fetch_email(transport, ACCESS_TOKEN) is None


class TestRevoke:
    def test_sends_token(self, transport: HttpTransport, google_mock: respx.MockRouter) -> None:
        route = google_mock.post(google_oauth.REVOKE_URL).mock(return_value=httpx.Response(200))
        google_oauth.revoke(transport, REFRESH_TOKEN)
        assert _form(route) == {"token": REFRESH_TOKEN}

    def test_already_invalid_token_is_success(
        self, transport: HttpTransport, google_mock: respx.MockRouter
    ) -> None:
        google_mock.post(google_oauth.REVOKE_URL).mock(return_value=error_response("invalid_token"))
        google_oauth.revoke(transport, REFRESH_TOKEN)

    def test_server_error(self, transport: HttpTransport, google_mock: respx.MockRouter) -> None:
        google_mock.post(google_oauth.REVOKE_URL).mock(return_value=httpx.Response(503))
        with pytest.raises(ServerError):
            google_oauth.revoke(transport, REFRESH_TOKEN)


# ---------------------------------------------------------------------------
# Suggerimenti di chi chiama e risposta del token endpoint (spec 19)
# ---------------------------------------------------------------------------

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
)
_GRANT_PROBLEM = "Google rejected the saved session (invalid_grant)"
_CLIENT_PROBLEM = "Google rejected the OAuth client (invalid_client)"


def _exchange(transport: HttpTransport, hints: google_oauth.LoginHints | None) -> object:
    return google_oauth.exchange_code(
        transport,
        code=AUTH_CODE,
        verifier="v",
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        redirect_uri="http://127.0.0.1:1",
        hints=hints,
    )


def _refresh(transport: HttpTransport, hints: google_oauth.LoginHints | None) -> object:
    return google_oauth.refresh_access_token(
        transport,
        refresh_token=REFRESH_TOKEN,
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        hints=hints,
    )


def _revoke(transport: HttpTransport, hints: google_oauth.LoginHints | None) -> object:
    return google_oauth.revoke(transport, REFRESH_TOKEN, hints=hints)


_CALLS = {"exchange": _exchange, "refresh": _refresh, "revoke": _revoke}


class TestCallerHints:
    def test_login_hints_are_optional_and_frozen(self) -> None:
        hints = google_oauth.LoginHints()
        assert (hints.login, hints.replace_secret, hints.install_keyring, hints.no_keychain) == (
            None,
            None,
            None,
            None,
        )
        with pytest.raises(AttributeError):
            hints.login = "x"  # type: ignore[misc]

    # criterio: 19-C20
    @pytest.mark.parametrize("call", ["exchange", "refresh", "revoke"])
    @pytest.mark.parametrize(
        ("error", "status", "expected"),
        [
            ("invalid_grant", 400, f"{_GRANT_PROBLEM}: run `example login` again."),
            (
                "invalid_client",
                401,
                f"{_CLIENT_PROBLEM}: run `example login --new-secret` with the current "
                "client secret.",
            ),
        ],
    )
    def test_messages_carry_the_caller_hint(  # noqa: PLR0913, PLR0917
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        hooks: _RecordingHooks,
        call: str,
        error: str,
        status: int,
        expected: str,
    ) -> None:
        url = google_oauth.REVOKE_URL if call == "revoke" else google_oauth.TOKEN_URL
        google_mock.post(url).mock(return_value=error_response(error, status=status))
        with pytest.raises(AuthenticationError) as info:
            _CALLS[call](transport, CALLER_HINTS)
        message = info.value.args[0]
        assert message == expected
        assert not any(text in message for text in PYNTERACTA_TEXTS)
        assert hooks.errors == [info.value]

    # criterio: 19-C20
    @pytest.mark.parametrize("call", ["exchange", "refresh", "revoke"])
    @pytest.mark.parametrize("hints", [None, google_oauth.LoginHints()], ids=["none", "empty"])
    @pytest.mark.parametrize(
        ("error", "status", "expected"),
        [
            ("invalid_grant", 400, f"{_GRANT_PROBLEM}."),
            ("invalid_client", 401, f"{_CLIENT_PROBLEM}."),
        ],
    )
    def test_messages_without_hints_name_no_command(  # noqa: PLR0913, PLR0917
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        call: str,
        hints: google_oauth.LoginHints | None,
        error: str,
        status: int,
        expected: str,
    ) -> None:
        url = google_oauth.REVOKE_URL if call == "revoke" else google_oauth.TOKEN_URL
        google_mock.post(url).mock(return_value=error_response(error, status=status))
        with pytest.raises(AuthenticationError) as info:
            _CALLS[call](transport, hints)
        message = info.value.args[0]
        assert message == expected
        assert not any(text in message for text in PYNTERACTA_TEXTS)


class TestGrantedScopeAndLifetime:
    # criterio: 19-C04
    def test_exchange_and_refresh_report_scope_and_lifetime(
        self, transport: HttpTransport, google_mock: respx.MockRouter
    ) -> None:
        google_mock.post(google_oauth.TOKEN_URL).mock(return_value=token_response())
        for tokens in (_exchange(transport, None), _refresh(transport, None)):
            assert isinstance(tokens, google_oauth.GoogleTokens)
            # Così come li scrive Google, senza traduzione.
            assert tokens.scope == GRANTED_SCOPE
            assert tokens.expires_in == EXPIRES_IN

    # criterio: 19-C04
    @pytest.mark.parametrize(
        ("scope", "expires_in"),
        [
            (None, None),
            ("", "3599"),
            (["email"], 3599.5),
            (7, True),
            (None, 0),
            (None, -5),
        ],
        ids=["absent", "empty-and-text", "list-and-float", "number-and-bool", "zero", "negative"],
    )
    def test_absent_or_malformed_fields_are_none(
        self,
        transport: HttpTransport,
        google_mock: respx.MockRouter,
        scope: object,
        expires_in: object,
    ) -> None:
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=token_response(scope=scope, expires_in=expires_in)
        )
        tokens = _refresh(transport, None)
        assert isinstance(tokens, google_oauth.GoogleTokens)
        assert tokens.access_token == ACCESS_TOKEN
        assert tokens.scope is None
        assert tokens.expires_in is None

    # criterio: 19-C05
    def test_repr_has_no_token(self) -> None:
        tokens = google_oauth.GoogleTokens(
            access_token=ACCESS_TOKEN,
            refresh_token=REFRESH_TOKEN,
            scope=GRANTED_SCOPE,
            expires_in=EXPIRES_IN,
        )
        assert ACCESS_TOKEN not in repr(tokens)
        assert REFRESH_TOKEN not in repr(tokens)
        assert google_oauth.GoogleTokens(access_token=ACCESS_TOKEN).scope is None


# ---------------------------------------------------------------------------
# Indirizzo di ritorno incollato: login senza browser sulla stessa macchina (spec 19)
# ---------------------------------------------------------------------------

REDIRECT = "http://127.0.0.1:53124"
S_PASTED_CODE = "4/sentinel-pasted-code"
S_PASTED_STATE = "sentinel-STATE-0123456789"
S_OTHER_STATE = "sentinel-OTHER-state-987"

# (caso, indirizzo incollato, frammento del motivo)
_REJECTED = [
    (
        "state-mismatch",
        pasted_redirect(REDIRECT, code=S_PASTED_CODE, state=S_OTHER_STATE),
        "state mismatch",
    ),
    ("state-missing", pasted_redirect(REDIRECT, code=S_PASTED_CODE), "state mismatch"),
    (
        "access-denied",
        pasted_redirect(REDIRECT, code=None, state=S_PASTED_STATE, error="access_denied"),
        "Google sign-in failed: access_denied.",
    ),
    (
        "other-error",
        pasted_redirect(REDIRECT, code=None, state=S_PASTED_STATE, error="server_error"),
        "Google sign-in failed: server_error.",
    ),
    (
        "unsafe-error",
        pasted_redirect(REDIRECT, code=None, state=S_PASTED_STATE, error=S_PASTED_CODE),
        "Google sign-in failed: unknown_error.",
    ),
    (
        "code-missing",
        pasted_redirect(REDIRECT, code=None, state=S_PASTED_STATE),
        "no authorization code",
    ),
    (
        "code-empty",
        f"{REDIRECT}/?state={S_PASTED_STATE}&code=",
        "no authorization code",
    ),
    ("free-text", f"please use {S_PASTED_CODE} and {S_PASTED_STATE}", "not the sign-in redirect"),
    ("only-the-code", S_PASTED_CODE, "not the sign-in redirect"),
    ("empty", "", "not the sign-in redirect"),
    (
        "https-scheme",
        pasted_redirect(
            REDIRECT.replace("http://", "https://"), code=S_PASTED_CODE, state=S_PASTED_STATE
        ),
        "not the sign-in redirect",
    ),
    (
        "localhost-host",
        pasted_redirect(
            REDIRECT.replace("127.0.0.1", "localhost"), code=S_PASTED_CODE, state=S_PASTED_STATE
        ),
        "not the sign-in redirect",
    ),
    (
        "other-port",
        pasted_redirect("http://127.0.0.1:53125", code=S_PASTED_CODE, state=S_PASTED_STATE),
        "not the sign-in redirect",
    ),
    (
        "no-port",
        pasted_redirect("http://127.0.0.1", code=S_PASTED_CODE, state=S_PASTED_STATE),
        "not the sign-in redirect",
    ),
    (
        "other-path",
        pasted_redirect(f"{REDIRECT}/callback", code=S_PASTED_CODE, state=S_PASTED_STATE),
        "not the sign-in redirect",
    ),
    (
        "broken-address",
        f"http://[::1/?code={S_PASTED_CODE}&state={S_PASTED_STATE}",
        "not the sign-in redirect",
    ),
    (
        "non-ascii-state",
        f"{REDIRECT}/?code={S_PASTED_CODE}&state=st%C3%A0to-{S_OTHER_STATE}",
        "state mismatch",
    ),
]


class TestReadRedirectUrl:
    # criterio: 19-C16
    def test_returns_the_code(self) -> None:
        pasted = pasted_redirect(REDIRECT, code=S_PASTED_CODE, state=S_PASTED_STATE)
        code = google_oauth.read_redirect_url(pasted, redirect_uri=REDIRECT, state=S_PASTED_STATE)
        assert code == S_PASTED_CODE

    def test_address_without_trailing_slash(self) -> None:
        pasted = f"{REDIRECT}?code={S_PASTED_CODE}&state={S_PASTED_STATE}"
        code = google_oauth.read_redirect_url(pasted, redirect_uri=REDIRECT, state=S_PASTED_STATE)
        assert code == S_PASTED_CODE

    # criterio: 19-C16, 19-C17
    @pytest.mark.parametrize(
        ("pasted", "reason"),
        [(pasted, reason) for _name, pasted, reason in _REJECTED],
        ids=[name for name, _pasted, _reason in _REJECTED],
    )
    @pytest.mark.usefixtures("fresh_loggers")
    def test_rejected_address(
        self, google_mock: respx.MockRouter, pasted: str, reason: str
    ) -> None:
        with capture_logs() as logs, pytest.raises(AuthenticationError) as info:
            google_oauth.read_redirect_url(pasted, redirect_uri=REDIRECT, state=S_PASTED_STATE)
        # Il motivo c'è, e nessuna richiesta è partita verso Google.
        assert reason in info.value.args[0]
        assert google_mock.calls.call_count == 0
        # Né l'indirizzo né il codice né lo state: nel messaggio, nella catena, nei log.
        assert info.value.__cause__ is None
        assert info.value.__context__ is None
        seen = f"{info.value!s} {info.value!r} {info.value.args!r} {logs!r}"
        for secret in (S_PASTED_CODE, S_PASTED_STATE, S_OTHER_STATE):
            assert secret not in seen
        if pasted:
            assert pasted not in seen
        assert logs == []

    # criterio: 19-C16, 19-C17
    @pytest.mark.parametrize(
        "error",
        ["access_denied\n", "access_denied\r\n", "\naccess_denied", "access denied"],
        ids=["newline", "crlf", "leading-newline", "space"],
    )
    def test_error_that_is_not_a_plain_code_is_unknown(self, error: str) -> None:
        # Il codice d'errore è riportato solo se ha per intero la forma di un codice OAuth: un
        # a capo in fondo non passa, e il messaggio resta su una riga.
        query = urllib.parse.urlencode({"state": S_PASTED_STATE, "error": error})
        with pytest.raises(AuthenticationError) as info:
            google_oauth.read_redirect_url(
                f"{REDIRECT}/?{query}", redirect_uri=REDIRECT, state=S_PASTED_STATE
            )
        assert info.value.args[0] == "Google sign-in failed: unknown_error."

    # criterio: 19-C16
    @pytest.mark.parametrize(
        "query",
        [f"code={S_PASTED_CODE}", f"code={S_PASTED_CODE}&state=", f"code={S_PASTED_CODE}&state=++"],
        ids=["no-state", "empty-state", "blank-state"],
    )
    @pytest.mark.parametrize("expected", ["", "  "], ids=["empty", "spaces"])
    def test_empty_expected_state_never_matches(
        self, google_mock: respx.MockRouter, query: str, expected: str
    ) -> None:
        # Uno state atteso vuoto è un errore di chi chiama: non deve far passare un indirizzo
        # senza state.
        with pytest.raises(AuthenticationError) as info:
            google_oauth.read_redirect_url(
                f"{REDIRECT}/?{query}", redirect_uri=REDIRECT, state=expected
            )
        assert "state mismatch" in info.value.args[0]
        assert S_PASTED_CODE not in f"{info.value!s} {info.value!r}"
        assert google_mock.calls.call_count == 0

    # criterio: 19-C18
    @pytest.mark.parametrize(
        "around",
        [("  ", "  "), ("\n", "\n"), ("\t", "\r\n"), (" \n\t ", "\n\n")],
        ids=["spaces", "newlines", "tab-and-crlf", "mixed"],
    )
    def test_surrounding_whitespace_is_ignored(self, around: tuple[str, str]) -> None:
        pasted = pasted_redirect(REDIRECT, code=S_PASTED_CODE, state=S_PASTED_STATE)
        before, after = around
        code = google_oauth.read_redirect_url(
            f"{before}{pasted}{after}", redirect_uri=REDIRECT, state=S_PASTED_STATE
        )
        assert code == S_PASTED_CODE

    # criterio: 19-C18
    def test_whitespace_around_a_rejected_address_changes_nothing(self) -> None:
        pasted = pasted_redirect(REDIRECT, code=S_PASTED_CODE, state=S_OTHER_STATE)
        messages = []
        for text in (pasted, f"  {pasted}\n"):
            with pytest.raises(AuthenticationError) as info:
                google_oauth.read_redirect_url(text, redirect_uri=REDIRECT, state=S_PASTED_STATE)
            messages.append(info.value.args[0])
        assert messages[0] == messages[1]


class TestLoopbackRedirectUri:
    def test_random_port_in_the_dynamic_range(self) -> None:
        ports = set()
        for _ in range(50):
            uri = google_oauth.loopback_redirect_uri()
            match = re.fullmatch(r"http://127\.0\.0\.1:(\d+)", uri)
            assert match is not None
            ports.add(int(match.group(1)))
        assert all(49152 <= port <= 65535 for port in ports)  # noqa: PLR2004
        assert len(ports) > 1

    def test_port_given_by_the_caller(self) -> None:
        assert google_oauth.loopback_redirect_uri(53124) == REDIRECT

    @pytest.mark.parametrize("port", [1, 65535], ids=["lowest", "highest"])
    def test_port_at_the_edges_of_the_range(self, port: int) -> None:
        assert google_oauth.loopback_redirect_uri(port) == f"http://127.0.0.1:{port}"

    @pytest.mark.parametrize(
        "port",
        [0, -1, 65536, 100000, True, "8080", 8080.0],
        ids=["zero", "negative", "above", "far-above", "bool", "str", "float"],
    )
    def test_invalid_port_is_refused(self, port: Any) -> None:
        with pytest.raises(ConfigurationError, match="Invalid loopback port"):
            google_oauth.loopback_redirect_uri(port)

    def test_same_shape_as_the_listener(self) -> None:
        with google_oauth.LoopbackReceiver() as receiver:
            port = receiver.address[1]
            assert google_oauth.loopback_redirect_uri(port) == receiver.redirect_uri

    def test_listener_treats_a_non_ascii_state_as_a_mismatch(self) -> None:
        # Il confronto dello state è condiviso con l'indirizzo incollato e lavora sui byte: uno
        # state con caratteri non ASCII è uno state diverso, non un errore del gestore.
        browser = FakeBrowser(query={"code": AUTH_CODE, "state": "stàto"})
        with google_oauth.LoopbackReceiver() as receiver:
            browser(_auth_url(receiver, "giusto"))
            with pytest.raises(AuthenticationError, match="state"):
                receiver.wait("giusto", timeout=5)
        browser.join()


# ---------------------------------------------------------------------------
# Trasporto per gli endpoint di Google (spec 19)
# ---------------------------------------------------------------------------


def _call_every_endpoint(t: HttpTransport, router: respx.MockRouter) -> list[httpx.Request]:
    """Scambio, rinnovo, userinfo e revoca con ``t``; restituisce le richieste partite."""
    router.post(google_oauth.TOKEN_URL).mock(return_value=token_response())
    router.get(google_oauth.USERINFO_URL).mock(return_value=userinfo_response())
    router.post(google_oauth.REVOKE_URL).mock(return_value=httpx.Response(200))
    _exchange(t, None)
    _refresh(t, None)
    google_oauth.fetch_email(t, ACCESS_TOKEN)
    google_oauth.revoke(t, REFRESH_TOKEN)
    return [call.request for call in router.calls]


class TestGoogleTransport:
    # criterio: 19-C22
    def test_user_agent_of_the_caller(self, google_mock: respx.MockRouter) -> None:
        with google_oauth.google_transport(user_agent="dtm-example/0.0") as t:
            requests = _call_every_endpoint(t, google_mock)
        assert [str(r.url) for r in requests] == [
            google_oauth.TOKEN_URL,
            google_oauth.TOKEN_URL,
            google_oauth.USERINFO_URL,
            google_oauth.REVOKE_URL,
        ]
        assert [r.headers["User-Agent"] for r in requests] == ["dtm-example/0.0"] * 4

    # criterio: 19-C22
    def test_default_user_agent_is_pynteracta(self, google_mock: respx.MockRouter) -> None:
        with google_oauth.google_transport() as t:
            requests = _call_every_endpoint(t, google_mock)
        agents = {r.headers["User-Agent"] for r in requests}
        assert len(agents) == 1
        assert agents.pop().startswith(f"pynteracta/{pynteracta.__version__}")

    # criterio: 19-C22
    def test_no_interacta_token_is_ever_sent(self, google_mock: respx.MockRouter) -> None:
        with google_oauth.google_transport(user_agent="dtm-example/0.0") as t:
            requests = _call_every_endpoint(t, google_mock)
        authorization = [r.headers.get("Authorization") for r in requests]
        # Solo userinfo porta un token, ed è l'access token Google passato da chi chiama.
        assert authorization == [None, None, f"Bearer {ACCESS_TOKEN}", None]

    def test_closes_with_the_context_manager(self) -> None:
        with google_oauth.google_transport() as t:
            assert isinstance(t, HttpTransport)
            assert not t._client.is_closed
        assert t._client.is_closed

    # I proxy di log nuovi e capture_logs tengono gli eventi di audit dentro questo test: senza,
    # il logger dell'audit resterebbe legato alla configurazione di qui per i test successivi.
    @pytest.mark.usefixtures("fresh_loggers")
    def test_timeout_hooks_and_audit_of_the_caller(
        self, google_mock: respx.MockRouter, hooks: _RecordingHooks
    ) -> None:
        with (
            capture_logs() as logs,
            google_oauth.google_transport(
                timeout=7.5, hooks=hooks, audit=True, audit_bodies=True
            ) as t,
        ):
            assert t._client.timeout == httpx.Timeout(7.5)
            assert (t._audit, t._audit_bodies) == (True, True)
            _call_every_endpoint(t, google_mock)
        assert len(hooks.requests) == 4  # noqa: PLR2004
        assert len([e for e in logs if e["event"] == "audit.request"]) == 4  # noqa: PLR2004
        with google_oauth.google_transport() as t:
            assert t._client.timeout == httpx.Timeout(30.0)
            assert (t._audit, t._audit_bodies) == (False, False)

    def test_base_address_is_shared_with_the_profile_login(self) -> None:
        assert google_oauth.GOOGLE_OAUTH_BASE == "https://oauth2.googleapis.com"
        assert google_login.GOOGLE_OAUTH_BASE == google_oauth.GOOGLE_OAUTH_BASE


S_FILE_SECRET = "GOCSPX-sentinel-file-secret"
S_FILE_PROJECT = "sentinel-file-project"


def _no_file_content(err: BaseException) -> None:
    """Il messaggio e la catena dell'eccezione non portano il contenuto del file."""
    assert err.__cause__ is None
    assert err.__context__ is None
    for text in (str(err), repr(err), repr(err.args)):
        assert S_FILE_SECRET not in text
        assert S_FILE_PROJECT not in text
        assert CLIENT_ID not in text


class TestReadClientFile:
    # criterio: 10-C42
    def test_desktop_client(self, tmp_path: Path) -> None:
        path = write_client_file(tmp_path / "client.json")
        client = google_oauth.read_client_file(path)
        assert client.client_id == CLIENT_ID
        assert client.client_secret == CLIENT_SECRET
        assert CLIENT_SECRET not in repr(client)

    # criterio: 10-C42
    def test_accepts_str_path(self, tmp_path: Path) -> None:
        path = write_client_file(tmp_path / "client.json")
        assert google_oauth.read_client_file(str(path)).client_id == CLIENT_ID

    # criterio: 10-C43
    @pytest.mark.parametrize(
        ("content", "reason"),
        [
            (None, "Cannot read the OAuth client file"),
            ('{"installed": {"client_secret": "GOCSPX-sentinel-file-secret", ', "not valid JSON"),
            ('["GOCSPX-sentinel-file-secret"]', '"Desktop app"'),
            ("web", '"Desktop app"'),
            ("no_id", "no client_id"),
            ("no_secret", "no client_secret"),
            ("empty_secret", "no client_secret"),
            ('{"installed": "GOCSPX-sentinel-file-secret"}', '"Desktop app"'),
        ],
    )
    def test_invalid_file(self, tmp_path: Path, content: str | None, reason: str) -> None:
        path = tmp_path / "client.json"
        cases = {
            "web": {"section": "web"},
            "no_id": {"client_id": None},
            "no_secret": {"client_secret": None},
            "empty_secret": {"client_secret": ""},
        }
        if content in cases:
            kwargs: dict[str, object] = {
                "client_secret": S_FILE_SECRET,
                "project_id": S_FILE_PROJECT,
            }
            kwargs.update(cases[content])
            write_client_file(path, **kwargs)
        elif content is not None:
            path.write_text(content, encoding="utf-8")
        with pytest.raises(ConfigurationError, match=re.escape(reason)) as info:
            google_oauth.read_client_file(path)
        _no_file_content(info.value)

    # criterio: 10-C43
    def test_wrong_types_are_rejected(self, tmp_path: Path) -> None:
        path = tmp_path / "client.json"
        path.write_text(
            json.dumps({"installed": {"client_id": 123, "client_secret": S_FILE_SECRET}}),
            encoding="utf-8",
        )
        with pytest.raises(ConfigurationError, match="no client_id") as info:
            google_oauth.read_client_file(path)
        _no_file_content(info.value)

    # criterio: 10-C43
    def test_not_logged(self, tmp_path: Path) -> None:
        path = tmp_path / "client.json"
        write_client_file(path, section="web", client_secret=S_FILE_SECRET)
        with capture_logs() as logs, pytest.raises(ConfigurationError):
            google_oauth.read_client_file(path)
        assert S_FILE_SECRET not in repr(logs)
