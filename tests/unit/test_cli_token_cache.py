# SPDX-License-Identifier: Apache-2.0
"""Caratterizzazione dell'opzione globale ``--token-cache`` della CLI (spec 16, T01).

Fissa ciò che la CLI fa oggi, prima che la spec 16 tocchi il codice che valida l'opzione.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

import pynteracta.cli as cli_root
from pynteracta.cli import app
from pynteracta.cli._common import EXIT_CONFIG, CliState, _profile_overrides
from pynteracta.config import resolve_profile


@pytest.fixture
def config_file(tmp_path: Path) -> Path:
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        'current_profile = "default"\n\n[profiles.default]\n'
        'base_url = "https://interacta.example.it"\n',
        encoding="utf-8",
    )
    return cfg


@pytest.fixture
def captured(monkeypatch: pytest.MonkeyPatch) -> list[CliState]:
    """Lo stato creato dalla callback radice, letto quando chiede il livello di log."""
    states: list[CliState] = []
    original = cli_root.resolve_log_level

    def _record(state: CliState) -> str:
        states.append(state)
        return original(state)

    monkeypatch.setattr(cli_root, "resolve_log_level", _record)
    return states


# criterio: 16-C12
@pytest.mark.parametrize("value", ["memory", "file"])
def test_valid_value_reaches_state_and_resolved_profile(
    value: str, config_file: Path, captured: list[CliState]
) -> None:
    result = CliRunner().invoke(
        app, ["--config-file", str(config_file), "--token-cache", value, "config", "list"]
    )

    assert result.exit_code == 0, result.output
    (state,) = captured
    assert state.token_cache == value
    profile = resolve_profile(
        profile_name=state.profile,
        config_file=state.config_file,
        overrides=_profile_overrides(state),
    )
    assert profile.token_cache == value


# criterio: 16-C12
def test_option_absent_leaves_state_unset(config_file: Path, captured: list[CliState]) -> None:
    result = CliRunner().invoke(app, ["--config-file", str(config_file), "config", "list"])

    assert result.exit_code == 0, result.output
    (state,) = captured
    assert state.token_cache is None
    assert "token_cache" not in _profile_overrides(state)


# criterio: 16-C12
def test_invalid_value_exits_with_code_2(config_file: Path, captured: list[CliState]) -> None:
    result = CliRunner().invoke(
        app, ["--config-file", str(config_file), "--token-cache", "disk", "config", "list"]
    )

    assert result.exit_code == EXIT_CONFIG
    assert "Invalid --token-cache value 'disk'. Must be 'file' or 'memory'." in result.output
    assert captured == []
