# SPDX-License-Identifier: Apache-2.0
"""Profili incompleti o non validi in ``config.toml`` (RF-016d).

Un problema di configurazione è un messaggio leggibile, senza traccia e senza valori; un profilo
non valido ferma solo i comandi che lo usano.
"""

from __future__ import annotations

from pathlib import Path

import httpx
import pydantic
import pytest
import respx
from api_helpers import load_payload
from click.testing import Result
from typer.testing import CliRunner

from pynteracta import google_login
from pynteracta.cli import app
from pynteracta.cli._common import EXIT_CONFIG
from pynteracta.client import InteractaClient
from pynteracta.config import Profile, load_config, resolve_profile, resolve_profile_name
from pynteracta.exceptions import ConfigurationError

_TOKEN = "FAKE-TOKEN-non-vero"
_OK = '[profiles.ok]\nbase_url = "https://ok.example.org"\n'
_INCOMPLETE = '[profiles.broken]\nlog_level = "DEBUG"\n'
_SA_KEY_PATH = Path(__file__).parent.parent / "fixtures" / "sa_key.json"

# Un comando per ciascun punto che risolve il profilo: client, stato, login.
_COMMANDS = [
    ["communities", "list"],
    ["auth", "status"],
    ["auth", "login", "--google-token", "x"],
]


