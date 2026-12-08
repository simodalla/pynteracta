# SPDX-License-Identifier: Apache-2.0
"""Stato su disco del server MCP di rete: registrazioni dei client e pulizia (spec 18)."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import respx
from key_value.aio.stores.filetree import FileTreeStore
from mcp_http_helpers import (
    OTHER_SERVER_KEY,
    PERSON_A,
    PUBLIC_URL,
    RESOURCE,
    FakeInteracta,
    _pkce,
    authorize,
    http_client,
    login,
    network_server,
    refresh,
    register,
    registration_files,
    shift_state_clock,
)
from structlog.testing import capture_logs

from pynteracta.mcp_server import http_server, state_cleanup
from pynteracta.mcp_server.state_cleanup import StateCleaner

_FOUND = 302
_CREATED = 201
_OK = 200
_DAY = 24 * 3600
_UNKNOWN_CLIENT = "client-mai-registrato"


async def _registered_client(tmp_path: Path) -> str:
    net = network_server(tmp_path)
    async with http_client(net.app, PUBLIC_URL) as http:
        response = await register(http)
    assert response.status_code == _CREATED, response.text
    return response.json()["client_id"]


class TestRegistrationsOnDisk:
    """Caratterizzazione (18-T01): una registrazione sopravvive a un riavvio del server."""

    @pytest.mark.asyncio
    async def test_registration_is_read_again_after_a_restart(self, tmp_path: Path) -> None:
        client_id = await _registered_client(tmp_path)
        restarted = network_server(tmp_path)
        assert len(registration_files(restarted.settings.state_dir)) == 1
        async with http_client(restarted.app, PUBLIC_URL) as http:
            response = await authorize(http, client_id, _pkce()[1], RESOURCE)
        assert response.status_code == _FOUND, response.text


class TestRegistrationExpiry:
    # criterio: 18-C15
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("overrides", "lifetime"),
        [({}, 30 * _DAY), ({"client_registration_ttl": 600}, 600)],
        ids=["predefinita", "impostata"],
    )
    async def test_registration_without_tokens_expires(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        overrides: dict[str, int],
        lifetime: int,
    ) -> None:
        net = network_server(tmp_path, **overrides)
        async with http_client(net.app, PUBLIC_URL) as http:
            client_id = (await register(http)).json()["client_id"]
            shift_state_clock(monkeypatch, lifetime - 60)
            still_valid = await authorize(http, client_id, _pkce()[1], RESOURCE)
            shift_state_clock(monkeypatch, lifetime + 60)
            expired = await authorize(http, client_id, _pkce()[1], RESOURCE)
            unknown = await authorize(http, _UNKNOWN_CLIENT, _pkce()[1], RESOURCE)
        assert still_valid.status_code == _FOUND, still_valid.text
        assert expired.status_code == unknown.status_code != _FOUND
        assert expired.text.replace(client_id, _UNKNOWN_CLIENT) == unknown.text

    # criterio: 18-C16
    @pytest.mark.asyncio
    @pytest.mark.parametrize("renewal", ["scambio", "rinnovo"])
    @respx.mock
    async def test_tokens_obtained_postpone_the_expiry(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, renewal: str
    ) -> None:
        FakeInteracta().install()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            first = await login(http, PERSON_A, resource=RESOURCE)
            shift_state_clock(monkeypatch, 29 * _DAY)
            if renewal == "scambio":
                await login(http, PERSON_A, resource=RESOURCE, client_id=first.client_id)
            else:
                renewed = await refresh(http, first.client_id, first.tokens["refresh_token"])
                assert renewed.status_code == _OK, renewed.text
            shift_state_clock(monkeypatch, 40 * _DAY)
            response = await authorize(http, first.client_id, _pkce()[1], RESOURCE)
        assert response.status_code == _FOUND, response.text

    # criterio: 18-C16
    @pytest.mark.asyncio
    @respx.mock
    async def test_without_new_tokens_the_expiry_stays(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeInteracta().install()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            first = await login(http, PERSON_A, resource=RESOURCE)
            shift_state_clock(monkeypatch, 40 * _DAY)
            response = await authorize(http, first.client_id, _pkce()[1], RESOURCE)
        assert response.status_code != _FOUND


_SHORT_TTL = 600
_TICK = 0.02
_STARTUP_TIMEOUT = 2.0


async def _until(condition: Any, timeout: float = 5.0) -> None:
    """Aspetta che ``condition()`` sia vera, cedendo il controllo al ciclo degli eventi."""
    deadline = asyncio.get_running_loop().time() + timeout
    while not condition():
        assert asyncio.get_running_loop().time() < deadline, "condizione mai vera"
        await asyncio.sleep(_TICK)


class _Passes:
    """Le passate di pulizia finite dal server in prova."""

    def __init__(self) -> None:
        self.done = 0

    async def first(self) -> None:
        """Aspetta la fine della prima passata dell'avvio in corso, che gira in background."""
        await _until(lambda: self.done > 0)


