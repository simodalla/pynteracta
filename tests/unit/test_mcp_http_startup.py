# SPDX-License-Identifier: Apache-2.0
"""Avvio del server MCP di rete: impostazioni, segreti, cartella dello stato (spec 14)."""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path
from typing import Any

import pytest

from pynteracta.config import load_config
from pynteracta.exceptions import ConfigurationError
from pynteracta.mcp_server.http_settings import (
    ALLOWED_KEYS,
    DEFAULTS,
    SecretBytes,
    load_secret_file,
    load_secrets,
    prepare_state_dir,
    resolve_http_settings,
)

POSIX = pytest.mark.skipif(sys.platform == "win32", reason="permessi POSIX")

_SECRET_VALUE = "segreto-finto-client-web"
_SERVER_KEY = b"chiave-del-server-finta-di-32-by"  # 32 byte


def _secret(tmp_path: Path, name: str, content: bytes, mode: int = 0o600) -> Path:
    path = tmp_path / name
    path.write_bytes(content)
    path.chmod(mode)
    return path


def _required(tmp_path: Path) -> dict[str, Any]:
    return {
        "public_url": "https://mcp.example.org",
        "web_client_id": "web-client.apps.googleusercontent.com",
        "client_secret_file": str(_secret(tmp_path, "client_secret", _SECRET_VALUE.encode())),
        "server_key_file": str(_secret(tmp_path, "server.key", _SERVER_KEY)),
    }


def _resolve(
    options: dict[str, Any] | None = None,
    environ: dict[str, str] | None = None,
    table: dict[str, Any] | None = None,
) -> Any:
    return resolve_http_settings(options or {}, environ or {}, table or {})


class TestSettings:
    # criterio: 14-C08
    @pytest.mark.parametrize(
        "url",
        ["http://intranet.example", "http://mcp.example.org:8765", "ftp://mcp.example.org"],
    )
    def test_plain_http_public_url_is_rejected(self, tmp_path: Path, url: str) -> None:
        with pytest.raises(ConfigurationError, match="public_url"):
            _resolve({**_required(tmp_path), "public_url": url})

    # criterio: 14-C08
    @pytest.mark.parametrize(
        ("url", "normalized"),
        [
            ("http://localhost:8765", "http://localhost:8765"),
            ("http://127.0.0.1:8765/", "http://127.0.0.1:8765"),
            ("https://mcp.example.org/", "https://mcp.example.org"),
            ("  https://mcp.example.org/base/ ", "https://mcp.example.org/base"),
        ],
    )
    def test_https_and_loopback_public_url_are_accepted(
        self, tmp_path: Path, url: str, normalized: str
    ) -> None:
        settings = _resolve({**_required(tmp_path), "public_url": url})
        assert settings.public_url == normalized

    # criterio: 14-C09
    @pytest.mark.parametrize(
        "name", ["public_url", "web_client_id", "client_secret_file", "server_key_file"]
    )
    def test_missing_required_setting_is_named(self, tmp_path: Path, name: str) -> None:
        options = _required(tmp_path)
        del options[name]
        with pytest.raises(ConfigurationError, match=name):
            _resolve(options)

    # criterio: 14-C13
    @pytest.mark.parametrize(
        ("name", "table_value", "env_value", "option_value"),
        [
            ("public_url", "https://t.example", "https://e.example", "https://o.example"),
            ("port", 1111, "2222", 3333),
            ("rate_limit", 10, "20", 30),
            ("profile", "da-tabella", "da-variabile", "da-opzione"),
        ],
    )
    def test_precedence(
        self, tmp_path: Path, name: str, table_value: Any, env_value: str, option_value: Any
    ) -> None:
        env_name = f"PYNTERACTA_MCP_{name.upper()}"
        base = _required(tmp_path)
        if name == "public_url":
            del base["public_url"]
        table = {name: table_value}
        env = {env_name: env_value}
        option = {name: option_value}
        expected_by_level = [
            (option, env, table, option_value),
            ({}, env, table, env_value),
            ({}, {}, table, table_value),
        ]
        for options, environ, tab, value in expected_by_level:
            settings = resolve_http_settings({**base, **options}, environ, tab)
            got = getattr(settings, name)
            assert str(got) == str(value), (name, options, environ, tab)

    # criterio: 14-C13
    def test_defaults(self, tmp_path: Path) -> None:
        settings = _resolve(_required(tmp_path))
        assert settings.profile is None
        assert settings.host == "127.0.0.1"
        assert settings.port == 8765  # noqa: PLR2004
        assert settings.session_idle_timeout == 3600  # noqa: PLR2004
        assert settings.max_sessions == 200  # noqa: PLR2004
        assert settings.rate_limit == 60  # noqa: PLR2004
        assert settings.tls_cert_file is None
        assert settings.tls_key_file is None
        assert settings.state_dir.name == "mcp-server"
        assert settings.state_dir.parent.name == "pynteracta"
        assert DEFAULTS["port"] == 8765  # noqa: PLR2004

    def test_empty_env_var_is_ignored(self, tmp_path: Path) -> None:
        settings = _resolve(_required(tmp_path), {"PYNTERACTA_MCP_PORT": ""})
        assert settings.port == 8765  # noqa: PLR2004

    @pytest.mark.parametrize(
        ("name", "value"),
        [("port", "abc"), ("port", 0), ("port", 70000), ("max_sessions", 0), ("rate_limit", -1)],
    )
    def test_invalid_numbers_are_named(self, tmp_path: Path, name: str, value: Any) -> None:
        with pytest.raises(ConfigurationError, match=name):
            _resolve({**_required(tmp_path), name: value})

    # criterio: 14-C12
    @pytest.mark.parametrize("given", ["tls_cert_file", "tls_key_file"])
    def test_tls_needs_both_files(self, tmp_path: Path, given: str) -> None:
        options = {**_required(tmp_path), given: str(tmp_path / "x.pem")}
        with pytest.raises(ConfigurationError, match="tls_cert_file"):
            _resolve(options)

    # criterio: 14-C14
    @pytest.mark.parametrize("key", ["client_secret", "server_key", "tls_key", "foo"])
    def test_unknown_table_key_is_named_without_its_value(self, tmp_path: Path, key: str) -> None:
        with pytest.raises(ConfigurationError) as info:
            _resolve(_required(tmp_path), table={key: _SECRET_VALUE})
        assert key in str(info.value)
        assert _SECRET_VALUE not in str(info.value)

    # criterio: 14-C14
    def test_no_setting_takes_a_secret_value(self) -> None:
        assert "client_secret" not in ALLOWED_KEYS
        assert "server_key" not in ALLOWED_KEYS
        assert "tls_key" not in ALLOWED_KEYS
        secret_settings = {"client_secret_file", "server_key_file", "tls_key_file"}
        assert secret_settings <= ALLOWED_KEYS

    # criterio: 14-C14
    def test_unknown_option_is_rejected(self, tmp_path: Path) -> None:
        with pytest.raises(ConfigurationError, match="client_secret"):
            _resolve({**_required(tmp_path), "client_secret": _SECRET_VALUE})


