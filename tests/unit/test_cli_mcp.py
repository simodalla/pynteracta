# SPDX-License-Identifier: Apache-2.0
"""Comando ``pynteracta mcp serve`` (spec 11)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest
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
