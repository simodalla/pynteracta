# SPDX-License-Identifier: Apache-2.0
"""Test della superficie pubblica del login Google: sessione, login, stato, logout (spec 10)."""

from __future__ import annotations

import io
import json
import logging
import sys
import urllib.parse
import webbrowser
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import jwt
import pytest
import respx
import structlog
from api_helpers import load_payload
from google_fakes import (
    ACCESS_TOKEN,
    API_BASE,
    BASE,
    CLIENT_ID,
    CLIENT_SECRET,
    EMAIL,
    LOGIN_AT,
    REFRESH_TOKEN,
    FakeBrowser,
    MemoryKeychain,
    error_response,
    save_session,
    token_response,
    userinfo_response,
    write_client_file,
)
from structlog.testing import capture_logs

from pynteracta import google_login, google_oauth
from pynteracta.auth import (
    CachedToken,
    FileTokenCache,
    build_cache_key,
    load_service_account_key,
)
from pynteracta.config import Profile, load_config
from pynteracta.exceptions import (
    AuthenticationError,
    ConfigurationError,
    InteractaError,
    TransportError,
)
from pynteracta.keychain import client_secret_entry, session_entry
from pynteracta.logging import setup_default_logging
from pynteracta.transport import HttpTransport


def _profile(**kwargs: object) -> Profile:
    data: dict[str, object] = {
        "base_url": BASE,
        "auth_method": "google_oauth2",
        "google_client_id": CLIENT_ID,
        "token_cache": "memory",
    }
    data.update(kwargs)
    return Profile.model_validate(data)


@pytest.fixture
def google_transport() -> Iterator[HttpTransport]:
    with HttpTransport("https://oauth2.googleapis.com") as t:
        yield t


@pytest.fixture
def google_mock() -> Iterator[respx.MockRouter]:
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as router:
        yield router


def _form(call: respx.models.Call) -> dict[str, str]:
    return dict(urllib.parse.parse_qsl(call.request.content.decode("ascii")))


class TestSessionTokenProvider:
    # criterio: 10-C19
    def test_returns_access_token_after_one_call(
        self,
        memory_keychain: MemoryKeychain,
        google_transport: HttpTransport,
        google_mock: respx.MockRouter,
    ) -> None:
        save_session(memory_keychain)
        route = google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=token_response(refresh_token=None)
        )
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        assert provider() == ACCESS_TOKEN
        assert route.call_count == 1
        assert _form(route.calls[0])["refresh_token"] == REFRESH_TOKEN
        assert _form(route.calls[0])["client_secret"] == CLIENT_SECRET

    # criterio: 10-C19
    def test_missing_session_at_construction(
        self, memory_keychain: MemoryKeychain, google_transport: HttpTransport
    ) -> None:
        with pytest.raises(AuthenticationError, match="auth login --google"):
            google_login.session_token_provider(_profile(), "default", google_transport)

    # criterio: 10-C19
    @pytest.mark.parametrize("missing", ["session", "secret"])
    def test_missing_entry_at_call(
        self,
        memory_keychain: MemoryKeychain,
        google_transport: HttpTransport,
        google_mock: respx.MockRouter,
        missing: str,
    ) -> None:
        entry = save_session(memory_keychain)
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        memory_keychain.delete(entry if missing == "session" else client_secret_entry(CLIENT_ID))
        with pytest.raises(AuthenticationError, match="auth login --google"):
            provider()

    # criterio: 10-C19
    def test_invalid_grant_keeps_entry(
        self,
        memory_keychain: MemoryKeychain,
        google_transport: HttpTransport,
        google_mock: respx.MockRouter,
    ) -> None:
        entry = save_session(memory_keychain)
        before = memory_keychain.get(entry)
        google_mock.post(google_oauth.TOKEN_URL).mock(return_value=error_response("invalid_grant"))
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        with pytest.raises(AuthenticationError, match="auth login --google"):
            provider()
        assert memory_keychain.get(entry) == before

    # criterio: 10-C20
    def test_invalid_client(
        self,
        memory_keychain: MemoryKeychain,
        google_transport: HttpTransport,
        google_mock: respx.MockRouter,
    ) -> None:
        save_session(memory_keychain)
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=error_response("invalid_client", status=401)
        )
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        with pytest.raises(AuthenticationError, match="--replace-client-secret"):
            provider()

    # criterio: 10-C21
    @pytest.mark.parametrize(
        "exc", [httpx.ConnectTimeout("timeout"), httpx.ConnectError("refused")]
    )
    def test_network_error_keeps_entry(
        self,
        memory_keychain: MemoryKeychain,
        google_transport: HttpTransport,
        google_mock: respx.MockRouter,
        exc: Exception,
    ) -> None:
        entry = save_session(memory_keychain)
        before = memory_keychain.get(entry)
        route = google_mock.post(google_oauth.TOKEN_URL).mock(side_effect=exc)
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        with pytest.raises(TransportError):
            provider()
        assert route.call_count == 1
        assert memory_keychain.get(entry) == before

    # criterio: 10-C22
    def test_rotated_refresh_token_is_saved(
        self,
        memory_keychain: MemoryKeychain,
        google_transport: HttpTransport,
        google_mock: respx.MockRouter,
    ) -> None:
        entry = save_session(memory_keychain)
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=token_response(refresh_token="1//example-rotated")
        )
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        provider()
        stored = json.loads(memory_keychain.get(entry) or "")
        assert stored == {
            "refresh_token": "1//example-rotated",
            "email": EMAIL,
            "login_at": LOGIN_AT,
        }

    # criterio: 10-C22
    def test_session_is_reread_every_call(
        self,
        memory_keychain: MemoryKeychain,
        google_transport: HttpTransport,
        google_mock: respx.MockRouter,
    ) -> None:
        save_session(memory_keychain)
        route = google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=token_response(refresh_token=None)
        )
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        provider()
        save_session(memory_keychain, refresh_token="1//example-new-login")
        provider()
        assert [_form(c)["refresh_token"] for c in route.calls] == [
            REFRESH_TOKEN,
            "1//example-new-login",
        ]

    def test_repr_has_no_secrets(
        self, memory_keychain: MemoryKeychain, google_transport: HttpTransport
    ) -> None:
        save_session(memory_keychain)
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        for secret in (REFRESH_TOKEN, CLIENT_SECRET, EMAIL):
            assert secret not in repr(provider)


