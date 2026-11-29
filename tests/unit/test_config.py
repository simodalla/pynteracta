# SPDX-License-Identifier: Apache-2.0
import sys
from pathlib import Path

import platformdirs
import pytest

from pynteracta.config import (
    Config,
    Profile,
    _xdg_config_dir,
    config_file_path,
    load_config,
    resolve_profile,
    resolve_profile_name,
    write_profile_fields,
)

_MINIMAL_TOML = """\
[profiles.dev]
base_url = "https://interacta.example.it"
"""

_FULL_TOML = """\
current_profile = "dev"

[profiles.dev]
base_url        = "https://interacta.example.it"
base_path       = "/myportal"
api_version     = 3
timeout_seconds = 60.0
log_level       = "DEBUG"
"""

_DEFAULT_BASE_PATH = "/portal"
_DEFAULT_API_VERSION = 2
_DEFAULT_TIMEOUT = 30.0
_DEFAULT_LOG_LEVEL = "INFO"
_DEFAULT_TOKEN_CACHE = "file"

_FULL_API_VERSION = 3
_FULL_TIMEOUT = 60.0
_FULL_TIMEOUT_ENV = 99.0
_FULL_TIMEOUT_OVERRIDE = 5.0


def _write(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "config.toml"
    p.write_text(content, encoding="utf-8")
    return p


class TestLoadConfig:
    def test_missing_file_returns_empty(self, tmp_path: Path) -> None:
        cfg = load_config(tmp_path / "nonexistent.toml")
        assert isinstance(cfg, Config)
        assert cfg.profiles == {}
        assert cfg.current_profile == "default"

    def test_loads_profiles(self, tmp_path: Path) -> None:
        cfg = load_config(_write(tmp_path, _MINIMAL_TOML))
        assert "dev" in cfg.profiles

    def test_current_profile_default(self, tmp_path: Path) -> None:
        cfg = load_config(_write(tmp_path, _MINIMAL_TOML))
        assert cfg.current_profile == "default"

    def test_current_profile_explicit(self, tmp_path: Path) -> None:
        cfg = load_config(_write(tmp_path, _FULL_TOML))
        assert cfg.current_profile == "dev"


class TestProfileDefaults:
    def test_defaults_applied(self, tmp_path: Path) -> None:
        profile = resolve_profile("dev", _write(tmp_path, _MINIMAL_TOML))
        assert profile.base_path == _DEFAULT_BASE_PATH
        assert profile.api_version == _DEFAULT_API_VERSION
        assert profile.timeout_seconds == _DEFAULT_TIMEOUT
        assert profile.log_level == _DEFAULT_LOG_LEVEL
        assert profile.token_cache == _DEFAULT_TOKEN_CACHE
        assert profile.service_account_key is None
        assert profile.token_cache_dir is None

    def test_file_values_override_defaults(self, tmp_path: Path) -> None:
        profile = resolve_profile("dev", _write(tmp_path, _FULL_TOML))
        assert profile.base_path == "/myportal"
        assert profile.api_version == _FULL_API_VERSION
        assert profile.timeout_seconds == _FULL_TIMEOUT
        assert profile.log_level == "DEBUG"


class TestEnvPrecedence:
    def test_env_base_url_overrides_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PYNTERACTA_BASE_URL", "https://override.example.it")
        profile = resolve_profile("dev", _write(tmp_path, _MINIMAL_TOML))
        assert str(profile.base_url).rstrip("/") == "https://override.example.it"

    def test_env_base_path_overrides_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PYNTERACTA_BASE_PATH", "/env-path")
        profile = resolve_profile("dev", _write(tmp_path, _FULL_TOML))
        assert profile.base_path == "/env-path"

    def test_env_timeout_overrides_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PYNTERACTA_TIMEOUT", "99.0")
        profile = resolve_profile("dev", _write(tmp_path, _FULL_TOML))
        assert profile.timeout_seconds == _FULL_TIMEOUT_ENV

    def test_env_log_level_overrides_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PYNTERACTA_LOG_LEVEL", "WARNING")
        profile = resolve_profile("dev", _write(tmp_path, _FULL_TOML))
        assert profile.log_level == "WARNING"


class TestExplicitOverrides:
    def test_override_wins_over_env(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PYNTERACTA_BASE_PATH", "/env-path")
        profile = resolve_profile(
            "dev",
            _write(tmp_path, _MINIMAL_TOML),
            overrides={"base_path": "/cli-path"},
        )
        assert profile.base_path == "/cli-path"

    def test_override_wins_over_file(self, tmp_path: Path) -> None:
        profile = resolve_profile(
            "dev",
            _write(tmp_path, _FULL_TOML),
            overrides={"timeout_seconds": _FULL_TIMEOUT_OVERRIDE},
        )
        assert profile.timeout_seconds == _FULL_TIMEOUT_OVERRIDE


_AUDIT_MAX_BYTES_DEFAULT = 10_000_000
_AUDIT_BACKUPS_DEFAULT = 5
_AUDIT_MAX_BYTES_CUSTOM = 5_000_000
_AUDIT_BACKUPS_CUSTOM = 3


class TestAuditFields:
    def test_audit_defaults(self, tmp_path: Path) -> None:
        profile = resolve_profile("dev", _write(tmp_path, _MINIMAL_TOML))
        assert profile.audit_log is False
        assert profile.audit_log_file is None
        assert profile.audit_log_bodies is False
        assert profile.audit_log_raw is False
        assert profile.audit_log_max_bytes == _AUDIT_MAX_BYTES_DEFAULT
        assert profile.audit_log_backups == _AUDIT_BACKUPS_DEFAULT

    def test_audit_fields_from_file(self, tmp_path: Path) -> None:
        toml = """\
[profiles.dev]
base_url = "https://interacta.example.it"
audit_log = true
audit_log_bodies = true
audit_log_max_bytes = 5000000
audit_log_backups = 3
"""
        profile = resolve_profile("dev", _write(tmp_path, toml))
        assert profile.audit_log is True
        assert profile.audit_log_bodies is True
        assert profile.audit_log_max_bytes == _AUDIT_MAX_BYTES_CUSTOM
        assert profile.audit_log_backups == _AUDIT_BACKUPS_CUSTOM

    def test_audit_log_env_override(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PYNTERACTA_AUDIT_LOG", "true")
        profile = resolve_profile("dev", _write(tmp_path, _MINIMAL_TOML))
        assert profile.audit_log is True

    def test_audit_log_bodies_env_override(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PYNTERACTA_AUDIT_LOG_BODIES", "true")
        profile = resolve_profile("dev", _write(tmp_path, _MINIMAL_TOML))
        assert profile.audit_log_bodies is True

    def test_audit_override_wins_over_file(self, tmp_path: Path) -> None:
        profile = resolve_profile(
            "dev",
            _write(tmp_path, _MINIMAL_TOML),
            overrides={"audit_log": True, "audit_log_bodies": True},
        )
        assert profile.audit_log is True
        assert profile.audit_log_bodies is True


class TestXdgConfigDir:
    def test_default_returns_dot_config(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
        monkeypatch.setattr(sys, "platform", "linux")
        result = _xdg_config_dir()
        assert result == Path.home() / ".config" / "pynteracta"

    def test_xdg_config_home_override(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
        monkeypatch.setattr(sys, "platform", "linux")
        result = _xdg_config_dir()
        assert result == tmp_path / "pynteracta"

    def test_macos_uses_dot_config(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
        monkeypatch.setattr(sys, "platform", "darwin")
        result = _xdg_config_dir()
        assert result == Path.home() / ".config" / "pynteracta"

    def test_windows_uses_platformdirs(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sys, "platform", "win32")
        result = _xdg_config_dir()
        assert result == Path(platformdirs.user_config_dir("pynteracta"))


class TestPathExpansion:
    def test_service_account_key_tilde_expansion(self) -> None:
        profile = Profile(
            base_url="https://example.it",
            service_account_key=Path("~/.config/pynteracta/sa.json"),
        )
        expected = Path.home() / ".config" / "pynteracta" / "sa.json"
        assert profile.service_account_key == expected

    def test_token_cache_dir_tilde_expansion(self) -> None:
        profile = Profile(
            base_url="https://example.it",
            token_cache_dir=Path("~/.cache/pynteracta"),
        )
        expected = Path.home() / ".cache" / "pynteracta"
        assert profile.token_cache_dir == expected

    def test_audit_log_file_tilde_expansion(self) -> None:
        profile = Profile(
            base_url="https://example.it",
            audit_log_file=Path("~/logs/audit.log"),
        )
        expected = Path.home() / "logs" / "audit.log"
        assert profile.audit_log_file == expected

    def test_none_paths_remain_none(self) -> None:
        profile = Profile(
            base_url="https://example.it",
            service_account_key=None,
            token_cache_dir=None,
            audit_log_file=None,
        )
        assert profile.service_account_key is None
        assert profile.token_cache_dir is None
        assert profile.audit_log_file is None


class TestGoogleClientId:
    _ID = "000000000000-example.apps.googleusercontent.com"

    # criterio: 10-C04
    def test_read_from_profile(self, tmp_path: Path) -> None:
        cfg = _write(tmp_path, _MINIMAL_TOML + f'google_client_id = "{self._ID}"\n')
        assert resolve_profile("dev", cfg).google_client_id == self._ID

    # criterio: 10-C04
    def test_env_overrides_profile(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        cfg = _write(tmp_path, _MINIMAL_TOML + 'google_client_id = "file-id"\n')
        monkeypatch.setenv("PYNTERACTA_GOOGLE_CLIENT_ID", self._ID)
        assert resolve_profile("dev", cfg).google_client_id == self._ID

    # criterio: 10-C04
    def test_absent_is_none_and_existing_profiles_stay_valid(self, tmp_path: Path) -> None:
        cfg = _write(tmp_path, _FULL_TOML)
        assert resolve_profile("dev", cfg).google_client_id is None
        assert load_config(cfg).profiles["dev"].google_client_id is None


class TestConfigFilePath:
    def test_argument_wins(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PYNTERACTA_CONFIG_FILE", str(tmp_path / "env.toml"))
        assert config_file_path(tmp_path / "arg.toml") == tmp_path / "arg.toml"

    def test_env_variable(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PYNTERACTA_CONFIG_FILE", str(tmp_path / "env.toml"))
        assert config_file_path(None) == tmp_path / "env.toml"

    def test_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("PYNTERACTA_CONFIG_FILE", raising=False)
        assert config_file_path(None) == _xdg_config_dir() / "config.toml"


class TestWriteProfileFields:
    _CONN = Profile(base_url="https://interacta.example.it")  # type: ignore[arg-type]

    def test_missing_file_is_created(self, tmp_path: Path) -> None:
        path = tmp_path / "sub" / "config.toml"
        write_profile_fields(
            path, "nuovo", connection=self._CONN, fields={"auth_method": "google_oauth2"}
        )
        profile = load_config(path).profiles["nuovo"]
        assert str(profile.base_url).rstrip("/") == "https://interacta.example.it"
        assert profile.auth_method == "google_oauth2"
        assert "base_path" not in path.read_text(encoding="utf-8")
        assert "api_version" not in path.read_text(encoding="utf-8")

    def test_new_profile_writes_non_default_connection(self, tmp_path: Path) -> None:
        path = _write(tmp_path, _MINIMAL_TOML)
        conn = Profile(base_url="https://altro.example.it", base_path="/x", api_version=3)  # type: ignore[arg-type]
        write_profile_fields(path, "nuovo", connection=conn, fields={})
        profile = load_config(path).profiles["nuovo"]
        assert profile.base_path == "/x"
        assert profile.api_version == _FULL_API_VERSION
        assert "dev" in load_config(path).profiles

    def test_existing_profile_keeps_base_url_and_comments(self, tmp_path: Path) -> None:
        path = _write(tmp_path, "# commento\n" + _MINIMAL_TOML)
        conn = Profile(base_url="https://altro.example.it")  # type: ignore[arg-type]
        write_profile_fields(path, "dev", connection=conn, fields={"google_client_id": "id"})
        text = path.read_text(encoding="utf-8")
        assert "# commento" in text
        profile = load_config(path).profiles["dev"]
        assert str(profile.base_url).rstrip("/") == "https://interacta.example.it"
        assert profile.google_client_id == "id"


class TestResolveProfileName:
    # criterio: 10-C39
    def test_given_name_wins(self, tmp_path: Path) -> None:
        assert resolve_profile_name("x", _write(tmp_path, _FULL_TOML)) == "x"

    # criterio: 10-C39
    def test_current_profile(self, tmp_path: Path) -> None:
        assert resolve_profile_name(None, _write(tmp_path, _FULL_TOML)) == "dev"

    # criterio: 10-C39
    def test_default_without_file(self, tmp_path: Path) -> None:
        assert resolve_profile_name(None, tmp_path / "missing.toml") == "default"


class TestMcpServerTableCharacterization:
    """Comportamento di oggi che la spec 14 deve conservare (14-T01, caratterizzazione)."""

    _TOML = (
        _FULL_TOML
        + """
[mcp_server]
public_url = "https://mcp.example.org"
chiave_qualunque = 1
"""
    )

    def test_mcp_server_table_does_not_break_loading(self, tmp_path: Path) -> None:
        path = _write(tmp_path, self._TOML)
        cfg = load_config(path)
        assert list(cfg.profiles) == ["dev"]
        assert cfg.current_profile == "dev"
        with_table = resolve_profile("dev", config_file=path)
        without_table = resolve_profile("dev", config_file=_write(tmp_path, _FULL_TOML))
        assert with_table == without_table

    def test_mcp_env_vars_do_not_enter_the_profile(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        path = _write(tmp_path, _FULL_TOML)
        before = resolve_profile("dev", config_file=path)
        monkeypatch.setenv("PYNTERACTA_MCP_PUBLIC_URL", "https://mcp.example.org")
        monkeypatch.setenv("PYNTERACTA_MCP_PORT", "9999")
        monkeypatch.setenv("PYNTERACTA_MCP_PROFILE", "altro")
        assert resolve_profile("dev", config_file=path) == before