@pytest.fixture
def passes(monkeypatch: pytest.MonkeyPatch) -> _Passes:
    """Conta le pulizie dell'archivio su file: la preparazione le precede sempre."""
    counter = _Passes()
    original = FileTreeStore.cull

    async def counted(self: FileTreeStore) -> None:
        try:
            await original(self)
        finally:
            counter.done += 1

    start = StateCleaner.lifespan

    @asynccontextmanager
    async def restarted(self: StateCleaner, server: Any) -> AsyncGenerator[dict[str, Any]]:
        # Un server che parte ricomincia il conto: quello di prima non c'entra.
        counter.done = 0
        async with start(self, server) as state:
            yield state

    monkeypatch.setattr(FileTreeStore, "cull", counted)
    monkeypatch.setattr(StateCleaner, "lifespan", restarted)
    return counter


class _Store:
    """Un archivio finto: conta le pulizie e solleva l'errore dato."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.culls = 0

    async def cull(self) -> None:
        self.culls += 1
        if self.error is not None:
            raise self.error


@pytest.mark.usefixtures("fresh_loggers")
class TestStateCleaner:
    # criterio: 18-C18
    @pytest.mark.asyncio
    async def test_cleans_once_at_startup_and_stops_at_shutdown(self) -> None:
        store = _Store()
        cleaner = StateCleaner(store, interval=3600)
        async with cleaner.lifespan(None):
            await _until(lambda: store.culls == 1)
        await asyncio.sleep(_TICK)
        assert store.culls == 1

    @pytest.mark.asyncio
    async def test_startup_does_not_wait_for_the_first_pass(self) -> None:
        """L'avvio non aspetta né la preparazione né la prima pulizia: girano in background."""
        store = _Store()
        release = asyncio.Event()
        cleaner = StateCleaner(store, interval=3600, prepare=release.wait)
        async with asyncio.timeout(_STARTUP_TIMEOUT), cleaner.lifespan(None):
            await asyncio.sleep(_TICK)
            assert store.culls == 0
            release.set()
            await _until(lambda: store.culls == 1)

    @pytest.mark.asyncio
    async def test_shutdown_during_the_first_pass_does_not_hang(self) -> None:
        store = _Store()
        cleaner = StateCleaner(store, interval=3600, prepare=asyncio.Event().wait)
        async with asyncio.timeout(_STARTUP_TIMEOUT), cleaner.lifespan(None):
            await asyncio.sleep(_TICK)
        assert store.culls == 0

    # criterio: 18-C19
    @pytest.mark.asyncio
    async def test_cleans_again_at_every_interval(self) -> None:
        store = _Store()
        async with StateCleaner(store, interval=_TICK).lifespan(None):
            await _until(lambda: store.culls >= 3)  # noqa: PLR2004
        stopped_at = store.culls
        await asyncio.sleep(_TICK * 3)
        assert store.culls == stopped_at

    # criterio: 18-C20
    @pytest.mark.asyncio
    async def test_an_error_is_a_warning_with_its_type_only(self) -> None:
        store = _Store(OSError("/percorso/riservato/S_chiave.json"))
        with capture_logs() as logs:
            async with StateCleaner(store, interval=_TICK).lifespan(None):
                await _until(lambda: store.culls >= 3)  # noqa: PLR2004
        warnings = [line for line in logs if line["event"] == "mcp.state_cleanup_failed"]
        assert len(warnings) >= 3  # noqa: PLR2004
        for line in warnings:
            assert line["log_level"] == "warning"
            assert line["error"] == "OSError"
        assert "riservato" not in str(logs)

    def test_default_interval_is_one_hour(self) -> None:
        assert state_cleanup.CLEANUP_INTERVAL_SECONDS == 3600  # noqa: PLR2004
        assert StateCleaner(_Store()).interval == 3600  # noqa: PLR2004