# ---------------------------------------------------------------------------
# login()
# ---------------------------------------------------------------------------

EXCHANGE_URL = (
    f"{BASE}/portal/api/core/auth/create-access-token-by-google-oauth2-access-token-credentials"
)
ME_URL = f"{API_BASE}/core/auth/current-user-data"


def interacta_token(seconds: int = 3600) -> str:
    exp = int((datetime.now(tz=UTC) + timedelta(seconds=seconds)).timestamp())
    return jwt.encode({"sub": "u", "exp": exp}, "test-secret-key-0123456789abcdef", "HS256")


SA_KEY_PATH = Path(__file__).resolve().parent.parent / "fixtures" / "sa_key.json"


def _save_cached_token(tmp_path: Path, identity: str) -> None:
    """Scrive un token in cache nella voce ``identity`` del tenant di prova."""
    FileTokenCache(tmp_path / "tokens", api_base=API_BASE).save(
        build_cache_key(API_BASE, identity),
        CachedToken(
            access_token="old-identity",
            expires_at=datetime.now(tz=UTC) + timedelta(hours=1),
            obtained_at=datetime.now(tz=UTC),
        ),
    )


def write_config(
    tmp_path: Path,
    *,
    name: str = "default",
    client_id: str | None = CLIENT_ID,
    extra: str = "",
) -> Path:
    config_file = tmp_path / "config.toml"
    lines = [f'current_profile = "{name}"', "", f"[profiles.{name}]", f'base_url = "{BASE}"']
    if client_id is not None:
        lines.append(f'google_client_id = "{client_id}"')
    lines.append(f'token_cache_dir = "{tmp_path / "tokens"}"')
    config_file.write_text("\n".join(lines) + "\n" + extra, encoding="utf-8")
    return config_file


def mock_login_flow(
    router: respx.MockRouter,
    *,
    token: httpx.Response | None = None,
    userinfo: httpx.Response | None = None,
    exchange_status: int = 200,
) -> dict[str, respx.Route]:
    """Rotte di Google e di Interacta per un login completo."""
    return {
        "token": router.post(google_oauth.TOKEN_URL).mock(return_value=token or token_response()),
        "userinfo": router.get(google_oauth.USERINFO_URL).mock(
            return_value=userinfo or userinfo_response()
        ),
        "exchange": router.post(EXCHANGE_URL).mock(
            return_value=httpx.Response(exchange_status, json={"accessToken": interacta_token()})
        ),
        "me": router.get(ME_URL).mock(
            return_value=httpx.Response(200, json=load_payload("current_user_data_response.json"))
        ),
    }


@pytest.fixture
def browser(monkeypatch: pytest.MonkeyPatch) -> FakeBrowser:
    fake = FakeBrowser()
    monkeypatch.setattr(webbrowser, "open", fake)
    return fake


def _state(config_file: Path, kc: MemoryKeychain) -> tuple[bytes | None, dict[str, str]]:
    return (config_file.read_bytes() if config_file.exists() else None, dict(kc.entries))