def _write(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(content, encoding="utf-8")
    return path


def _run(config_file: Path, *args: str, env: dict[str, str] | None = None) -> Result:
    return CliRunner().invoke(app, ["--config-file", str(config_file), *args], env=env)


def _assert_readable(result: Result, code: int = EXIT_CONFIG) -> None:
    """Uscita decisa dalla CLI, non un'eccezione che arriva a chi la lancia."""
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert result.exit_code == code, result.output


class TestMessage:
    @pytest.mark.parametrize("args", _COMMANDS)
    def test_missing_base_url(self, tmp_path: Path, args: list[str]) -> None:
        path = _write(tmp_path, f'current_profile = "broken"\n{_INCOMPLETE}')
        result = _run(path, *args)
        _assert_readable(result)
        assert "Profile 'broken' has no base_url" in result.output
        # Il comando suggerito scrive nello stesso file e nello stesso profilo.
        assert (
            f"pynteracta --config-file {path} config set base_url URL --profile broken"
            in result.output
        )

    def test_suggested_command_fixes_the_profile(self, tmp_path: Path) -> None:
        path = _write(tmp_path, f'current_profile = "broken"\n{_INCOMPLETE}')
        fix = ["config", "set", "base_url", "https://x.example.org", "--profile", "broken"]
        assert _run(path, *fix).exit_code == 0
        assert _run(path, "auth", "status").exit_code == 0

    def test_default_file_is_not_repeated_in_the_command(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        path = _write(tmp_path, f'current_profile = "broken"\n{_INCOMPLETE}')
        monkeypatch.setenv("PYNTERACTA_CONFIG_FILE", str(path))
        result = CliRunner().invoke(app, ["communities", "list"])
        _assert_readable(result)
        assert "pynteracta config set base_url URL --profile broken" in result.output

    @pytest.mark.parametrize("args", _COMMANDS)
    def test_profile_not_in_the_file(self, tmp_path: Path, args: list[str]) -> None:
        result = _run(tmp_path / "missing.toml", *args)
        _assert_readable(result)
        assert "Profile 'default' not found" in result.output
        assert "config add-profile default --base-url URL" in result.output

    @pytest.mark.parametrize("args", _COMMANDS)
    def test_invalid_value_names_the_field_only(self, tmp_path: Path, args: list[str]) -> None:
        path = _write(tmp_path, f'current_profile = "ok"\n{_OK}timeout_seconds = "{_TOKEN}"\n')
        result = _run(path, *args)
        _assert_readable(result)
        assert "Invalid profile 'ok'" in result.output
        assert "timeout_seconds" in result.output
        assert _TOKEN not in result.output

    @pytest.mark.parametrize("args", _COMMANDS)
    @pytest.mark.parametrize("content", ["x = = 1\n", 'profiles = "x"\n'])
    def test_unreadable_file(self, tmp_path: Path, args: list[str], content: str) -> None:
        path = _write(tmp_path, content)
        result = _run(path, *args)
        _assert_readable(result)
        assert str(path) in result.output

    @pytest.mark.parametrize("args", _COMMANDS)
    def test_invalid_environment_variable(self, tmp_path: Path, args: list[str]) -> None:
        result = _run(_write(tmp_path, _OK), *args, env={"PYNTERACTA_TIMEOUT": _TOKEN})
        _assert_readable(result)
        assert "Invalid environment variable PYNTERACTA_*: timeout" in result.output
        assert _TOKEN not in result.output

    def test_logout_keeps_its_exit_code(self, tmp_path: Path) -> None:
        path = _write(tmp_path, f'current_profile = "broken"\n{_INCOMPLETE}')
        result = _run(path, "auth", "logout")
        _assert_readable(result, 1)
        assert "Profile 'broken' has no base_url" in result.output


class TestSecrets:
    """Il token Google del profilo o dell'ambiente non compare mai nell'errore."""

    @pytest.mark.parametrize("args", [*_COMMANDS, ["auth", "logout"]])
    @pytest.mark.parametrize("source", ["file", "env"])
    def test_cli_never_shows_the_token(self, tmp_path: Path, args: list[str], source: str) -> None:
        path, env = tmp_path / "missing.toml", {"PYNTERACTA_GOOGLE_OAUTH2_TOKEN": _TOKEN}
        if source == "file":
            token = f'google_oauth2_token = "{_TOKEN}"\n'
            path, env = _write(tmp_path, f'current_profile = "broken"\n{_INCOMPLETE}{token}'), {}
        result = _run(path, *args, env=env)
        assert result.exit_code != 0
        assert _TOKEN not in result.output + repr(result.exception)

    def test_library_errors_hide_the_values(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        path = _write(
            tmp_path,
            f'current_profile = "broken"\n{_INCOMPLETE}google_oauth2_token = "{_TOKEN}"\n',
        )
        calls = [
            lambda: load_config(path),
            lambda: resolve_profile(config_file=path),
            lambda: InteractaClient(config_file=path),
            lambda: Profile.model_validate({"google_oauth2_token": _TOKEN}),
        ]
        for call in calls:
            with pytest.raises(pydantic.ValidationError) as caught:
                call()
            assert _TOKEN not in str(caught.value)

        monkeypatch.setenv("PYNTERACTA_TIMEOUT", _TOKEN)
        with pytest.raises(pydantic.ValidationError) as caught:
            resolve_profile("ok", _write(tmp_path, _OK))
        assert _TOKEN not in str(caught.value)


class TestIsolation:
    @pytest.mark.parametrize("other", [_INCOMPLETE, '[profiles.broken]\ntimeout_seconds = "a"\n'])
    def test_other_profile_does_not_block(self, tmp_path: Path, other: str) -> None:
        path = _write(tmp_path, f'current_profile = "ok"\n{_OK}{other}')
        assert resolve_profile_name(None, path) == "ok"
        assert str(resolve_profile(config_file=path).base_url) == "https://ok.example.org/"
        assert google_login.status(config_file=path).profile == "ok"
        result = _run(path, "auth", "status")
        assert result.exit_code == 0, result.output

    def test_load_config_stays_strict(self, tmp_path: Path) -> None:
        """Chi chiede tutti i profili riceve ancora l'errore su quello non valido."""
        with pytest.raises(pydantic.ValidationError):
            load_config(_write(tmp_path, _OK + _INCOMPLETE))

    def test_env_and_flags_complete_the_profile(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Precedenza flag > env > file anche su un profilo incompleto (RF-016)."""
        path = _write(tmp_path, f'current_profile = "broken"\n{_INCOMPLETE}')
        flag = _run(path, "--base-url", "https://flag.example.org", "auth", "status")
        assert flag.exit_code == 0, flag.output
        assert "flag.example.org" in flag.output
        monkeypatch.setenv("PYNTERACTA_BASE_URL", "https://env.example.org")
        profile = resolve_profile(config_file=path)
        assert str(profile.base_url) == "https://env.example.org/"
        assert profile.log_level == "DEBUG"

    def test_library_login_error_is_configuration_error(self, tmp_path: Path) -> None:
        path = _write(tmp_path, f'current_profile = "broken"\n{_INCOMPLETE}')
        with pytest.raises(ConfigurationError, match="has no base_url"):
            google_login.status(config_file=path)


class TestLogin:
    """``auth login`` su profili incompleti, con il service account (nessun browser)."""

    @staticmethod
    def _mock(host: str) -> respx.Route:
        api = f"https://{host}/portal/api/external/v2"
        respx.get(f"{api}/core/auth/current-user-data").mock(
            return_value=httpx.Response(200, json=load_payload("current_user_data_response.json"))
        )
        # Token finto senza scadenza leggibile: basta che lo scambio avvenga sull'host giusto.
        return respx.post(f"{api}/core/auth/create-access-token-by-service-account").mock(
            return_value=httpx.Response(401, json={})
        )

    @respx.mock
    def test_base_url_flag_repairs_the_profile(self, tmp_path: Path) -> None:
        route = self._mock("new.example.org")
        path = _write(tmp_path, f'current_profile = "broken"\n{_INCOMPLETE}')
        login = ["auth", "login", "--service-account-key", str(_SA_KEY_PATH)]
        _run(path, "--base-url", "https://new.example.org", *login)
        assert route.called
        assert str(load_config(path).profiles["broken"].base_url) == "https://new.example.org/"

    @respx.mock
    def test_incomplete_current_profile_does_not_block_another(self, tmp_path: Path) -> None:
        route = self._mock("ok.example.org")
        path = _write(tmp_path, f'current_profile = "broken"\n{_OK}{_INCOMPLETE}')
        login = ["auth", "login", "--profile", "ok", "--service-account-key", str(_SA_KEY_PATH)]
        result = _run(path, *login)
        assert route.called, result.output

    @respx.mock
    def test_credentials_go_to_the_tenant_of_the_target(self, tmp_path: Path) -> None:
        """Le credenziali di ``--profile`` non vanno al tenant del profilo corrente."""
        target, current = self._mock("ok.example.org"), self._mock("current.example.org")
        path = _write(
            tmp_path,
            f'current_profile = "c"\n{_OK}[profiles.c]\nbase_url = "https://current.example.org"\n',
        )
        _run(path, "auth", "login", "--profile", "ok", "--service-account-key", str(_SA_KEY_PATH))
        assert target.called
        assert not current.called

    @respx.mock
    def test_incomplete_target_takes_the_current_connection(self, tmp_path: Path) -> None:
        """Come per un profilo nuovo: la connessione è quella del profilo corrente."""
        route = self._mock("ok.example.org")
        path = _write(tmp_path, f'current_profile = "ok"\n{_OK}{_INCOMPLETE}')
        login = ["auth", "login", "--profile", "broken", "--service-account-key", str(_SA_KEY_PATH)]
        result = _run(path, *login)
        assert route.called, result.output
        assert str(load_config(path).profiles["broken"].base_url) == "https://ok.example.org/"

    def test_error_names_the_profile_of_the_login(self, tmp_path: Path) -> None:
        path = _write(tmp_path, f'current_profile = "other"\n[profiles.other]\n{_INCOMPLETE}')
        result = _run(path, "auth", "login", "--profile", "broken", "--google-token", "x")
        _assert_readable(result)
        assert "Profile 'broken' has no base_url" in result.output