class TestCleanupOfTheServer:
    # criterio: 18-C18
    @pytest.mark.asyncio
    async def test_startup_removes_only_expired_entries(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, passes: _Passes
    ) -> None:
        net = network_server(tmp_path, client_registration_ttl=_SHORT_TTL)
        async with http_client(net.app, PUBLIC_URL) as http:
            await register(http)
            shift_state_clock(monkeypatch, _SHORT_TTL + 100)
            kept = (await register(http)).json()["client_id"]
        assert len(registration_files(net.settings.state_dir)) == 2  # noqa: PLR2004
        restarted = network_server(tmp_path, client_registration_ttl=_SHORT_TTL)
        async with http_client(restarted.app, PUBLIC_URL) as http:
            await passes.first()
            assert len(registration_files(net.settings.state_dir)) == 1
            response = await authorize(http, kept, _pkce()[1], RESOURCE)
        assert response.status_code == _FOUND, response.text

    # criterio: 18-C19
    @pytest.mark.asyncio
    async def test_running_server_removes_entries_as_they_expire(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(http_server, "CLEANUP_INTERVAL_SECONDS", _TICK)
        net = network_server(tmp_path, client_registration_ttl=_SHORT_TTL)
        state_dir = net.settings.state_dir
        async with http_client(net.app, PUBLIC_URL) as http:
            await register(http)
            await asyncio.sleep(_TICK * 5)
            assert len(registration_files(state_dir)) == 1
            # Scaduta da più di un'ora.
            shift_state_clock(monkeypatch, _SHORT_TTL + 3700)
            await _until(lambda: not registration_files(state_dir))

    # criterio: 18-C20
    @pytest.mark.asyncio
    @pytest.mark.usefixtures("fresh_loggers")
    async def test_failing_cleanup_does_not_stop_the_server(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        attempts: list[int] = []

        async def failing_cull(_self: FileTreeStore) -> None:
            attempts.append(1)
            raise PermissionError("/percorso/riservato/S_chiave.json")

        monkeypatch.setattr(FileTreeStore, "cull", failing_cull)
        monkeypatch.setattr(http_server, "CLEANUP_INTERVAL_SECONDS", _TICK)
        net = network_server(tmp_path)
        with capture_logs() as logs:
            async with http_client(net.app, PUBLIC_URL) as http:
                await _until(lambda: len(attempts) >= 2)  # noqa: PLR2004
                health = await http.get("/health")
                registered = await register(http)
                seen = len(attempts)
                await _until(lambda: len(attempts) > seen)
        assert health.status_code == _OK
        assert registered.status_code == _CREATED
        warnings = [line for line in logs if line["event"] == "mcp.state_cleanup_failed"]
        assert warnings
        assert {line["error"] for line in warnings} == {"PermissionError"}
        assert "riservato" not in str(logs)


class TestStoreLogger:
    # criterio: 18-C20
    @pytest.mark.usefixtures("clean_logging")
    def test_key_value_logger_is_quieted_and_redacted(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from pynteracta.mcp_server import server  # noqa: PLC0415

        assert "key_value" in server.THIRD_PARTY_LOGGERS
        server.quiet_third_party_loggers()
        logger = logging.getLogger("key_value.aio.stores.filetree.store")
        assert logger.getEffectiveLevel() >= logging.WARNING
        try:
            raise ValueError("Contenuto-riservato")
        except ValueError:
            logger.warning(
                "Skipping unparseable file during cull %s", "/stato/S_chiave.json", exc_info=True
            )
        err = capsys.readouterr().err
        assert "Skipping unparseable file during cull" in err
        assert "Traceback" not in err
        assert "Contenuto-riservato" not in err
        assert "S_chiave" not in err


def _without_expiry(path: Path) -> None:
    """Riscrive una registrazione come la salvava il server prima della spec 18: senza scadenza."""
    entry = json.loads(path.read_text(encoding="utf-8"))
    assert "expires_at" in entry
    del entry["expires_at"]
    path.write_text(json.dumps(entry), encoding="utf-8")


def _expiry(path: Path) -> datetime | None:
    value = json.loads(path.read_text(encoding="utf-8")).get("expires_at")
    return None if value is None else datetime.fromisoformat(value)


async def _legacy_registration(tmp_path: Path, **overrides: Any) -> tuple[str, Path]:
    """Una registrazione senza scadenza nella cartella dello stato, e il suo ``client_id``."""
    net = network_server(tmp_path, **overrides)
    async with http_client(net.app, PUBLIC_URL) as http:
        client_id = (await register(http)).json()["client_id"]
    (path,) = registration_files(net.settings.state_dir)
    _without_expiry(path)
    assert _expiry(path) is None
    return client_id, path


@pytest.mark.usefixtures("fresh_loggers")
class TestLegacyRegistrations:
    # criterio: 18-C21
    @pytest.mark.asyncio
    @respx.mock
    async def test_registration_without_expiry_gets_one_at_startup(
        self, tmp_path: Path, passes: _Passes
    ) -> None:
        FakeInteracta().install()
        client_id, path = await _legacy_registration(tmp_path)
        started = datetime.now(tz=UTC)
        net = network_server(tmp_path, client_registration_ttl=_SHORT_TTL)
        with capture_logs() as logs:
            async with http_client(net.app, PUBLIC_URL) as http:
                await passes.first()
                expiry = _expiry(path)
                signed = await login(http, PERSON_A, resource=RESOURCE, client_id=client_id)
        assert expiry is not None
        lifetime = (expiry - started).total_seconds()
        assert _SHORT_TTL - 5 <= lifetime <= _SHORT_TTL + 5
        assert signed.client_id == client_id
        assert signed.tokens["access_token"]
        assert registration_files(net.settings.state_dir) == [path]
        (line,) = [entry for entry in logs if entry["event"] == "mcp.state_registrations_expiring"]
        assert line["count"] == 1
        assert client_id not in str(logs)

    # criterio: 18-C21
    @pytest.mark.asyncio
    async def test_expiry_then_counts_from_that_startup(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, passes: _Passes
    ) -> None:
        client_id, _path = await _legacy_registration(tmp_path)
        net = network_server(tmp_path, client_registration_ttl=_SHORT_TTL)
        async with http_client(net.app, PUBLIC_URL) as http:
            await passes.first()
            shift_state_clock(monkeypatch, _SHORT_TTL + 60)
            response = await authorize(http, client_id, _pkce()[1], RESOURCE)
        assert response.status_code != _FOUND

    # criterio: 18-C21
    @pytest.mark.asyncio
    async def test_second_startup_does_not_move_the_expiry(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, passes: _Passes
    ) -> None:
        _client_id, path = await _legacy_registration(tmp_path)
        async with http_client(network_server(tmp_path).app, PUBLIC_URL):
            await passes.first()
            first = _expiry(path)
        shift_state_clock(monkeypatch, 1000)
        with capture_logs() as logs:
            async with http_client(network_server(tmp_path).app, PUBLIC_URL):
                await passes.first()
                second = _expiry(path)
        assert first is not None
        assert second == first
        assert not [e for e in logs if e["event"] == "mcp.state_registrations_expiring"]

    # criterio: 18-C21
    @pytest.mark.asyncio
    async def test_entry_of_another_key_is_left_byte_for_byte(
        self, tmp_path: Path, passes: _Passes
    ) -> None:
        client_id, path = await _legacy_registration(tmp_path, server_key=OTHER_SERVER_KEY)
        before = path.read_bytes()
        net = network_server(tmp_path)
        with capture_logs() as logs:
            async with http_client(net.app, PUBLIC_URL) as http:
                await passes.first()
                response = await authorize(http, client_id, _pkce()[1], RESOURCE)
        assert path.read_bytes() == before
        assert response.status_code != _FOUND
        (line,) = [e for e in logs if e["event"] == "mcp.state_registrations_unreadable"]
        assert (line["log_level"], line["count"]) == ("warning", 1)
        assert client_id not in str(logs)

    # criterio: 18-C21
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "content",
        [
            "Contenuto-riservato che non è JSON",
            '["Contenuto-riservato"]',
            '{"value": "Contenuto-riservato"}',
            '{"value": {"__encrypted_data__": "Contenuto-riservato"}}',
        ],
        ids=["non_json", "lista", "valore_testo", "non_cifrato"],
    )
    async def test_file_not_understood_is_left_as_it_is(
        self, tmp_path: Path, content: str, passes: _Passes
    ) -> None:
        _client_id, path = await _legacy_registration(tmp_path)
        odd = path.with_name("S_voce_strana-00000000.json")
        odd.write_text(content, encoding="utf-8")
        with capture_logs() as logs:
            async with http_client(network_server(tmp_path).app, PUBLIC_URL):
                await passes.first()
        assert odd.read_text(encoding="utf-8") == content
        assert _expiry(path) is not None
        (line,) = [e for e in logs if e["event"] == "mcp.state_registrations_unreadable"]
        assert line["count"] == 1
        assert "riservato" not in str(logs)

    # criterio: 18-C21
    @pytest.mark.asyncio
    async def test_registrations_with_an_expiry_are_not_rewritten(
        self, tmp_path: Path, passes: _Passes
    ) -> None:
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            await register(http)
        (path,) = registration_files(net.settings.state_dir)
        before = path.read_bytes()
        async with http_client(network_server(tmp_path).app, PUBLIC_URL):
            await passes.first()
        assert path.read_bytes() == before

    # criterio: 18-C20
    @pytest.mark.asyncio
    async def test_failure_of_the_whole_step_does_not_stop_the_server(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, passes: _Passes
    ) -> None:
        await _legacy_registration(tmp_path)

        def broken(*_args: Any, **_kwargs: Any) -> Any:
            raise PermissionError("/percorso/riservato")

        monkeypatch.setattr(Path, "glob", broken)
        with capture_logs() as logs:
            async with http_client(network_server(tmp_path).app, PUBLIC_URL) as http:
                await passes.first()
                monkeypatch.undo()
                health = await http.get("/health")
        assert health.status_code == _OK
        (line,) = [e for e in logs if e["event"] == "mcp.state_cleanup_failed"]
        assert line["error"] == "PermissionError"
        assert "riservato" not in str(logs)


@pytest.mark.usefixtures("fresh_loggers")
class TestShortLifetimeWarning:
    """Una durata sotto quella dei token di accesso fa rifare il login a ogni rinnovo."""

    @pytest.mark.parametrize(("ttl", "warned"), [(_SHORT_TTL, True), (7199, True), (7200, False)])
    def test_short_lifetime_is_warned_at_startup(
        self, tmp_path: Path, ttl: int, warned: bool
    ) -> None:
        with capture_logs() as logs:
            network_server(tmp_path, client_registration_ttl=ttl)
        lines = [line for line in logs if line["event"] == "mcp.client_registration_ttl_short"]
        assert bool(lines) is warned
        for line in lines:
            assert line["log_level"] == "warning"
            assert line["client_registration_ttl"] == ttl

    def test_default_lifetime_is_not_warned(self, tmp_path: Path) -> None:
        with capture_logs() as logs:
            network_server(tmp_path)
        assert not [e for e in logs if e["event"] == "mcp.client_registration_ttl_short"]