class TestLogin:
    # criterio: 10-C32, 10-C03
    @pytest.mark.usefixtures("fresh_loggers")
    def test_full_login_with_secret_parameter(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        routes = mock_login_flow(google_mock)
        config_file = write_config(tmp_path, client_id=None)
        # I log vanno su capture_logs: structlog non configurato stamperebbe su stdout, e qui si
        # verifica che login() di suo non scriva nulla.
        with capture_logs():
            result = google_login.login(
                config_file=config_file, client_id=CLIENT_ID, client_secret=CLIENT_SECRET
            )
        browser.join()
        assert result.profile_name == "default"
        assert result.base_url == BASE
        assert result.email == EMAIL
        assert result.user_name == "Maria Rossi"
        assert EMAIL not in repr(result)
        session = json.loads(memory_keychain.entries[session_entry(API_BASE, "default")])
        assert session["refresh_token"] == REFRESH_TOKEN
        assert session["email"] == EMAIL
        assert datetime.fromisoformat(session["login_at"]).tzinfo is not None
        assert memory_keychain.entries[client_secret_entry(CLIENT_ID)] == CLIENT_SECRET
        profile = load_config(config_file).profiles["default"]
        assert profile.auth_method == "google_oauth2"
        assert profile.google_client_id == CLIENT_ID
        assert str(profile.base_url).rstrip("/") == BASE
        token_form = dict(urllib.parse.parse_qsl(routes["token"].calls[0].request.content.decode()))
        assert token_form["client_secret"] == CLIENT_SECRET
        assert ACCESS_TOKEN.encode() in routes["exchange"].calls[0].request.content
        out, err = capsys.readouterr()
        assert (out, err) == ("", "")

    # criterio: 10-C02
    def test_on_auth_url_when_browser_fails(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        monkeypatch: pytest.MonkeyPatch,
        google_mock: respx.MockRouter,
    ) -> None:
        fake = FakeBrowser(opens=False)
        monkeypatch.setattr(webbrowser, "open", fake)
        mock_login_flow(google_mock)
        printed: list[str] = []
        google_login.login(
            config_file=write_config(tmp_path),
            client_secret=CLIENT_SECRET,
            on_auth_url=printed.append,
        )
        fake.join()
        assert printed == fake.urls

    # criterio: 10-C02
    def test_no_browser_uses_on_auth_url_only(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        mock_login_flow(google_mock)
        visitor = FakeBrowser()
        google_login.login(
            config_file=write_config(tmp_path),
            client_secret=CLIENT_SECRET,
            open_browser=False,
            on_auth_url=visitor,
        )
        visitor.join()
        assert not browser.called
        assert len(visitor.urls) == 1

    # criterio: 10-C04
    def test_missing_client_id(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        with pytest.raises(ConfigurationError, match="google_client_id"):
            google_login.login(config_file=write_config(tmp_path, client_id=None))
        assert not browser.called
        assert google_mock.calls.call_count == 0

    # criterio: 10-C04
    def test_missing_secret(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        with pytest.raises(ConfigurationError, match="client secret"):
            google_login.login(config_file=write_config(tmp_path))
        assert not browser.called
        assert google_mock.calls.call_count == 0

    # criterio: 10-C09, 10-C11
    @pytest.mark.parametrize("case", ["access_denied", "timeout", "no_refresh_token", "not_linked"])
    def test_failures_leave_everything_unchanged(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        monkeypatch: pytest.MonkeyPatch,
        google_mock: respx.MockRouter,
        case: str,
    ) -> None:
        config_file = write_config(tmp_path)
        memory_keychain.set(client_secret_entry(CLIENT_ID), "GOCSPX-example-old")
        before = _state(config_file, memory_keychain)
        fake = FakeBrowser(
            query={"error": "access_denied", "state": "x"} if case == "access_denied" else None,
            follow=case != "timeout",
        )
        monkeypatch.setattr(webbrowser, "open", fake)
        mock_login_flow(
            google_mock,
            token=token_response(refresh_token=None) if case == "no_refresh_token" else None,
            exchange_status=401 if case == "not_linked" else 200,
        )
        with pytest.raises(AuthenticationError) as info:
            google_login.login(config_file=config_file, client_secret=CLIENT_SECRET, timeout=0.5)
        fake.join()
        if case == "not_linked":
            assert "not linked to an Interacta user" in str(info.value)
            assert EMAIL not in str(info.value)
        assert _state(config_file, memory_keychain) == before

    # criterio: 10-C30
    def test_new_secret_replaces_old_only_on_success(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        memory_keychain.set(client_secret_entry(CLIENT_ID), "GOCSPX-example-A")
        routes = mock_login_flow(google_mock)
        google_login.login(config_file=write_config(tmp_path), client_secret="GOCSPX-example-B")
        browser.join()
        form = dict(urllib.parse.parse_qsl(routes["token"].calls[0].request.content.decode()))
        assert form["client_secret"] == "GOCSPX-example-B"
        assert memory_keychain.get(client_secret_entry(CLIENT_ID)) == "GOCSPX-example-B"

    # criterio: 10-C30
    def test_new_secret_not_saved_when_login_fails(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        memory_keychain.set(client_secret_entry(CLIENT_ID), "GOCSPX-example-A")
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=error_response("invalid_client", status=401)
        )
        with pytest.raises(AuthenticationError, match="--replace-client-secret"):
            google_login.login(config_file=write_config(tmp_path), client_secret="GOCSPX-example-B")
        browser.join()
        assert memory_keychain.get(client_secret_entry(CLIENT_ID)) == "GOCSPX-example-A"

    # criterio: 10-C30
    def test_replace_without_secret_is_configuration_error(
        self, tmp_path: Path, memory_keychain: MemoryKeychain, browser: FakeBrowser
    ) -> None:
        memory_keychain.set(client_secret_entry(CLIENT_ID), "GOCSPX-example-A")
        with pytest.raises(ConfigurationError, match="client secret"):
            google_login.login(config_file=write_config(tmp_path), replace_client_secret=True)
        assert not browser.called

    # criterio: 10-C31
    def test_second_profile_reuses_saved_secret(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        mock_login_flow(google_mock)
        config_file = write_config(
            tmp_path,
            extra=f'\n[profiles.cert]\nbase_url = "{BASE}"\ngoogle_client_id = "{CLIENT_ID}"\n',
        )
        google_login.login(config_file=config_file, client_secret=CLIENT_SECRET)
        browser.join()
        result = google_login.login("cert", config_file=config_file)
        browser.join()
        assert result.profile_name == "cert"
        assert session_entry(API_BASE, "cert") in memory_keychain.entries

    # criterio: 10-C23
    def test_success_clears_cached_interacta_token(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        mock_login_flow(google_mock)
        config_file = write_config(tmp_path)
        cache = FileTokenCache(tmp_path / "tokens", api_base=API_BASE)
        key = build_cache_key(API_BASE, "default")
        cache.save(
            key,
            CachedToken(
                access_token="old-identity",
                expires_at=datetime.now(tz=UTC) + timedelta(hours=1),
                obtained_at=datetime.now(tz=UTC),
            ),
        )
        google_login.login(config_file=config_file, client_secret=CLIENT_SECRET)
        browser.join()
        assert cache.load(key) is None

    # criterio: 12-C03
    def test_success_from_service_account_clears_both_entries(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        mock_login_flow(google_mock)
        config_file = write_config(tmp_path, extra=f'service_account_key = "{SA_KEY_PATH}"\n')
        _save_cached_token(tmp_path, "default")
        _save_cached_token(tmp_path, str(load_service_account_key(SA_KEY_PATH).client_id))
        google_login.login(config_file=config_file, client_secret=CLIENT_SECRET)
        browser.join()
        assert list((tmp_path / "tokens").glob("*.token.json")) == []

    # criterio: 10-C03
    def test_userinfo_without_email(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        mock_login_flow(google_mock, userinfo=userinfo_response(None))
        result = google_login.login(config_file=write_config(tmp_path), client_secret=CLIENT_SECRET)
        browser.join()
        assert result.email is None
        session = json.loads(memory_keychain.entries[session_entry(API_BASE, "default")])
        assert session["email"] is None

    def test_profile_write_failure_restores_keychain(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        config_file = write_config(tmp_path)
        old_entry = save_session(memory_keychain, refresh_token="1//example-old", secret="old")
        before = dict(memory_keychain.entries)
        mock_login_flow(google_mock)

        def _fail(*_a: object, **_k: object) -> None:
            raise OSError("disk full")

        monkeypatch.setattr(google_login, "write_profile_fields", _fail)
        with pytest.raises(OSError, match="disk full"):
            google_login.login(config_file=config_file, client_secret=CLIENT_SECRET)
        browser.join()
        assert memory_keychain.entries == before
        assert old_entry in memory_keychain.entries

    def test_profile_write_failure_removes_new_entries(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        mock_login_flow(google_mock)

        def _fail(*_a: object, **_k: object) -> None:
            raise OSError("disk full")

        monkeypatch.setattr(google_login, "write_profile_fields", _fail)
        with pytest.raises(OSError, match="disk full"):
            google_login.login(config_file=write_config(tmp_path), client_secret=CLIENT_SECRET)
        browser.join()
        assert memory_keychain.entries == {}


# ---------------------------------------------------------------------------
# status() e logout()
# ---------------------------------------------------------------------------


def _google_config(tmp_path: Path, extra: str = "") -> Path:
    return write_config(tmp_path, extra='auth_method = "google_oauth2"\n' + extra)


class TestStatus:
    # criterio: 10-C24, 10-C32
    def test_with_session(
        self, tmp_path: Path, memory_keychain: MemoryKeychain, google_mock: respx.MockRouter
    ) -> None:
        save_session(memory_keychain)
        st = google_login.status(config_file=_google_config(tmp_path))
        assert st.profile == "default"
        assert st.base_url == BASE
        assert st.auth_method == "google_oauth2"
        assert st.google_client_id == CLIENT_ID
        assert st.keychain == "available"
        assert st.google_session is True
        assert st.google_account == EMAIL
        assert st.google_login_at == LOGIN_AT
        assert st.client_secret_saved is True
        assert google_mock.calls.call_count == 0
        for secret in (REFRESH_TOKEN, CLIENT_SECRET, EMAIL):
            assert secret not in repr(st)

    # criterio: 10-C24
    def test_without_session(self, tmp_path: Path, memory_keychain: MemoryKeychain) -> None:
        st = google_login.status(config_file=_google_config(tmp_path))
        assert st.google_session is False
        assert st.google_account is None
        assert st.google_login_at is None
        assert st.client_secret_saved is False

    # criterio: 10-C25
    def test_service_account_profile(self, tmp_path: Path, memory_keychain: MemoryKeychain) -> None:
        st = google_login.status(config_file=write_config(tmp_path, client_id=None))
        assert st.auth_method == "service_account"
        assert st.google_client_id is None
        assert st.google_session is False
        assert st.client_secret_saved is False

    # criterio: 10-C25
    def test_keyring_missing(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setitem(sys.modules, "keyring", None)
        st = google_login.status(config_file=_google_config(tmp_path))
        assert "pynteracta[google]" in st.keychain
        assert st.google_session is None
        assert st.client_secret_saved is None

    # criterio: 10-C25
    def test_backend_rejected(self, tmp_path: Path) -> None:
        # Il fixture automatico _no_system_keychain dà il backend "fail".
        st = google_login.status(config_file=_google_config(tmp_path))
        assert "static Google token" in st.keychain
        assert st.google_session is None


class TestLogout:
    # criterio: 12-C04
    def test_cache_cleared_false_without_cached_token(
        self, tmp_path: Path, memory_keychain: MemoryKeychain
    ) -> None:
        result = google_login.logout(config_file=_google_config(tmp_path))
        assert result.cache_cleared is False

    # criterio: 12-C01
    def test_leftover_sa_key_clears_profile_entry(
        self, tmp_path: Path, memory_keychain: MemoryKeychain
    ) -> None:
        config_file = _google_config(tmp_path, extra=f'service_account_key = "{SA_KEY_PATH}"\n')
        _save_cached_token(tmp_path, "default")
        google_login.logout(config_file=config_file)
        assert list((tmp_path / "tokens").glob("*.token.json")) == []

    # criterio: 10-C27, 10-C32
    def test_removes_session_and_cache_only_of_this_profile(
        self, tmp_path: Path, memory_keychain: MemoryKeychain, google_mock: respx.MockRouter
    ) -> None:
        config_file = _google_config(tmp_path)
        mine = save_session(memory_keychain)
        other = save_session(memory_keychain, "cert")
        cache = FileTokenCache(tmp_path / "tokens", api_base=API_BASE)
        key = build_cache_key(API_BASE, "default")
        cache.save(
            key,
            CachedToken(
                access_token="t",
                expires_at=datetime.now(tz=UTC) + timedelta(hours=1),
                obtained_at=datetime.now(tz=UTC),
            ),
        )
        result = google_login.logout(config_file=config_file)
        assert result.session_removed is True
        assert result.client_secret_removed is False
        assert result.revoked is False
        assert result.keychain_error is None
        assert mine not in memory_keychain.entries
        assert other in memory_keychain.entries
        assert client_secret_entry(CLIENT_ID) in memory_keychain.entries
        assert cache.load(key) is None
        assert google_mock.calls.call_count == 0

    # criterio: 10-C27
    def test_without_session(self, tmp_path: Path, memory_keychain: MemoryKeychain) -> None:
        result = google_login.logout(config_file=_google_config(tmp_path))
        assert result.session_removed is False

    # criterio: 10-C28
    def test_forget_client_secret(self, tmp_path: Path, memory_keychain: MemoryKeychain) -> None:
        save_session(memory_keychain)
        result = google_login.logout(
            config_file=_google_config(tmp_path), forget_client_secret=True
        )
        assert result.client_secret_removed is True
        assert memory_keychain.entries == {}

    # criterio: 10-C29
    def test_revoke_then_delete(
        self, tmp_path: Path, memory_keychain: MemoryKeychain, google_mock: respx.MockRouter
    ) -> None:
        entry = save_session(memory_keychain)
        route = google_mock.post(google_oauth.REVOKE_URL).mock(return_value=httpx.Response(200))
        result = google_login.logout(config_file=_google_config(tmp_path), revoke=True)
        assert result.revoked is True
        assert _form(route.calls[0]) == {"token": REFRESH_TOKEN}
        assert entry not in memory_keychain.entries

    # criterio: 10-C29
    def test_revoke_failure_still_deletes(
        self, tmp_path: Path, memory_keychain: MemoryKeychain, google_mock: respx.MockRouter
    ) -> None:
        entry = save_session(memory_keychain)
        google_mock.post(google_oauth.REVOKE_URL).mock(side_effect=httpx.ConnectError("x"))
        with pytest.raises(TransportError):
            google_login.logout(config_file=_google_config(tmp_path), revoke=True)
        assert entry not in memory_keychain.entries

    # criterio: 10-C25, 10-C27, 12-C04
    def test_without_keychain_clears_cache_and_reports(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(sys.modules, "keyring", None)
        _save_cached_token(tmp_path, "default")
        result = google_login.logout(config_file=_google_config(tmp_path))
        assert result.cache_cleared is True
        assert result.session_removed is False
        assert result.keychain_error is not None
        assert "pynteracta[google]" in result.keychain_error


# ---------------------------------------------------------------------------
# Segreti e dati personali lungo tutto il flusso (10-C33, 10-C34, 10-C35)
# ---------------------------------------------------------------------------

S_REFRESH = "1//sentinel-refresh-token"
S_CODE = "4/sentinel-authorization-code"
S_VERIFIER = "sentinel-pkce-verifier-0123456789abcdefghijklmnopqrstuvwxyz"
S_ID_TOKEN = "sentinel-id-token"
S_SECRET = "GOCSPX-sentinel-client-secret"
S_ACCESS = "ya29.sentinel-google-access-token"
S_EMAIL = "sentinel.person@example.org"
SECRETS = (S_REFRESH, S_CODE, S_VERIFIER, S_ID_TOKEN, S_SECRET, S_ACCESS)

_PKG_LOGGERS = ("pynteracta", "pynteracta.audit")


class _EverythingHooks:
    def __init__(self) -> None:
        self.seen: list[str] = []

    def on_request(self, req: object) -> None:
        self.seen.append(repr(req))

    def on_response(self, resp: object) -> None:
        self.seen.append(repr(resp))

    def on_error(self, exc: BaseException) -> None:
        self.seen.append(repr(exc))


@pytest.fixture
def leak_env(tmp_path: Path, fresh_loggers: None) -> Iterator[dict[str, object]]:
    """Audit su file con corpi e senza redazione, log applicativi a DEBUG catturati."""
    saved_config = structlog.get_config()
    saved = {
        name: (list(logging.getLogger(name).handlers), logging.getLogger(name).level)
        for name in _PKG_LOGGERS
    }
    audit_file = tmp_path / "audit.log"
    setup_default_logging(
        "DEBUG", json=True, audit_file=audit_file, audit_bodies=True, audit_raw=True
    )
    structlog.configure(cache_logger_on_first_use=False)
    app_stream, audit_stream = io.StringIO(), io.StringIO()
    for name, stream in zip(_PKG_LOGGERS, (app_stream, audit_stream), strict=True):
        handler = logging.StreamHandler(stream)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logging.getLogger(name).addHandler(handler)
    yield {"audit_file": audit_file, "app": app_stream, "audit": audit_stream}
    for name, (handlers, level) in saved.items():
        lg = logging.getLogger(name)
        for h in list(lg.handlers):
            if h not in handlers:
                h.close()
                lg.removeHandler(h)
        lg.setLevel(level)
    structlog.configure(**saved_config)


_REAL_NEW_PKCE = google_oauth.new_pkce


def _sentinel_pkce() -> google_oauth.Pkce:
    real = _REAL_NEW_PKCE()
    return google_oauth.Pkce(verifier=S_VERIFIER, challenge=real.challenge, state=real.state)


def _sentinel_config(tmp_path: Path) -> Path:
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        f'[profiles.default]\nbase_url = "{BASE}"\ngoogle_client_id = "{CLIENT_ID}"\n'
        'auth_method = "google_oauth2"\ntoken_cache = "memory"\n'
        "audit_log = true\naudit_log_bodies = true\naudit_log_raw = true\n",
        encoding="utf-8",
    )
    return config_file


def _flush() -> None:
    for name in _PKG_LOGGERS:
        for h in logging.getLogger(name).handlers:
            h.flush()


def _leaked(env: dict[str, object], hooks: _EverythingHooks, errors: list[BaseException]) -> str:
    _flush()
    audit_file = env["audit_file"]
    assert isinstance(audit_file, Path)
    parts = [
        audit_file.read_text(encoding="utf-8"),
        env["app"].getvalue(),  # type: ignore[attr-defined]
        env["audit"].getvalue(),  # type: ignore[attr-defined]
        *hooks.seen,
    ]
    for exc in errors:
        parts += [str(exc), repr(exc), repr(getattr(exc, "response_body", None))]
    return "\n".join(parts)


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


@pytest.mark.usefixtures("memory_keychain")
class TestNoSecretsLeak:
    # criterio: 10-C33, 10-C34, 10-C35
    def test_login_refresh_revoke_and_errors(
        self,
        tmp_path: Path,
        leak_env: dict[str, object],
        monkeypatch: pytest.MonkeyPatch,
        google_mock: respx.MockRouter,
    ) -> None:
        monkeypatch.setattr(google_oauth, "new_pkce", _sentinel_pkce)
        hooks = _EverythingHooks()
        errors: list[BaseException] = []
        config_file = _sentinel_config(tmp_path)

        token_route = google_mock.post(google_oauth.TOKEN_URL)
        token_route.side_effect = [
            _sentinel_error("invalid_client", 401),  # login con secret sbagliato
            token_response(
                access_token=S_ACCESS, refresh_token=S_REFRESH, id_token=S_ID_TOKEN
            ),  # login riuscito
            token_response(access_token=S_ACCESS, refresh_token=None),  # rinnovo
            _sentinel_error("invalid_grant"),  # rinnovo rifiutato
            _sentinel_error("server_error", 500),  # Google in errore
        ]
        google_mock.get(google_oauth.USERINFO_URL).mock(return_value=userinfo_response(S_EMAIL))
        google_mock.post(EXCHANGE_URL).mock(
            return_value=httpx.Response(200, json={"accessToken": interacta_token()})
        )
        google_mock.get(ME_URL).mock(
            return_value=httpx.Response(200, json=load_payload("current_user_data_response.json"))
        )
        google_mock.post(google_oauth.REVOKE_URL).mock(
            return_value=_sentinel_error("server_error", 503)
        )

        def _login() -> None:
            fake = FakeBrowser(code=S_CODE)
            monkeypatch.setattr(webbrowser, "open", fake)
            try:
                google_login.login(config_file=config_file, client_secret=S_SECRET, hooks=hooks)
            finally:
                fake.join()

        # 1. login con invalid_client, 2. login riuscito
        with pytest.raises(AuthenticationError) as first:
            _login()
        errors.append(first.value)
        _login()

        # 3. rinnovo riuscito, 4. invalid_grant, 5. 500
        from pynteracta.client import InteractaClient  # noqa: PLC0415

        with InteractaClient(profile_name="default", config_file=config_file, hooks=hooks) as c:
            c.users.me()
        for _ in range(2):
            with (
                InteractaClient(
                    profile_name="default", config_file=config_file, hooks=hooks
                ) as client,
                pytest.raises(InteractaError) as info,
            ):
                client.users.me()
            errors.append(info.value)

        # stato, poi logout con revoca fallita (503)
        status = google_login.status(config_file=config_file)
        assert status.google_account == S_EMAIL
        with pytest.raises(InteractaError) as revoke_error:
            google_login.logout(config_file=config_file, revoke=True)
        errors.append(revoke_error.value)

        leaked = _leaked(leak_env, hooks, errors)
        for secret in SECRETS:
            assert secret not in leaked, f"{secret} trapelato"
        assert S_EMAIL not in leaked

        # 10-C34: le chiamate a Google sono nell'audit con metodo, URL e stato, senza corpo.
        _flush()
        events = [
            json.loads(line)
            for line in leak_env["audit_file"].read_text(encoding="utf-8").splitlines()  # type: ignore[attr-defined]
        ]
        google_events = [e for e in events if "googleapis.com" in str(e.get("url", ""))]
        for url in (google_oauth.TOKEN_URL, google_oauth.USERINFO_URL, google_oauth.REVOKE_URL):
            requests = [
                e for e in google_events if e["event"] == "audit.request" and e["url"] == url
            ]
            responses = [
                e for e in google_events if e["event"] == "audit.response" and e["url"] == url
            ]
            assert requests, url
            assert responses, url
            assert all("method" in e for e in requests)
            assert all("status" in e for e in responses)
        assert all(e.get("body") is None for e in google_events)


FILE_CLIENT_ID = "111111111111-example-file.apps.googleusercontent.com"
FILE_SECRET = "GOCSPX-example-from-file"


class TestLoginClientFile:
    # criterio: 10-C45, 10-C42
    def test_login_with_client_file(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        client_file = write_client_file(
            tmp_path / "client.json", client_id=FILE_CLIENT_ID, client_secret=FILE_SECRET
        )
        file_bytes = client_file.read_bytes()
        memory_keychain.set(client_secret_entry(FILE_CLIENT_ID), "GOCSPX-example-A")
        routes = mock_login_flow(google_mock)
        config_file = write_config(tmp_path, client_id=None)
        result = google_login.login(config_file=config_file, client_file=client_file)
        browser.join()
        assert result.user_name == "Maria Rossi"
        assert f"client_id={FILE_CLIENT_ID}" in urllib.parse.unquote(browser.urls[0])
        form = _form(routes["token"].calls[0])
        assert (form["client_id"], form["client_secret"]) == (FILE_CLIENT_ID, FILE_SECRET)
        assert memory_keychain.get(client_secret_entry(FILE_CLIENT_ID)) == FILE_SECRET
        assert session_entry(API_BASE, "default") in memory_keychain.entries
        assert load_config(config_file).profiles["default"].google_client_id == FILE_CLIENT_ID
        assert str(client_file) not in config_file.read_text(encoding="utf-8")
        assert "client.json" not in config_file.read_text(encoding="utf-8")
        assert client_file.read_bytes() == file_bytes

    # criterio: 10-C42
    def test_file_wins_over_profile_client_id(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        client_file = write_client_file(
            tmp_path / "client.json", client_id=FILE_CLIENT_ID, client_secret=FILE_SECRET
        )
        mock_login_flow(google_mock)
        config_file = write_config(tmp_path)  # profilo con CLIENT_ID
        google_login.login(config_file=config_file, client_file=client_file)
        browser.join()
        assert load_config(config_file).profiles["default"].google_client_id == FILE_CLIENT_ID

    # criterio: 10-C42
    def test_failed_login_leaves_everything_unchanged(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        client_file = write_client_file(
            tmp_path / "client.json", client_id=FILE_CLIENT_ID, client_secret=FILE_SECRET
        )
        memory_keychain.set(client_secret_entry(FILE_CLIENT_ID), "GOCSPX-example-A")
        config_file = write_config(tmp_path)
        before = _state(config_file, memory_keychain)
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=error_response("invalid_client", status=401)
        )
        with pytest.raises(AuthenticationError):
            google_login.login(config_file=config_file, client_file=client_file)
        browser.join()
        assert _state(config_file, memory_keychain) == before

    # criterio: 10-C45, 10-C43
    def test_invalid_file(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        client_file = write_client_file(tmp_path / "client.json", section="web")
        with pytest.raises(ConfigurationError, match="Desktop app"):
            google_login.login(config_file=write_config(tmp_path), client_file=client_file)
        assert not browser.called
        assert google_mock.calls.call_count == 0

    # criterio: 10-C45, 10-C44
    def test_file_and_secret_together(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        client_file = write_client_file(tmp_path / "client.json")
        with pytest.raises(ConfigurationError, match="client_file"):
            google_login.login(
                config_file=write_config(tmp_path),
                client_file=client_file,
                client_secret=CLIENT_SECRET,
            )
        assert not browser.called
        assert google_mock.calls.call_count == 0

    # criterio: 10-C44
    def test_mismatching_client_id(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        client_file = write_client_file(tmp_path / "client.json", client_id=FILE_CLIENT_ID)
        with pytest.raises(ConfigurationError, match="does not match"):
            google_login.login(
                config_file=write_config(tmp_path), client_file=client_file, client_id=CLIENT_ID
            )
        assert not browser.called
        assert google_mock.calls.call_count == 0

    # criterio: 10-C44
    def test_matching_client_id(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        client_file = write_client_file(tmp_path / "client.json")
        mock_login_flow(google_mock)
        google_login.login(
            config_file=write_config(tmp_path), client_file=client_file, client_id=CLIENT_ID
        )
        browser.join()
        assert memory_keychain.get(client_secret_entry(CLIENT_ID)) == CLIENT_SECRET


# ---------------------------------------------------------------------------
# Caratterizzazione prima della spec 19: ciò che non deve cambiare per chi usa pynteracta
# ---------------------------------------------------------------------------

from signature_helpers import describe_callable, describe_fields  # noqa: E402

_SESSION_ENTRY_NAME = "google-session:62392783f257e4a2-default"
_SECRET_ENTRY_NAME = f"google-client-secret:{CLIENT_ID}"

_MSG_INVALID_GRANT = (
    "Google rejected the saved session (invalid_grant): run `pynteracta auth login --google` again."
)
_MSG_INVALID_CLIENT = (
    "Google rejected the OAuth client (invalid_client): run "
    "`pynteracta auth login --google --replace-client-secret` with the current client secret."
)
_MSG_NO_SESSION = "No saved Google session for this profile: run `pynteracta auth login --google`."
_MSG_NO_KEYRING = (
    "The integrated Google login needs the system keychain support: install pynteracta[google]."
)
_MSG_NO_KEYCHAIN = (
    "No system keychain available: use a static Google token instead "
    "(--google-token or $PYNTERACTA_GOOGLE_OAUTH2_TOKEN)."
)


class TestMessagesUnchanged:
    """I messaggi d'errore di pynteracta, per intero (19-C21)."""

    # criterio: 19-C21
    @pytest.mark.parametrize(
        ("error", "status", "message"),
        [
            ("invalid_grant", 400, _MSG_INVALID_GRANT),
            ("invalid_client", 401, _MSG_INVALID_CLIENT),
        ],
    )
    def test_renewal_rejected_by_google(  # noqa: PLR0913, PLR0917
        self,
        memory_keychain: MemoryKeychain,
        google_transport: HttpTransport,
        google_mock: respx.MockRouter,
        error: str,
        status: int,
        message: str,
    ) -> None:
        save_session(memory_keychain)
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=error_response(error, status=status)
        )
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        with pytest.raises(AuthenticationError) as info:
            provider()
        assert info.value.args[0] == message

    # criterio: 19-C21
    def test_login_with_rejected_client_secret(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        mock_login_flow(google_mock, token=error_response("invalid_client", status=401))
        with pytest.raises(AuthenticationError) as info:
            google_login.login(config_file=write_config(tmp_path), client_secret=CLIENT_SECRET)
        browser.join()
        assert info.value.args[0] == _MSG_INVALID_CLIENT

    # criterio: 19-C21
    @pytest.mark.parametrize(
        ("error", "status", "message"),
        [
            ("invalid_grant", 400, _MSG_INVALID_GRANT),
            ("invalid_client", 401, _MSG_INVALID_CLIENT),
        ],
    )
    def test_logout_revoke_rejected_by_google(  # noqa: PLR0913, PLR0917
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        google_mock: respx.MockRouter,
        error: str,
        status: int,
        message: str,
    ) -> None:
        # Anche la revoca del logout porta i suggerimenti di pynteracta: messaggio per intero.
        entry = save_session(memory_keychain)
        google_mock.post(google_oauth.REVOKE_URL).mock(
            return_value=error_response(error, status=status)
        )
        with pytest.raises(AuthenticationError) as info:
            google_login.logout(config_file=_google_config(tmp_path), revoke=True)
        assert info.value.args[0] == message
        assert entry not in memory_keychain.entries

    # criterio: 19-C21
    def test_no_session_at_construction_and_at_call(
        self, memory_keychain: MemoryKeychain, google_transport: HttpTransport
    ) -> None:
        with pytest.raises(AuthenticationError) as info:
            google_login.session_token_provider(_profile(), "default", google_transport)
        assert info.value.args[0] == _MSG_NO_SESSION
        entry = save_session(memory_keychain)
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        memory_keychain.delete(entry)
        with pytest.raises(AuthenticationError) as info:
            provider()
        assert info.value.args[0] == _MSG_NO_SESSION

    # criterio: 19-C21
    def test_keyring_not_installed(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setitem(sys.modules, "keyring", None)
        with pytest.raises(ConfigurationError) as info:
            google_login.login(config_file=write_config(tmp_path), client_secret=CLIENT_SECRET)
        assert info.value.args[0] == _MSG_NO_KEYRING
        assert google_login.status(config_file=_google_config(tmp_path)).keychain == _MSG_NO_KEYRING

    # criterio: 19-C21
    def test_keychain_not_available(self, tmp_path: Path) -> None:
        # Il fixture automatico _no_system_keychain dà il backend "fail".
        with pytest.raises(ConfigurationError) as info:
            google_login.login(config_file=write_config(tmp_path), client_secret=CLIENT_SECRET)
        assert info.value.args[0] == _MSG_NO_KEYCHAIN
        result = google_login.logout(config_file=_google_config(tmp_path))
        assert result.keychain_error == _MSG_NO_KEYCHAIN


class TestPublicSignaturesUnchanged:
    """Firme e risultati di ``pynteracta.google_login``, come prima della spec 19 (19-C26)."""

    # criterio: 19-C26
    def test_function_signatures(self) -> None:
        assert describe_callable(google_login.login) == [
            "positional-or-keyword profile_name: str | None = None",
            "keyword-only config_file: Path | None = None",
            "keyword-only overrides: dict[str, Any] | None = None",
            "keyword-only client_id: str | None = None",
            "keyword-only client_secret: str | None = None",
            "keyword-only client_file: str | os.PathLike[str] | None = None",
            "keyword-only replace_client_secret: bool = False",
            "keyword-only open_browser: bool = True",
            "keyword-only timeout: float = 300.0",
            "keyword-only on_auth_url: Callable[[str], Any] | None = None",
            "keyword-only hooks: ClientHooks | None = None",
            "-> GoogleLoginResult",
        ]
        assert describe_callable(google_login.status) == [
            "positional-or-keyword profile_name: str | None = None",
            "keyword-only config_file: Path | None = None",
            "keyword-only overrides: dict[str, Any] | None = None",
            "-> GoogleSessionStatus",
        ]
        assert describe_callable(google_login.logout) == [
            "positional-or-keyword profile_name: str | None = None",
            "keyword-only config_file: Path | None = None",
            "keyword-only overrides: dict[str, Any] | None = None",
            "keyword-only forget_client_secret: bool = False",
            "keyword-only revoke: bool = False",
            "-> GoogleLogoutResult",
        ]
        assert describe_callable(google_login.session_token_provider) == [
            "positional-or-keyword profile: Profile",
            "positional-or-keyword profile_name: str",
            "positional-or-keyword transport: HttpTransport",
            "-> GoogleSessionTokenProvider",
        ]
        assert describe_callable(google_login.GoogleSessionTokenProvider) == [
            "keyword-only keychain: Keychain",
            "keyword-only entry: str",
            "keyword-only client_id: str",
            "keyword-only transport: HttpTransport",
            "-> None",
        ]

    # criterio: 19-C26
    def test_result_fields(self) -> None:
        assert describe_fields(google_login.GoogleLoginResult) == [
            "profile_name: str",
            "base_url: str",
            "email: str | None (no repr)",
            "user_name: str",
        ]
        assert describe_fields(google_login.GoogleSessionStatus) == [
            "profile: str",
            "base_url: str",
            "auth_method: str",
            "google_client_id: str | None",
            "keychain: str",
            "google_session: bool | None",
            "google_account: str | None (no repr)",
            "google_login_at: str | None",
            "client_secret_saved: bool | None",
        ]
        assert describe_fields(google_login.GoogleLogoutResult) == [
            "profile_name: str",
            "cache_cleared: bool",
            "session_removed: bool",
            "client_secret_removed: bool",
            "revoked: bool",
            "keychain_error: str | None (default)",
        ]


class TestKeychainEntriesUnchanged:
    """Servizio, nomi e contenuto delle voci scritte dal login, per esteso (19-C25)."""

    # criterio: 19-C25
    def test_entries_written_by_login(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        mock_login_flow(google_mock)
        google_login.login(config_file=write_config(tmp_path), client_secret=CLIENT_SECRET)
        browser.join()
        store = memory_keychain._memory.store
        assert set(store) == {
            ("pynteracta", _SESSION_ENTRY_NAME),
            ("pynteracta", _SECRET_ENTRY_NAME),
        }
        session = json.loads(store[("pynteracta", _SESSION_ENTRY_NAME)])
        assert set(session) == {"refresh_token", "email", "login_at"}
        assert session["refresh_token"] == REFRESH_TOKEN
        assert session["email"] == EMAIL
        assert store[("pynteracta", _SECRET_ENTRY_NAME)] == CLIENT_SECRET


@pytest.mark.usefixtures("fresh_loggers")
class TestLogEventsUnchanged:
    """Nome e campi degli eventi di log di login, rinnovo e logout (il logger non conta)."""

    def test_login_event(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        browser: FakeBrowser,
        google_mock: respx.MockRouter,
    ) -> None:
        mock_login_flow(google_mock)
        with capture_logs() as logs:
            google_login.login(config_file=write_config(tmp_path), client_secret=CLIENT_SECRET)
        browser.join()
        assert [e for e in logs if e["event"] == "google.login_ok"] == [
            {"event": "google.login_ok", "session": _SESSION_ENTRY_NAME, "log_level": "info"}
        ]

    def test_renewal_event(
        self,
        memory_keychain: MemoryKeychain,
        google_transport: HttpTransport,
        google_mock: respx.MockRouter,
    ) -> None:
        save_session(memory_keychain)
        google_mock.post(google_oauth.TOKEN_URL).mock(
            return_value=token_response(refresh_token=None)
        )
        provider = google_login.session_token_provider(_profile(), "default", google_transport)
        with capture_logs() as logs:
            provider()
        assert [e for e in logs if e["event"].startswith("google.")] == [
            {
                "event": "google.token_refreshed",
                "session": _SESSION_ENTRY_NAME,
                "log_level": "info",
            }
        ]

    def test_logout_event(self, tmp_path: Path, memory_keychain: MemoryKeychain) -> None:
        save_session(memory_keychain)
        with capture_logs() as logs:
            google_login.logout(config_file=_google_config(tmp_path))
        assert [e for e in logs if e["event"].startswith("google.")] == [
            {
                "event": "google.session_removed",
                "session": _SESSION_ENTRY_NAME,
                "log_level": "info",
            }
        ]


class TestSessionSavedBeforeSpec19:
    """Una sessione salvata prima della spec 19 si usa senza un nuovo login (19-C25)."""

    # criterio: 19-C25
    def test_client_renews_from_an_entry_written_by_hand(
        self, tmp_path: Path, memory_keychain: MemoryKeychain, google_mock: respx.MockRouter
    ) -> None:
        # Le voci sono scritte nel backend con servizio, nomi e contenuto per esteso, senza
        # passare dalle funzioni del codice. Il fixture automatico _no_real_browser fa fallire
        # il test se il browser è aperto.
        from pynteracta.client import InteractaClient  # noqa: PLC0415

        store = memory_keychain._memory.store
        session = json.dumps({"refresh_token": REFRESH_TOKEN, "email": EMAIL, "login_at": LOGIN_AT})
        store["pynteracta", _SESSION_ENTRY_NAME] = session
        store["pynteracta", _SECRET_ENTRY_NAME] = CLIENT_SECRET
        routes = mock_login_flow(google_mock, token=token_response(refresh_token=None))

        with InteractaClient(profile_name="default", config_file=_google_config(tmp_path)) as c:
            me = c.users.me()

        assert me is not None
        assert routes["token"].call_count == 1
        assert _form(routes["token"].calls[0]) == {
            "grant_type": "refresh_token",
            "refresh_token": REFRESH_TOKEN,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        }
        assert ACCESS_TOKEN.encode() in routes["exchange"].calls[0].request.content
        assert routes["userinfo"].call_count == 0
        # Stesse voci e stesso contenuto di prima.
        assert store == {
            ("pynteracta", _SESSION_ENTRY_NAME): session,
            ("pynteracta", _SECRET_ENTRY_NAME): CLIENT_SECRET,
        }

    # criterio: 19-C25
    def test_rotated_refresh_token_keeps_name_and_fields(
        self, tmp_path: Path, memory_keychain: MemoryKeychain, google_mock: respx.MockRouter
    ) -> None:
        from pynteracta.client import InteractaClient  # noqa: PLC0415

        store = memory_keychain._memory.store
        store["pynteracta", _SESSION_ENTRY_NAME] = json.dumps(
            {"refresh_token": REFRESH_TOKEN, "email": EMAIL, "login_at": LOGIN_AT}
        )
        store["pynteracta", _SECRET_ENTRY_NAME] = CLIENT_SECRET
        mock_login_flow(google_mock, token=token_response(refresh_token="1//example-rotated"))
        with InteractaClient(profile_name="default", config_file=_google_config(tmp_path)) as c:
            c.users.me()
        assert set(store) == {
            ("pynteracta", _SESSION_ENTRY_NAME),
            ("pynteracta", _SECRET_ENTRY_NAME),
        }
        assert json.loads(store["pynteracta", _SESSION_ENTRY_NAME]) == {
            "refresh_token": "1//example-rotated",
            "email": EMAIL,
            "login_at": LOGIN_AT,
        }

    def test_google_transport_is_closed_after_a_consent_timeout(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        monkeypatch: pytest.MonkeyPatch,
        google_mock: respx.MockRouter,
    ) -> None:
        # Con la spec 19 il trasporto per Google si apre prima del consenso: se il login si
        # interrompe va chiuso comunque.
        created: list[HttpTransport] = []
        real = google_oauth.google_transport

        def recording(**kwargs: Any) -> HttpTransport:
            transport = real(**kwargs)
            created.append(transport)
            return transport

        monkeypatch.setattr(google_oauth, "google_transport", recording)
        monkeypatch.setattr(webbrowser, "open", FakeBrowser(follow=False))
        with pytest.raises(AuthenticationError, match="No sign-in response"):
            google_login.login(
                config_file=write_config(tmp_path), client_secret=CLIENT_SECRET, timeout=0.3
            )
        assert all(transport._client.is_closed for transport in created)
        assert google_mock.calls.call_count == 0
        assert memory_keychain.entries == {}
