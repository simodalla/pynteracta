# SPDX-License-Identifier: Apache-2.0
"""Avvio del server MCP di rete: impostazioni, segreti, cartella dello stato (spec 14)."""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path
from typing import Any

import pytest
from fastmcp import FastMCP
from mcp_helpers import GOOGLE_PROFILE, SA_PROFILE, write_config

from pynteracta import mcp_server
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
from pynteracta.mcp_server.writes import WriteGroup, WritePolicy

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
    # criterio: 18-C17
    @pytest.mark.parametrize(
        ("name", "table_value", "env_value", "option_value"),
        [
            ("public_url", "https://t.example", "https://e.example", "https://o.example"),
            ("port", 1111, "2222", 3333),
            ("rate_limit", 10, "20", 30),
            ("client_registration_ttl", 100, "200", 300),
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

    # criterio: 18-C17
    def test_client_registration_ttl_defaults_to_thirty_days(self, tmp_path: Path) -> None:
        settings = _resolve(_required(tmp_path))
        assert settings.client_registration_ttl == 30 * 24 * 3600
        assert isinstance(settings.client_registration_ttl, int)

    # criterio: 18-C17
    @pytest.mark.parametrize("value", ["abc", 0, -1, "0", 1.5, "1.5", True, "nan"])
    @pytest.mark.parametrize("origin", ["option", "env", "file"])
    def test_invalid_client_registration_ttl_is_named(
        self, tmp_path: Path, value: Any, origin: str
    ) -> None:
        options, environ, table = _required(tmp_path), {}, {}
        if origin == "option":
            options["client_registration_ttl"] = value
        elif origin == "env":
            environ["PYNTERACTA_MCP_CLIENT_REGISTRATION_TTL"] = str(value)
        else:
            table["client_registration_ttl"] = value
        with pytest.raises(ConfigurationError, match="client_registration_ttl"):
            resolve_http_settings(options, environ, table)

    @pytest.mark.parametrize("value", [10 * 365 * 24 * 3600 + 1, "999999999999", 10**15])
    def test_client_registration_ttl_beyond_ten_years_is_refused(
        self, tmp_path: Path, value: Any
    ) -> None:
        """Oltre il massimo la scadenza non si calcola più e la registrazione darebbe 500."""
        with pytest.raises(ConfigurationError, match="client_registration_ttl"):
            _resolve({**_required(tmp_path), "client_registration_ttl": value})

    def test_client_registration_ttl_of_ten_years_is_accepted(self, tmp_path: Path) -> None:
        ten_years = 10 * 365 * 24 * 3600
        settings = _resolve({**_required(tmp_path), "client_registration_ttl": ten_years})
        assert settings.client_registration_ttl == ten_years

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


class TestReviewFixes:
    """Correzioni minori della revisione del codice (task 14-T28)."""

    # criterio: 14-C49
    def test_missing_tls_certificate_is_named(self, tmp_path: Path) -> None:
        options = _required(tmp_path)
        key = _secret(tmp_path, "key.pem", _SECRET_VALUE.encode())
        cert = tmp_path / "manca.pem"
        options |= {"tls_cert_file": str(cert), "tls_key_file": str(key)}
        with pytest.raises(ConfigurationError) as info:
            load_secrets(_resolve(options))
        assert "tls_cert_file" in str(info.value)
        assert str(cert) in str(info.value)

    # criterio: 14-C49
    @POSIX
    @pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root legge tutto")
    @pytest.mark.parametrize("name", ["client_secret_file", "server_key_file", "tls_cert_file"])
    def test_unreadable_file_is_named_without_its_content(self, tmp_path: Path, name: str) -> None:
        options = _required(tmp_path)
        cert = _secret(tmp_path, "cert.pem", b"-----BEGIN CERTIFICATE-----", 0o644)
        key = _secret(tmp_path, "key.pem", _SECRET_VALUE.encode())
        options |= {"tls_cert_file": str(cert), "tls_key_file": str(key)}
        path = Path(options[name])
        path.chmod(0o000)
        try:
            with pytest.raises(ConfigurationError) as info:
                load_secrets(_resolve(options))
        finally:
            path.chmod(0o600)
        assert name in str(info.value)
        assert str(path) in str(info.value)
        assert _SECRET_VALUE not in str(info.value)

    # criterio: 14-C53
    @pytest.mark.parametrize(
        ("name", "value"),
        [
            ("port", True),
            ("port", 8765.9),
            ("port", "8765.9"),
            ("max_sessions", True),
            ("max_sessions", 2.5),
            ("rate_limit", False),
            ("session_idle_timeout", "nan"),
            ("session_idle_timeout", float("nan")),
            ("session_idle_timeout", "inf"),
            ("session_idle_timeout", True),
        ],
    )
    def test_invalid_numbers_are_rejected(self, tmp_path: Path, name: str, value: Any) -> None:
        with pytest.raises(ConfigurationError, match=name):
            _resolve({**_required(tmp_path), name: value})

    # criterio: 14-C53
    def test_whole_decimal_is_accepted(self, tmp_path: Path) -> None:
        settings = _resolve({**_required(tmp_path), "port": 8765.0, "max_sessions": "3"})
        assert (settings.port, settings.max_sessions) == (8765, 3)
        assert isinstance(settings.port, int)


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


def _serve_options(tmp_path: Path) -> dict[str, Any]:
    secrets = tmp_path / "segreti"
    secrets.mkdir()
    return {
        "public_url": "http://localhost:8765",
        "web_client_id": "web-client.apps.googleusercontent.com",
        "client_secret_file": str(_secret(secrets, "client_secret", _SECRET_VALUE.encode())),
        "server_key_file": str(_secret(secrets, "server.key", _SERVER_KEY)),
        "state_dir": str(tmp_path / "stato"),
    }


@pytest.fixture
def run_probe(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Sostituisce l'avvio di uvicorn: registra app e impostazioni, non apre porte."""
    from pynteracta.mcp_server import http_server  # noqa: PLC0415

    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(
        http_server, "run_http", lambda app, settings: calls.append({"settings": settings})
    )
    return calls


@pytest.mark.usefixtures("clean_logging")
class TestServe:
    # criterio: 14-C05
    def test_service_account_profile_is_rejected(
        self, tmp_path: Path, run_probe: list[dict[str, Any]]
    ) -> None:
        with pytest.raises(ConfigurationError, match="personal identity"):
            mcp_server.serve(
                SA_PROFILE,
                transport="http",
                http=_serve_options(tmp_path),
                config_file=write_config(tmp_path),
            )
        assert run_probe == []

    # criterio: 15-C09
    def test_task_writes_start(self, tmp_path: Path, run_probe: list[dict[str, Any]]) -> None:
        mcp_server.serve(
            GOOGLE_PROFILE,
            enable_task_writes=True,
            transport="http",
            http=_serve_options(tmp_path),
            config_file=write_config(tmp_path),
        )
        (started,) = run_probe
        assert started["settings"].policy.groups == frozenset({WriteGroup.TASKS})

    # criterio: 15-C09
    # criterio: 15-C43
    def test_write_groups_start(self, tmp_path: Path, run_probe: list[dict[str, Any]]) -> None:
        mcp_server.serve(
            GOOGLE_PROFILE,
            transport="http",
            http=_serve_options(tmp_path),
            config_file=write_config(tmp_path),
            enable_writes=["comments,posts"],
            write_communities=["12"],
            max_writes="5",
            dry_run_writes=True,
        )
        (started,) = run_probe
        assert started["settings"].policy == WritePolicy(
            groups=frozenset({WriteGroup.COMMENTS, WriteGroup.POSTS}),
            communities=frozenset({12}),
            max_writes=5,
            dry_run=True,
        )

    # criterio: 15-C08
    def test_arguments_win_over_the_table(
        self, tmp_path: Path, run_probe: list[dict[str, Any]]
    ) -> None:
        config = write_config(tmp_path)
        config.write_text(
            config.read_text(encoding="utf-8")
            + '\n[mcp_server]\nenable_writes = ["workflow"]\nwrite_communities = [34]\n'
            "max_writes = 3\n",
            encoding="utf-8",
        )
        mcp_server.serve(
            GOOGLE_PROFILE,
            transport="http",
            http=_serve_options(tmp_path),
            config_file=config,
            write_communities=["12"],
        )
        policy = run_probe[0]["settings"].policy
        assert policy.groups == frozenset({WriteGroup.WORKFLOW})
        assert policy.communities == frozenset({12})
        assert policy.max_writes == 3  # noqa: PLR2004

    # criterio: 15-C05
    def test_groups_without_allowlist_are_rejected(
        self, tmp_path: Path, run_probe: list[dict[str, Any]]
    ) -> None:
        with pytest.raises(ConfigurationError, match="--write-communities"):
            mcp_server.serve(
                GOOGLE_PROFILE,
                transport="http",
                http=_serve_options(tmp_path),
                config_file=write_config(tmp_path),
                enable_writes=["comments"],
            )
        assert run_probe == []

    # criterio: 15-C39
    def test_audit_with_bodies_stays_rejected_with_groups(
        self, tmp_path: Path, run_probe: list[dict[str, Any]]
    ) -> None:
        config = write_config(tmp_path, extra="audit_log = true\naudit_log_bodies = true\n")
        with pytest.raises(ConfigurationError, match="audit_log_bodies"):
            mcp_server.serve(
                GOOGLE_PROFILE,
                transport="http",
                http=_serve_options(tmp_path),
                config_file=config,
                enable_writes=["comments"],
                write_communities=["12"],
            )
        assert run_probe == []

    # criterio: 14-C07
    @pytest.mark.parametrize("setting", ["audit_log_bodies", "audit_log_raw"])
    def test_audit_with_bodies_or_raw_is_rejected(
        self, tmp_path: Path, run_probe: list[dict[str, Any]], setting: str
    ) -> None:
        config = write_config(tmp_path, extra=f"audit_log = true\n{setting} = true\n")
        with pytest.raises(ConfigurationError, match=setting):
            mcp_server.serve(
                GOOGLE_PROFILE, transport="http", http=_serve_options(tmp_path), config_file=config
            )
        assert run_probe == []

    # criterio: 14-C08
    def test_valid_settings_reach_the_listener(
        self, tmp_path: Path, run_probe: list[dict[str, Any]]
    ) -> None:
        mcp_server.serve(
            GOOGLE_PROFILE,
            transport="http",
            http=_serve_options(tmp_path),
            config_file=write_config(tmp_path),
        )
        (call,) = run_probe
        assert call["settings"].public_url == "http://localhost:8765"
        assert stat.S_IMODE((tmp_path / "stato").stat().st_mode) == 0o700  # noqa: PLR2004

    def test_profile_comes_from_the_mcp_server_table(
        self, tmp_path: Path, run_probe: list[dict[str, Any]]
    ) -> None:
        config = write_config(tmp_path, current=SA_PROFILE)
        config.write_text(
            config.read_text(encoding="utf-8") + f'\n[mcp_server]\nprofile = "{GOOGLE_PROFILE}"\n',
            encoding="utf-8",
        )
        mcp_server.serve(transport="http", http=_serve_options(tmp_path), config_file=config)
        assert run_probe[0]["settings"].profile == GOOGLE_PROFILE

    def test_network_options_with_stdio_are_rejected(self, tmp_path: Path) -> None:
        with pytest.raises(ConfigurationError, match="--transport http"):
            mcp_server.serve(
                GOOGLE_PROFILE, http=_serve_options(tmp_path), config_file=write_config(tmp_path)
            )


@pytest.fixture
def fake_stdio_run(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    calls: list[Any] = []

    def run(self: Any, transport: Any = None, **_kwargs: Any) -> None:
        calls.append(transport)

    monkeypatch.setattr(FastMCP, "run", run)
    return calls


@pytest.mark.usefixtures("clean_logging")
class TestServeStdio:
    # criterio: 14-C01
    # criterio: 14-C41
    @pytest.mark.parametrize("transport", [None, "stdio"])
    def test_stdio_is_the_default(
        self, tmp_path: Path, fake_stdio_run: list[Any], transport: str | None
    ) -> None:
        kwargs = {} if transport is None else {"transport": transport}
        mcp_server.serve(SA_PROFILE, config_file=write_config(tmp_path), **kwargs)
        assert fake_stdio_run == ["stdio"]


class TestWriteSettings:
    # criterio: 15-C08
    @pytest.mark.parametrize(
        ("name", "table_value", "env_value", "option_value", "expected"),
        [
            (
                "enable_writes",
                ["tasks"],
                "comments, posts",
                ["workflow"],
                (
                    frozenset({WriteGroup.TASKS}),
                    frozenset({WriteGroup.COMMENTS, WriteGroup.POSTS}),
                    frozenset({WriteGroup.WORKFLOW}),
                ),
            ),
            (
                "write_communities",
                [12, 13],
                "14,15",
                ["16"],
                (frozenset({12, 13}), frozenset({14, 15}), frozenset({16})),
            ),
            ("max_writes", 3, "4", 5, (3, 4, 5)),
            ("dry_run_writes", True, "false", True, (True, False, True)),
        ],
    )
    def test_precedence(  # noqa: PLR0913, PLR0917
        self,
        tmp_path: Path,
        name: str,
        table_value: Any,
        env_value: str,
        option_value: Any,
        expected: tuple[Any, Any, Any],
    ) -> None:
        base = {**_required(tmp_path), "write_communities": None}
        if name != "write_communities":
            base["write_communities"] = ["99"]
        env_name = f"PYNTERACTA_MCP_{name.upper()}"
        from_table, from_env, from_option = expected
        levels = [
            ({name: option_value}, {env_name: env_value}, {name: table_value}, from_option),
            ({}, {env_name: env_value}, {name: table_value}, from_env),
            ({}, {}, {name: table_value}, from_table),
        ]
        for options, environ, table, value in levels:
            settings = resolve_http_settings({**base, **options}, environ, table)
            assert getattr(settings, name) == value, (options, environ, table)

    # criterio: 15-C08
    def test_defaults(self, tmp_path: Path) -> None:
        settings = _resolve(_required(tmp_path))
        assert settings.enable_writes == frozenset()
        assert settings.write_communities == frozenset()
        assert settings.max_writes == 20  # noqa: PLR2004
        assert settings.dry_run_writes is False
        assert settings.policy == WritePolicy()

    # criterio: 15-C08
    def test_policy(self, tmp_path: Path) -> None:
        settings = _resolve(
            {**_required(tmp_path), "enable_writes": ["tasks,comments"]},
            {"PYNTERACTA_MCP_WRITE_COMMUNITIES": "12", "PYNTERACTA_MCP_DRY_RUN_WRITES": "TRUE"},
            {"max_writes": 7},
        )
        assert settings.policy == WritePolicy(
            groups=frozenset({WriteGroup.TASKS, WriteGroup.COMMENTS}),
            communities=frozenset({12}),
            max_writes=7,
            dry_run=True,
        )

    # criterio: 15-C08
    @pytest.mark.parametrize(
        ("options", "environ", "table", "name"),
        [
            ({"enable_writes": ["tasks", "admin"]}, {}, {}, "enable_writes"),
            ({}, {"PYNTERACTA_MCP_ENABLE_WRITES": "tasks,boh"}, {}, "enable_writes"),
            ({}, {}, {"enable_writes": "tasks"}, "enable_writes"),
            ({}, {}, {"enable_writes": ["tasks", 3]}, "enable_writes"),
            ({}, {"PYNTERACTA_MCP_WRITE_COMMUNITIES": "12,x"}, {}, "write_communities"),
            ({}, {}, {"write_communities": [12, 0]}, "write_communities"),
            ({}, {}, {"write_communities": 12}, "write_communities"),
            ({}, {}, {"write_communities": [True]}, "write_communities"),
            ({"max_writes": 0}, {}, {}, "max_writes"),
            ({}, {"PYNTERACTA_MCP_MAX_WRITES": "1.5"}, {}, "max_writes"),
            ({}, {}, {"max_writes": True}, "max_writes"),
            ({}, {"PYNTERACTA_MCP_DRY_RUN_WRITES": "1"}, {}, "dry_run_writes"),
            ({}, {"PYNTERACTA_MCP_DRY_RUN_WRITES": "yes"}, {}, "dry_run_writes"),
            ({}, {}, {"dry_run_writes": "true"}, "dry_run_writes"),
            ({}, {}, {"dry_run_writes": 1}, "dry_run_writes"),
        ],
    )
    def test_invalid_values_name_the_setting(
        self,
        tmp_path: Path,
        options: dict[str, Any],
        environ: dict[str, str],
        table: dict[str, Any],
        name: str,
    ) -> None:
        with pytest.raises(ConfigurationError, match=name):
            _resolve({**_required(tmp_path), **options}, environ, table)

    # criterio: 15-C05
    @pytest.mark.parametrize("group", ["comments", "posts", "workflow"])
    def test_groups_beyond_tasks_need_the_allowlist(self, tmp_path: Path, group: str) -> None:
        with pytest.raises(ConfigurationError, match="--write-communities"):
            _resolve({**_required(tmp_path), "enable_writes": [group]})

    # criterio: 15-C05
    def test_tasks_alone_need_no_allowlist(self, tmp_path: Path) -> None:
        settings = _resolve({**_required(tmp_path)}, {}, {"enable_writes": ["tasks"]})
        assert settings.policy.groups == frozenset({WriteGroup.TASKS})

    # criterio: 15-C08
    def test_write_keys_are_allowed_in_the_table(self) -> None:
        assert {"enable_writes", "write_communities", "max_writes", "dry_run_writes"} <= (
            ALLOWED_KEYS
        )