class TestSecrets:
    # criterio: 14-C10
    @POSIX
    @pytest.mark.parametrize("problem", ["missing", "empty", "open"])
    @pytest.mark.parametrize("name", ["client_secret_file", "server_key_file", "tls_key_file"])
    def test_bad_secret_file_is_named_without_its_content(
        self, tmp_path: Path, name: str, problem: str
    ) -> None:
        options = _required(tmp_path)
        cert = _secret(tmp_path, "cert.pem", b"-----BEGIN CERTIFICATE-----", 0o644)
        key = _secret(tmp_path, "key.pem", _SECRET_VALUE.encode())
        options |= {"tls_cert_file": str(cert), "tls_key_file": str(key)}
        path = Path(options[name])
        if problem == "missing":
            path.unlink()
        elif problem == "empty":
            path.write_bytes(b"")
        else:
            path.chmod(0o644)
        settings = _resolve(options)
        with pytest.raises(ConfigurationError) as info:
            load_secrets(settings)
        assert str(path) in str(info.value)
        assert _SECRET_VALUE not in str(info.value)

    # criterio: 14-C10
    @POSIX
    def test_short_server_key_is_rejected(self, tmp_path: Path) -> None:
        options = _required(tmp_path)
        Path(options["server_key_file"]).write_bytes(b"x" * 31)
        with pytest.raises(ConfigurationError, match="32 bytes"):
            load_secrets(_resolve(options))

    @POSIX
    def test_secrets_are_loaded(self, tmp_path: Path) -> None:
        options = _required(tmp_path)
        Path(options["client_secret_file"]).write_bytes(_SECRET_VALUE.encode() + b"\n")
        secrets = load_secrets(_resolve(options))
        assert secrets.client_secret.reveal() == _SECRET_VALUE.encode()
        assert secrets.server_key.reveal() == _SERVER_KEY

    def test_secret_repr_is_redacted(self) -> None:
        secret = SecretBytes(_SECRET_VALUE.encode())
        assert _SECRET_VALUE not in repr(secret)
        assert _SECRET_VALUE not in str(secret)

    def test_windows_skips_permission_check_with_a_warning(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _secret(tmp_path, "s", b"valore", 0o644)
        monkeypatch.setattr("pynteracta.mcp_server.http_settings._is_posix", lambda: False)
        warnings: list[str] = []
        assert load_secret_file(path, "client_secret_file", warn=warnings.append).reveal() == (
            b"valore"
        )
        assert warnings
        assert "valore" not in " ".join(warnings)


class TestStateDir:
    # criterio: 14-C11
    @POSIX
    def test_open_state_dir_is_rejected(self, tmp_path: Path) -> None:
        state = tmp_path / "state"
        state.mkdir(mode=0o755)
        state.chmod(0o755)
        with pytest.raises(ConfigurationError, match=str(state)):
            prepare_state_dir(state)

    # criterio: 14-C11
    @POSIX
    def test_missing_state_dir_is_created_private(self, tmp_path: Path) -> None:
        state = tmp_path / "a" / "state"
        old = os.umask(0o022)
        try:
            prepare_state_dir(state)
        finally:
            os.umask(old)
        assert stat.S_IMODE(state.stat().st_mode) == 0o700  # noqa: PLR2004

    @POSIX
    def test_private_state_dir_is_accepted(self, tmp_path: Path) -> None:
        state = tmp_path / "state"
        state.mkdir(mode=0o700)
        prepare_state_dir(state)


def test_config_keeps_the_mcp_server_table_raw(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        '[mcp_server]\npublic_url = "https://mcp.example.org"\nfoo = 1\n', encoding="utf-8"
    )
    assert load_config(path).mcp_server == {"public_url": "https://mcp.example.org", "foo": 1}
    assert load_config(tmp_path / "missing.toml").mcp_server == {}
