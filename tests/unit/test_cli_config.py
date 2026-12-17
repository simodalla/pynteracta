# SPDX-License-Identifier: Apache-2.0
"""CLI tests for the 'config' command group."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from click.testing import Result
from typer.testing import CliRunner

from pynteracta.cli import app
from pynteracta.config import load_config


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


class TestConfigSet:
    def test_set_creates_profile_key(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "config.toml"
        result = runner.invoke(
            app,
            [
                "--config-file",
                str(config_file),
                "config",
                "set",
                "base_url",
                "https://new.example.com",
            ],
        )
        assert result.exit_code == 0
        content = config_file.read_text(encoding="utf-8")
        assert "https://new.example.com" in content

    def test_set_preserves_existing_comments(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "config.toml"
        config_file.write_text(
            '# keep this comment\ncurrent_profile = "default"\n\n[profiles.default]\nbase_url = "https://old.example.com"\n',
            encoding="utf-8",
        )
        result = runner.invoke(
            app,
            [
                "--config-file",
                str(config_file),
                "config",
                "set",
                "base_url",
                "https://new.example.com",
            ],
        )
        assert result.exit_code == 0
        updated = config_file.read_text(encoding="utf-8")
        assert "# keep this comment" in updated
        assert "https://new.example.com" in updated


_TWO_PROFILES = (
    'current_profile = "staging"\n\n'
    "[profiles.default]\n"
    'base_url = "https://prod.example.com"\n\n'
    "[profiles.staging]\n"
    'base_url = "https://staging.example.com"\n'
)


class TestConfigSetProfile:
    """Senza ``--profile``, ``config set`` scrive nel profilo che ``config get`` legge."""

    @staticmethod
    def _run(runner: CliRunner, config_file: Path, *args: str) -> Result:
        return runner.invoke(app, ["--config-file", str(config_file), *args])

    @staticmethod
    def _profiles(config_file: Path) -> dict[str, dict[str, str]]:
        profiles: dict[str, dict[str, str]] = tomllib.loads(
            config_file.read_text(encoding="utf-8")
        )["profiles"]
        return profiles

    def test_writes_to_current_profile(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "config.toml"
        config_file.write_text(_TWO_PROFILES, encoding="utf-8")

        result = self._run(runner, config_file, "config", "set", "log_level", "DEBUG")

        assert result.exit_code == 0
        assert "in profile 'staging'" in result.output
        profiles = self._profiles(config_file)
        assert profiles["staging"]["log_level"] == "DEBUG"
        assert profiles["default"] == {"base_url": "https://prod.example.com"}
        read_back = self._run(runner, config_file, "config", "get", "log_level")
        assert read_back.exit_code == 0
        assert read_back.output.strip() == "DEBUG"

    def test_guide_sequence_leaves_a_valid_file(self, runner: CliRunner, tmp_path: Path) -> None:
        # La sequenza di docs/getting-started/configuration.md su una macchina nuova: un profilo
        # 'default' creato di nascosto, senza base_url, rendeva il file invalido per ogni comando.
        config_file = tmp_path / "config.toml"
        for args in (
            ("add-profile", "staging", "--base-url", "https://staging.example.com"),
            ("use-profile", "staging"),
            ("set", "service_account_key", "sa-staging.json"),
        ):
            assert self._run(runner, config_file, "config", *args).exit_code == 0

        config = load_config(config_file)

        assert set(config.profiles) == {"staging"}
        assert config.profiles["staging"].service_account_key == Path("sa-staging.json")

    def test_repairs_a_current_profile_without_base_url(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        # Il file non supera la convalida di load_config: config set deve poterlo riparare.
        config_file = tmp_path / "config.toml"
        config_file.write_text(
            'current_profile = "staging"\n\n[profiles.staging]\nlog_level = "DEBUG"\n',
            encoding="utf-8",
        )

        result = self._run(
            runner, config_file, "config", "set", "base_url", "https://staging.example.com"
        )

        assert result.exit_code == 0
        assert set(load_config(config_file).profiles) == {"staging"}

    @pytest.mark.parametrize(
        "args",
        [
            ("--profile", "default", "config", "set", "log_level", "DEBUG"),
            ("config", "set", "log_level", "DEBUG", "--profile", "default"),
        ],
        ids=["global", "command"],
    )
    def test_profile_option_wins_over_current_profile(
        self, runner: CliRunner, tmp_path: Path, args: tuple[str, ...]
    ) -> None:
        config_file = tmp_path / "config.toml"
        config_file.write_text(_TWO_PROFILES, encoding="utf-8")

        result = self._run(runner, config_file, *args)

        assert result.exit_code == 0
        profiles = self._profiles(config_file)
        assert profiles["default"]["log_level"] == "DEBUG"
        assert "log_level" not in profiles["staging"]

    def test_without_current_profile_writes_to_default(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        config_file = tmp_path / "config.toml"
        config_file.write_text(
            '[profiles.staging]\nbase_url = "https://staging.example.com"\n', encoding="utf-8"
        )

        result = self._run(
            runner, config_file, "config", "set", "base_url", "https://prod.example.com"
        )

        assert result.exit_code == 0
        assert self._profiles(config_file)["default"] == {"base_url": "https://prod.example.com"}


class TestConfigGet:
    def test_get_existing_key(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "config.toml"
        config_file.write_text(
            '[profiles.default]\nbase_url = "https://api.example.com"\n',
            encoding="utf-8",
        )
        result = runner.invoke(
            app,
            ["--config-file", str(config_file), "config", "get", "base_url"],
        )
        assert result.exit_code == 0
        assert "https://api.example.com" in result.output

    def test_get_missing_key_exits_1(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "config.toml"
        config_file.write_text(
            '[profiles.default]\nbase_url = "https://api.example.com"\n',
            encoding="utf-8",
        )
        result = runner.invoke(
            app,
            ["--config-file", str(config_file), "config", "get", "nonexistent_key"],
        )
        assert result.exit_code == 1


class TestConfigList:
    def test_list_shows_all_profiles(
        self, runner: CliRunner, tmp_path: Path, snapshot: object
    ) -> None:
        config_file = tmp_path / "config.toml"
        config_file.write_text(
            'current_profile = "dev"\n\n'
            "[profiles.dev]\n"
            'base_url = "https://dev.example.com"\n\n'
            "[profiles.prod]\n"
            'base_url = "https://prod.example.com"\n',
            encoding="utf-8",
        )
        result = runner.invoke(app, ["--config-file", str(config_file), "config", "list"])
        assert result.exit_code == 0
        assert "dev" in result.output
        assert "prod" in result.output

    def test_list_no_config_exits_0(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "nonexistent_config.toml"
        result = runner.invoke(app, ["--config-file", str(config_file), "config", "list"])
        assert result.exit_code == 0


class TestConfigAddProfile:
    def test_add_profile_creates_entry(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "config.toml"
        result = runner.invoke(
            app,
            [
                "--config-file",
                str(config_file),
                "config",
                "add-profile",
                "staging",
                "--base-url",
                "https://staging.example.com",
            ],
        )
        assert result.exit_code == 0
        content = config_file.read_text(encoding="utf-8")
        assert "staging" in content
        assert "https://staging.example.com" in content

    def test_add_profile_without_base_url(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "config.toml"
        result = runner.invoke(
            app,
            ["--config-file", str(config_file), "config", "add-profile", "empty"],
        )
        assert result.exit_code == 0
        assert "empty" in config_file.read_text(encoding="utf-8")


class TestConfigRemoveProfile:
    def test_remove_existing_profile(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "config.toml"
        config_file.write_text(
            '[profiles.dev]\nbase_url = "https://dev.example.com"\n\n'
            '[profiles.staging]\nbase_url = "https://staging.example.com"\n',
            encoding="utf-8",
        )
        result = runner.invoke(
            app,
            ["--config-file", str(config_file), "config", "remove-profile", "staging"],
        )
        assert result.exit_code == 0
        content = config_file.read_text(encoding="utf-8")
        assert "staging" not in content
        assert "dev" in content

    def test_remove_nonexistent_profile_exits_1(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "config.toml"
        config_file.write_text('[profiles.dev]\nbase_url = "https://dev.example.com"\n')
        result = runner.invoke(
            app,
            ["--config-file", str(config_file), "config", "remove-profile", "ghost"],
        )
        assert result.exit_code == 1

    def test_remove_no_config_exits_1(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "nonexistent.toml"
        result = runner.invoke(
            app,
            ["--config-file", str(config_file), "config", "remove-profile", "dev"],
        )
        assert result.exit_code == 1


class TestConfigUseProfile:
    def test_use_profile_updates_current(self, runner: CliRunner, tmp_path: Path) -> None:
        config_file = tmp_path / "config.toml"
        config_file.write_text(
            'current_profile = "dev"\n\n[profiles.dev]\nbase_url = "https://dev.example.com"\n',
            encoding="utf-8",
        )
        result = runner.invoke(
            app,
            ["--config-file", str(config_file), "config", "use-profile", "prod"],
        )
        assert result.exit_code == 0
        content = config_file.read_text(encoding="utf-8")
        assert 'current_profile = "prod"' in content
