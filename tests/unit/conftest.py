# SPDX-License-Identifier: Apache-2.0
"""Shared pytest fixtures for unit tests."""

from __future__ import annotations

import logging
import os
import sys
import time
import webbrowser
from collections.abc import Iterator
from pathlib import Path

import keyring
import pytest
import structlog
from google_fakes import MemoryKeychain
from keyring.backends import fail
from typer.testing import CliRunner

from pynteracta import keychain


@pytest.fixture(autouse=True)
def _isolate_config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Point config loading at an isolated, non-existent file.

    Without this, any test that resolves a profile without an explicit ``--config-file`` reads
    the developer's real ``user_config_dir("pynteracta")/config.toml`` (e.g. a ``default``
    profile carrying a ``service_account_key``), which pollutes the run. Tests that pass
    ``--config-file`` are unaffected (flag/path takes precedence over the env var).
    """
    monkeypatch.setenv("PYNTERACTA_CONFIG_FILE", str(tmp_path / "isolated_config.toml"))


@pytest.fixture(autouse=True)
def _no_forced_color(monkeypatch: pytest.MonkeyPatch) -> None:
    """Neutralise terminal colour forcing so CLI snapshots are environment-independent.

    Some shells and agent harnesses export ``FORCE_COLOR`` (or ``CLICOLOR_FORCE``), which makes
    Rich emit ANSI escapes inside ``CliRunner`` output and breaks every snapshot test.

    ``GITHUB_ACTIONS`` needs the same treatment: Rich treats it as a CI environment that supports
    colour and emits escapes regardless of ``NO_COLOR``, which splits an option name into
    per-segment styles (``--web-url`` becomes ``ESC[1;36m-ESC[0mESC[1;36m-webESC[0m…``) and breaks
    substring assertions on ``--help`` output.
    """
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    monkeypatch.delenv("CLICOLOR_FORCE", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("TERM", "dumb")


@pytest.fixture(autouse=True)
def _no_system_keychain(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nessun test unitario legge o scrive il portachiavi reale della postazione (spec 10).

    ``keyring`` restituisce il backend ``fail``, che ``open_keychain`` rifiuta come un sistema
    senza portachiavi. I test che servono un portachiavi usano ``memory_keychain``.
    """
    monkeypatch.setattr(keyring, "get_keyring", fail.Keyring)


@pytest.fixture(autouse=True)
def _no_real_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nessun test apre il browser vero (spec 14, 14-C40).

    Un test che deve vedere l'apertura del browser (login Google, ponte) sostituisce a sua volta
    ``webbrowser.open`` con una sonda; senza, la chiamata fa fallire il test.
    """

    def forbidden(*_args: object, **_kwargs: object) -> bool:
        pytest.fail("a test tried to open the real browser")

    monkeypatch.setattr(webbrowser, "open", forbidden)


@pytest.fixture(autouse=True)
def _restore_fastmcp_env() -> Iterator[None]:
    """Ripristina le variabili ``FASTMCP_*`` che il server MCP forza nel processo (spec 11)."""
    saved = {key: value for key, value in os.environ.items() if key.startswith("FASTMCP_")}
    yield
    for key in [key for key in os.environ if key.startswith("FASTMCP_")]:
        del os.environ[key]
    os.environ.update(saved)


@pytest.fixture
def tz_rome(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Fuso locale ``Europe/Rome`` per i test che controllano le date in uscita (spec 11)."""
    monkeypatch.setenv("TZ", "Europe/Rome")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def clean_logging() -> Iterator[None]:
    """Ripristina i logger che ``mcp_server.serve()`` configura (pynteracta e terze parti)."""
    names = (
        "pynteracta",
        "pynteracta.audit",
        "fastmcp",
        "mcp",
        "httpx2",
        "uvicorn",
        "uvicorn.error",
        "uvicorn.access",
        "key_value",
    )
    saved = {
        name: (lg.level, lg.propagate, list(lg.handlers))
        for name in names
        for lg in [logging.getLogger(name)]
    }
    yield
    for name, (level, propagate, handlers) in saved.items():
        lg = logging.getLogger(name)
        for handler in list(lg.handlers):
            if handler not in handlers:
                lg.removeHandler(handler)
                handler.close()
        lg.handlers[:] = handlers
        lg.setLevel(level)
        lg.propagate = propagate


@pytest.fixture
def memory_keychain(monkeypatch: pytest.MonkeyPatch) -> MemoryKeychain:
    """Sostituisce il portachiavi di sistema con uno in memoria (spec 10)."""
    kc = MemoryKeychain()
    monkeypatch.setattr(keychain, "open_keychain", lambda: kc)
    return kc


@pytest.fixture
def service_keychains(
    monkeypatch: pytest.MonkeyPatch, memory_keychain: MemoryKeychain
) -> list[dict[str, str | None]]:
    """Portachiavi in memoria per qualunque servizio (spec 19).

    ``keychain.open_service_keychain`` restituisce il portachiavi del servizio chiesto sullo
    stesso backend di ``memory_keychain``; il valore del fixture è l'elenco delle aperture, con
    il servizio e i suggerimenti ricevuti.
    """
    calls: list[dict[str, str | None]] = []

    def opener(
        service: str, *, install_hint: str | None = None, unavailable_hint: str | None = None
    ) -> MemoryKeychain:
        calls.append(
            {"service": service, "install_hint": install_hint, "unavailable_hint": unavailable_hint}
        )
        return memory_keychain.for_service(service)

    monkeypatch.setattr(keychain, "open_service_keychain", opener)
    return calls


@pytest.fixture
def fresh_loggers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Proxy di log nuovi per i moduli del login Google, per i test con ``capture_logs``.

    I comandi della CLI chiamano ``setup_default_logging``, che configura structlog con
    ``cache_logger_on_first_use=True``: i proxy di modulo già usati restano legati a quella
    catena di processori e ``capture_logs`` non li vede più. Proxy nuovi, ripristinati alla fine
    del test, si legano alla configurazione di ``capture_logs``.
    """
    for module_name, module in list(sys.modules.items()):
        if module is None or not module_name.startswith("pynteracta."):
            continue
        for attr in ("_log", "_audit_log"):
            proxy = getattr(module, attr, None)
            args = getattr(proxy, "_logger_factory_args", None)
            if args:
                monkeypatch.setattr(module, attr, structlog.get_logger(*args))


@pytest.fixture
def cli_runner() -> CliRunner:
    """Typer CliRunner with mix_stderr=False for separate capture."""
    return CliRunner()
