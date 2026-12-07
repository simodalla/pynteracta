# SPDX-License-Identifier: Apache-2.0
"""Comando ``pynteracta mcp serve`` (spec 11)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from mcp_helpers import GOOGLE_PROFILE, SA_PROFILE, write_config
from typer.testing import CliRunner

from pynteracta import mcp_server
from pynteracta.cli import app
from pynteracta.cli._common import EXIT_CONFIG

pytestmark = pytest.mark.usefixtures("clean_logging")

_TIMEOUT = 12.5


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def fake_serve(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Sostituisce ``mcp_server.serve`` e registra gli argomenti ricevuti."""
    calls: list[dict[str, Any]] = []

    def serve(profile_name: str | None = None, **kwargs: Any) -> None:
        calls.append({"profile_name": profile_name, **kwargs})

    monkeypatch.setattr(mcp_server, "serve", serve)
    return calls


class TestMcpServeErrors:
    # criterio: 11-C01
    def test_without_the_extra_exits_2_and_names_it(
        self, runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(sys.modules, "fastmcp", None)
        result = runner.invoke(app, ["--config-file", str(write_config(tmp_path)), "mcp", "serve"])
        assert result.exit_code == EXIT_CONFIG
        assert "pynteracta[mcp]" in result.stderr
        assert result.stdout == ""

    # criterio: 11-C02
    def test_unknown_profile_exits_2(self, runner: CliRunner, tmp_path: Path) -> None:
        result = runner.invoke(
            app, ["--config-file", str(write_config(tmp_path)), "mcp", "serve", "--profile", "nope"]
        )
        assert result.exit_code == EXIT_CONFIG
        assert "Profile 'nope' not found" in result.stderr
        assert result.stdout == ""

    # criterio: 11-C02
    def test_global_profile_option_is_checked_too(self, runner: CliRunner, tmp_path: Path) -> None:
        result = runner.invoke(
            app, ["--config-file", str(write_config(tmp_path)), "--profile", "nope", "mcp", "serve"]
        )
        assert result.exit_code == EXIT_CONFIG
        assert "Profile 'nope' not found" in result.stderr
        assert result.stdout == ""

    # criterio: 11-C02
    def test_profile_without_tenant_address_exits_2(
        self, runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("PYNTERACTA_BASE_URL", raising=False)
        config_file = write_config(tmp_path, extra='\n[profiles.empty]\ntoken_cache = "memory"\n')
        result = runner.invoke(
            app, ["--config-file", str(config_file), "mcp", "serve", "--profile", "empty"]
        )
        assert result.exit_code == EXIT_CONFIG
        assert "base_url" in result.stderr
        assert result.stdout == ""

    # criterio: 11-C02
    def test_missing_configuration_exits_2(
        self, runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("PYNTERACTA_BASE_URL", raising=False)
        result = runner.invoke(
            app, ["--config-file", str(tmp_path / "missing.toml"), "mcp", "serve"]
        )
        assert result.exit_code == EXIT_CONFIG
        assert "base_url" in result.stderr
        assert result.stdout == ""


class TestMcpServeArguments:
    def test_defaults(
        self, runner: CliRunner, tmp_path: Path, fake_serve: list[dict[str, Any]]
    ) -> None:
        config_file = write_config(tmp_path)
        result = runner.invoke(app, ["--config-file", str(config_file), "mcp", "serve"])
        assert result.exit_code == 0, result.output
        assert fake_serve == [
            {
                "profile_name": None,
                "enable_task_writes": False,
                "log_level": None,
                "config_file": config_file,
                "overrides": {},
            }
        ]

    def test_profile_flag_and_global_options(
        self, runner: CliRunner, tmp_path: Path, fake_serve: list[dict[str, Any]]
    ) -> None:
        config_file = write_config(tmp_path)
        result = runner.invoke(
            app,
            [
                "--config-file",
                str(config_file),
                "--profile",
                SA_PROFILE,
                "--base-url",
                "https://other.example.com",
                "--timeout",
                str(_TIMEOUT),
                "--log-level",
                "debug",
                "--audit-log",
                "mcp",
                "serve",
                "--profile",
                GOOGLE_PROFILE,
                "--enable-task-writes",
            ],
        )
        assert result.exit_code == 0, result.output
        (call,) = fake_serve
        # L'opzione del comando vince su quella globale.
        assert call["profile_name"] == GOOGLE_PROFILE
        assert call["enable_task_writes"] is True
        assert call["log_level"] == "DEBUG"
        assert call["config_file"] == config_file
        assert call["overrides"] == {
            "base_url": "https://other.example.com",
            "timeout_seconds": _TIMEOUT,
            "log_level": "DEBUG",
            "audit_log": True,
        }

    def test_global_profile_is_used_without_the_command_option(
        self, runner: CliRunner, tmp_path: Path, fake_serve: list[dict[str, Any]]
    ) -> None:
        result = runner.invoke(
            app,
            ["--config-file", str(write_config(tmp_path)), "--profile", SA_PROFILE, "mcp", "serve"],
        )
        assert result.exit_code == 0, result.output
        assert fake_serve[0]["profile_name"] == SA_PROFILE

    def test_writes_cannot_be_enabled_from_the_environment(
        self,
        runner: CliRunner,
        tmp_path: Path,
        fake_serve: list[dict[str, Any]],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("PYNTERACTA_ENABLE_TASK_WRITES", "true")
        monkeypatch.setenv("PYNTERACTA_MCP_ENABLE_TASK_WRITES", "1")
        result = runner.invoke(app, ["--config-file", str(write_config(tmp_path)), "mcp", "serve"])
        assert result.exit_code == 0, result.output
        assert fake_serve[0]["enable_task_writes"] is False

    def test_help_is_in_english(self, runner: CliRunner) -> None:
        result = runner.invoke(app, ["mcp", "serve", "--help"])
        assert result.exit_code == 0, result.output
        assert "--enable-task-writes" in result.output
        assert "--profile" in result.output
        assert "MCP server" in result.output
        group = runner.invoke(app, ["--help"])
        assert "mcp" in group.output


_NETWORK_OPTIONS: list[tuple[str, str]] = [
    ("--host", "0.0.0.0"),
    ("--port", "9000"),
    ("--public-url", "https://mcp.example.org"),
    ("--web-client-id", "web-client"),
    ("--client-secret-file", "/tmp/client_secret"),
    ("--server-key-file", "/tmp/server.key"),
    ("--state-dir", "/tmp/stato"),
    ("--tls-cert-file", "/tmp/cert.pem"),
    ("--tls-key-file", "/tmp/key.pem"),
    ("--session-idle-timeout", "60"),
    ("--max-sessions", "5"),
    ("--rate-limit", "10"),
    ("--client-registration-ttl", "86400"),
]


class TestMcpServeNetwork:
    # criterio: 14-C04
    @pytest.mark.parametrize(("option", "value"), _NETWORK_OPTIONS)
    def test_network_option_with_stdio_exits_2(
        self,
        runner: CliRunner,
        tmp_path: Path,
        fake_serve: list[dict[str, Any]],
        option: str,
        value: str,
    ) -> None:
        result = runner.invoke(
            app,
            [
                "--config-file",
                str(write_config(tmp_path)),
                "mcp",
                "serve",
                "--transport",
                "stdio",
                option,
                value,
            ],
        )
        assert result.exit_code == EXIT_CONFIG
        assert "--transport http" in result.stderr
        assert fake_serve == []

    def test_options_reach_serve_unchanged(
        self, runner: CliRunner, tmp_path: Path, fake_serve: list[dict[str, Any]]
    ) -> None:
        result = runner.invoke(
            app,
            [
                "--config-file",
                str(write_config(tmp_path)),
                "mcp",
                "serve",
                "--transport",
                "http",
                "--public-url",
                "https://mcp.example.org",
                "--port",
                "9000",
            ],
        )
        assert result.exit_code == 0, result.stderr
        (call,) = fake_serve
        assert call["transport"] == "http"
        assert call["http"] == {"public_url": "https://mcp.example.org", "port": 9000}

    # criterio: 18-C17
    def test_client_registration_ttl_reaches_serve(
        self, runner: CliRunner, tmp_path: Path, fake_serve: list[dict[str, Any]]
    ) -> None:
        result = runner.invoke(
            app,
            [
                "--config-file",
                str(write_config(tmp_path)),
                "mcp",
                "serve",
                "--transport",
                "http",
                "--client-registration-ttl",
                "86400",
            ],
        )
        assert result.exit_code == 0, result.stderr
        assert fake_serve[0]["http"] == {"client_registration_ttl": 86400}

    # criterio: 18-C17
    @pytest.mark.parametrize("value", ["abc", "1.5"])
    def test_client_registration_ttl_must_be_a_whole_number(
        self, runner: CliRunner, tmp_path: Path, fake_serve: list[dict[str, Any]], value: str
    ) -> None:
        result = runner.invoke(
            app,
            [
                "--config-file",
                str(write_config(tmp_path)),
                "mcp",
                "serve",
                "--transport",
                "http",
                "--client-registration-ttl",
                value,
            ],
        )
        assert result.exit_code == EXIT_CONFIG
        assert "--client-registration-ttl" in result.stderr
        assert fake_serve == []

    def test_stdio_call_is_unchanged(
        self, runner: CliRunner, tmp_path: Path, fake_serve: list[dict[str, Any]]
    ) -> None:
        result = runner.invoke(app, ["--config-file", str(write_config(tmp_path)), "mcp", "serve"])
        assert result.exit_code == 0, result.stderr
        (call,) = fake_serve
        assert "transport" not in call
        assert "http" not in call

    # criterio: 14-C05
    # criterio: 15-C05
    # criterio: 14-C09
    @pytest.mark.parametrize(
        ("extra", "message"),
        [
            (["--profile", SA_PROFILE], "personal identity"),
            (["--profile", GOOGLE_PROFILE, "--enable-writes", "comments"], "--write-communities"),
            (["--profile", GOOGLE_PROFILE], "public_url"),
            # criterio: 18-C17
            (
                ["--profile", GOOGLE_PROFILE, "--client-registration-ttl", "0"],
                "client_registration_ttl",
            ),
            (
                ["--profile", GOOGLE_PROFILE, "--client-registration-ttl", "-5"],
                "client_registration_ttl",
            ),
        ],
        ids=["service_account", "writes", "missing_setting", "ttl_zero", "ttl_negative"],
    )
    def test_network_refusals_exit_2(
        self,
        runner: CliRunner,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        extra: list[str],
        message: str,
    ) -> None:
        for name in ("PUBLIC_URL", "WEB_CLIENT_ID", "CLIENT_SECRET_FILE", "SERVER_KEY_FILE"):
            monkeypatch.delenv(f"PYNTERACTA_MCP_{name}", raising=False)
        options = (
            []
            if message == "public_url"
            else [
                "--public-url",
                "http://localhost:8765",
                "--web-client-id",
                "web-client",
                "--client-secret-file",
                str(tmp_path / "missing"),
                "--server-key-file",
                str(tmp_path / "missing"),
            ]
        )
        result = runner.invoke(
            app,
            [
                "--config-file",
                str(write_config(tmp_path)),
                "mcp",
                "serve",
                "--transport",
                "http",
                *options,
                *extra,
            ],
        )
        assert result.exit_code == EXIT_CONFIG
        assert message in result.stderr
        assert result.stdout == ""

    # criterio: 14-C03
    def test_without_the_extra_exits_2(
        self, runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(sys.modules, "fastmcp", None)
        result = runner.invoke(
            app,
            ["--config-file", str(write_config(tmp_path)), "mcp", "serve", "--transport", "http"],
        )
        assert result.exit_code == EXIT_CONFIG
        assert "pynteracta[mcp]" in result.stderr

    # criterio: 14-C14
    def test_no_option_takes_a_secret_value(self) -> None:
        from typer.main import get_command  # noqa: PLC0415

        serve = get_command(app).commands["mcp"].commands["serve"]  # type: ignore[attr-defined]
        names = {opt for param in serve.params for opt in getattr(param, "opts", [])}
        assert {"--client-secret-file", "--server-key-file", "--tls-key-file"} <= names
        assert not {"--client-secret", "--server-key", "--tls-key"} & names


_BRIDGE_URL = "https://mcp.example.org/mcp"


class TestMcpBridge:
    def test_bridge_calls_the_library(
        self, runner: CliRunner, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: list[tuple[str, dict[str, Any]]] = []
        monkeypatch.setattr(mcp_server, "bridge", lambda url, **kw: calls.append((url, kw)))
        result = runner.invoke(
            app, ["mcp", "bridge", "--url", _BRIDGE_URL, "--login-timeout", "60"]
        )
        assert result.exit_code == 0, result.stderr
        assert calls == [(_BRIDGE_URL, {"login_timeout": 60.0, "log_level": None})]

    # criterio: 14-C39
    @pytest.mark.parametrize(("removed", "note"), [(True, "Removed"), (False, "Nothing to remove")])
    def test_logout(
        self, runner: CliRunner, monkeypatch: pytest.MonkeyPatch, removed: bool, note: str
    ) -> None:
        monkeypatch.setattr(mcp_server, "bridge_logout", lambda url: removed)
        result = runner.invoke(app, ["mcp", "bridge", "--logout", "--url", _BRIDGE_URL])
        assert result.exit_code == 0
        assert note in result.stderr
        assert result.stdout == ""

    # criterio: 14-C03
    @pytest.mark.parametrize("extra", [[], ["--logout"]])
    def test_without_the_extra_exits_2(
        self, runner: CliRunner, monkeypatch: pytest.MonkeyPatch, extra: list[str]
    ) -> None:
        monkeypatch.setitem(sys.modules, "fastmcp", None)
        result = runner.invoke(app, ["mcp", "bridge", "--url", _BRIDGE_URL, *extra])
        assert result.exit_code == EXIT_CONFIG
        assert "pynteracta[mcp]" in result.stderr
        assert result.stdout == ""

    # criterio: 14-C37
    @pytest.mark.parametrize("extra", [[], ["--logout"]])
    def test_without_keychain_exits_2(self, runner: CliRunner, extra: list[str]) -> None:
        result = runner.invoke(app, ["mcp", "bridge", "--url", _BRIDGE_URL, *extra])
        assert result.exit_code == EXIT_CONFIG
        assert "keychain" in result.stderr
        assert result.stdout == ""


class TestMcpServeWriteGroups:
    # criterio: 15-C04
    def test_write_options_reach_serve(
        self, runner: CliRunner, tmp_path: Path, fake_serve: list[dict[str, Any]]
    ) -> None:
        result = runner.invoke(
            app,
            [
                "--config-file",
                str(write_config(tmp_path)),
                "mcp",
                "serve",
                "--transport",
                "stdio",
                "--enable-writes",
                "tasks,comments",
                "--enable-writes",
                "posts",
                "--write-communities",
                "12,34",
                "--write-communities",
                "56",
                "--max-writes",
                "5",
                "--dry-run-writes",
            ],
        )
        assert result.exit_code == 0, result.stderr
        (call,) = fake_serve
        assert call["enable_writes"] == ["tasks,comments", "posts"]
        assert call["write_communities"] == ["12,34", "56"]
        assert call["max_writes"] == "5"
        assert call["dry_run_writes"] is True
        assert "http" not in call

    # criterio: 15-C04
    # criterio: 15-C05
    @pytest.mark.parametrize(
        ("options", "option"),
        [
            (["--enable-writes", "tasks,admin"], "--enable-writes"),
            (["--enable-writes", "tasks", "--write-communities", "12,x"], "--write-communities"),
            (["--max-writes", "0"], "--max-writes"),
            (["--max-writes", "abc"], "--max-writes"),
            (["--enable-writes", "comments"], "--write-communities"),
        ],
    )
    @respx.mock
    def test_invalid_write_options_exit_2(
        self,
        runner: CliRunner,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        options: list[str],
        option: str,
    ) -> None:
        from fastmcp import FastMCP  # noqa: PLC0415

        def run(*_args: Any, **_kwargs: Any) -> None:
            pytest.fail("the server must not start")

        monkeypatch.setattr(FastMCP, "run", run)
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        result = runner.invoke(
            app, ["--config-file", str(write_config(tmp_path)), "mcp", "serve", *options]
        )
        assert result.exit_code == EXIT_CONFIG
        assert option in result.stderr
        assert result.stdout == ""
        assert catch_all.call_count == 0

    # criterio: 15-C04
    def test_help_lists_the_write_options(self, runner: CliRunner) -> None:
        result = runner.invoke(app, ["mcp", "serve", "--help"], env={"COLUMNS": "200"})
        assert result.exit_code == 0, result.output
        for option in (
            "--enable-writes",
            "--write-communities",
            "--max-writes",
            "--dry-run-writes",
        ):
            assert option in result.output
        assert "comments" in result.output
