# SPDX-License-Identifier: Apache-2.0
"""Sessioni per persona del server MCP di rete (spec 14)."""

from __future__ import annotations

import asyncio
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import anyio.to_thread
import httpx
import pytest
import respx
import structlog
from mcp_helpers import COMMUNITIES, GOOGLE_EXCHANGE_URL, data_of, text_of
from mcp_http_helpers import (
    PERSON_A,
    PERSON_B,
    PUBLIC_URL,
    RESOURCE,
    USER_IDS,
    FakeInteracta,
    http_client,
    json_of,
    login,
    network_server,
    person_of_interacta_token,
    refresh,
)

from pynteracta.mcp_server.rate_limit import PersonQueueMiddleware, PersonRateLimitMiddleware
from pynteracta.mcp_server.sources import Person, PersonSessions

_TENANT = "https://api.example.com"
_IDLE = 3600.0


@dataclass
class _Clock:
    now: float = 1000.0

    def __call__(self) -> float:
        return self.now


@dataclass
class _FakeClient:
    token_provider: Any
    closed: bool = False

    def close(self) -> None:
        self.closed = True


def _raise_on_close() -> None:
    msg = "chiusura fallita"
    raise RuntimeError(msg)


@dataclass
class _Harness:
    clock: _Clock = field(default_factory=_Clock)
    built: list[_FakeClient] = field(default_factory=list)
    current: Person = field(default_factory=lambda: Person("sub-A", "ya29.A-1"))

    def factory(self, token_provider: Any) -> _FakeClient:
        client = _FakeClient(token_provider)
        self.built.append(client)
        return client

    def sessions(self, *, max_sessions: int = 200) -> PersonSessions:
        return PersonSessions(
            base_url=_TENANT,
            base_path="/portal",
            api_version=2,
            timeout=30.0,
            idle_timeout=_IDLE,
            max_sessions=max_sessions,
            current_person=lambda: self.current,
            opaque_id=lambda sub: f"opaco-{sub}",
            clock=self.clock,
            client_factory=self.factory,  # type: ignore[arg-type]
        )

    def use(self, sessions: PersonSessions, sub: str, token: str = "ya29.x") -> Any:
        self.current = Person(sub, token)
        with sessions.acquire() as client:
            return client


class TestPersonSessions:
    def test_one_client_per_person_reused(self) -> None:
        h = _Harness()
        sessions = h.sessions()
        first = h.use(sessions, "sub-A")
        again = h.use(sessions, "sub-A")
        other = h.use(sessions, "sub-B")
        assert first is again
        assert other is not first
        assert len(h.built) == 2  # noqa: PLR2004

    # criterio: 18-C12
    def test_trace_person_is_the_opaque_id_of_the_request(self) -> None:
        harness = _Harness()
        sessions = harness.sessions()
        harness.current = Person(sub="sub-a", google_token="ya29.a")
        assert sessions.trace_person() == "opaco-sub-a"

    # criterio: 15-C16
    def test_budget_key_is_the_person_of_the_request(self) -> None:
        h = _Harness()
        sessions = h.sessions()
        h.current = Person("sub-A", "ya29.A")
        assert sessions.budget_key() == "sub-A"
        h.current = Person("sub-B", "ya29.B")
        assert sessions.budget_key() == "sub-B"

    def test_google_token_of_the_request_is_used(self) -> None:
        h = _Harness()
        sessions = h.sessions()
        client = h.use(sessions, "sub-A", "ya29.A-1")
        assert client.token_provider() == "ya29.A-1"
        h.use(sessions, "sub-A", "ya29.A-2")
        assert client.token_provider() == "ya29.A-2"

    # criterio: 14-C21
    def test_idle_session_is_closed_and_rebuilt(self) -> None:
        h = _Harness()
        sessions = h.sessions()
        first = h.use(sessions, "sub-A")
        h.clock.now += _IDLE + 1
        second = h.use(sessions, "sub-A")
        assert first.closed is True
        assert second is not first
        assert second.closed is False

    # criterio: 14-C21
    def test_session_within_idle_timeout_is_kept(self) -> None:
        h = _Harness()
        sessions = h.sessions()
        first = h.use(sessions, "sub-A")
        h.clock.now += _IDLE - 1
        assert h.use(sessions, "sub-A") is first
        assert first.closed is False

    # criterio: 14-C21
    def test_least_recently_used_session_is_closed_over_the_cap(self) -> None:
        h = _Harness()
        sessions = h.sessions(max_sessions=2)
        a = h.use(sessions, "sub-A")
        h.clock.now += 1
        b = h.use(sessions, "sub-B")
        h.clock.now += 1
        h.use(sessions, "sub-A")  # A torna la più recente
        h.clock.now += 1
        c = h.use(sessions, "sub-C")
        assert b.closed is True
        assert a.closed is False
        assert c.closed is False
        assert len(sessions) == 2  # noqa: PLR2004

    # criterio: 14-C21
    def test_session_in_use_is_not_closed(self) -> None:
        h = _Harness()
        sessions = h.sessions(max_sessions=1)
        h.current = Person("sub-A", "ya29.A")
        with sessions.acquire() as a:
            h.clock.now += _IDLE + 1
            b = h.use(sessions, "sub-B")
            assert a.closed is False
        assert b.closed is False

    def test_lock_of_one_person_does_not_block_another(self) -> None:
        h = _Harness()
        sessions = h.sessions()
        holding = threading.Event()
        release = threading.Event()
        current = threading.local()

        def person() -> Person:
            return current.person  # type: ignore[no-any-return]

        sessions._current_person = person

        def hold_a() -> None:
            current.person = Person("sub-A", "ya29.A")
            with sessions.acquire():
                holding.set()
                release.wait(5)

        thread = threading.Thread(target=hold_a)
        thread.start()
        assert holding.wait(5)
        done = threading.Event()

        def use_b() -> None:
            current.person = Person("sub-B", "ya29.B")
            with sessions.acquire():
                done.set()

        other = threading.Thread(target=use_b)
        other.start()
        assert done.wait(5), "B was blocked by A"
        release.set()
        thread.join(5)
        other.join(5)

    # criterio: 14-C52
    @pytest.mark.usefixtures("fresh_loggers")
    def test_failing_close_of_an_evicted_session_does_not_leak(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        h = _Harness()
        sessions = h.sessions()
        h.use(sessions, "sub-A")
        h.built[0].close = _raise_on_close  # type: ignore[method-assign]
        h.clock.now += _IDLE + 1
        # B fa scadere la sessione inattiva di A, la cui chiusura fallisce.
        with structlog.testing.capture_logs() as logs:
            client_b = h.use(sessions, "sub-B")
        assert [log["event"] for log in logs] == ["mcp.session_close_failed"]
        assert logs[0]["error"] == "RuntimeError"
        assert "chiusura fallita" not in repr(logs)
        assert client_b is h.built[1]
        assert len(sessions) == 1
        assert sessions._sessions["sub-B"].in_use == 0
        h.clock.now += _IDLE + 1
        h.use(sessions, "sub-C")
        assert h.built[1].closed
        assert "sub-A" not in caplog.text
        assert "ya29" not in caplog.text

    def test_identity_fields(self) -> None:
        assert _Harness().sessions().identity_fields() == {
            "identity_type": "google_oauth2",
            "origin": "server_login",
            "warnings": (),
        }

    def test_person_repr_hides_the_token(self) -> None:
        assert "ya29" not in repr(Person("sub-A", "ya29.segreto"))


async def _call(net: Any, token: str, tool: str, arguments: dict[str, Any] | None = None) -> Any:
    async with net.bearer_client(token) as client:
        return await client.call_tool(tool, arguments or {}, raise_on_error=False)


class TestPersonPerRequest:
    # criterio: 14-C17
    @pytest.mark.asyncio
    @respx.mock
    async def test_each_person_gets_their_own_identity(self, tmp_path: Path) -> None:
        interacta = FakeInteracta()
        routes = interacta.install()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            a = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            b = (await login(http, PERSON_B, resource=RESOURCE)).tokens["access_token"]
            alternate = [await _call(net, token, "get_current_identity") for token in (a, b, a, b)]
            together = await asyncio.gather(
                *(_call(net, token, "get_current_identity") for token in (a, b, a, b))
            )
        for results in (alternate, together):
            ids = [data_of(result)["user"]["id"] for result in results]
            assert ids == [USER_IDS["A"], USER_IDS["B"], USER_IDS["A"], USER_IDS["B"]]
        # Ogni richiesta a Interacta porta il token dello scambio della stessa persona.
        exchanged_by = {token.split("-")[1] for token in interacta.exchanged}
        assert exchanged_by == {"A", "B"}
        assert len(interacta.exchanged) == 2  # noqa: PLR2004
        for call in routes["identity"].calls:
            person = person_of_interacta_token(call.request.headers["Authorization"])
            assert person.key in {"A", "B"}
        assert interacta.identity_calls.count("A") == 4  # noqa: PLR2004
        assert interacta.identity_calls.count("B") == 4  # noqa: PLR2004

    # criterio: 14-C18
    @pytest.mark.asyncio
    @respx.mock
    async def test_slow_call_of_one_person_does_not_block_the_others(self, tmp_path: Path) -> None:
        interacta = FakeInteracta()
        interacta.install()
        release = threading.Event()
        started: list[str] = []

        def slow_communities(request: httpx.Request) -> httpx.Response:
            person = person_of_interacta_token(request.headers["Authorization"])
            started.append(person.key)
            if person.key == "A":
                release.wait(10)
            return httpx.Response(200, json={"communities": []})

        respx.get(f"{COMMUNITIES}/view-post").mock(side_effect=slow_communities)
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            a = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            b = (await login(http, PERSON_B, resource=RESOURCE)).tokens["access_token"]
            first_a = asyncio.create_task(_call(net, a, "list_communities"))
            while "A" not in started:
                await asyncio.sleep(0.01)
            second_a = asyncio.create_task(_call(net, a, "list_communities"))
            other = await asyncio.wait_for(_call(net, b, "list_communities"), 10)
            health = await http.get("/health")
            await asyncio.sleep(0.2)
            assert started.count("A") == 1, "the second call of A did not wait"
            release.set()
            results = await asyncio.wait_for(asyncio.gather(first_a, second_a), 10)
        assert data_of(other) == {"items": []}
        assert health.status_code == 200  # noqa: PLR2004
        assert started.count("A") == 2  # noqa: PLR2004
        assert all(data_of(result) == {"items": []} for result in results)

    # criterio: 14-C48
    @pytest.mark.asyncio
    @respx.mock
    async def test_queued_calls_of_one_person_do_not_use_up_the_thread_pool(
        self, tmp_path: Path
    ) -> None:
        interacta = FakeInteracta()
        interacta.install()
        release = threading.Event()
        started: list[str] = []
        running = 0
        overlapped = False

        def slow_communities(request: httpx.Request) -> httpx.Response:
            nonlocal running, overlapped
            person = person_of_interacta_token(request.headers["Authorization"])
            started.append(person.key)
            if person.key == "A":
                running += 1
                overlapped = overlapped or running > 1
                release.wait(10)
                running -= 1
            return httpx.Response(200, json={"communities": []})

        respx.get(f"{COMMUNITIES}/view-post").mock(side_effect=slow_communities)
        net = network_server(tmp_path)
        # Il pool di thread del server ridotto a due, per questo ciclo degli eventi soltanto.
        limiter = anyio.to_thread.current_default_thread_limiter()
        saved = limiter.total_tokens
        limiter.total_tokens = 2
        try:
            async with http_client(net.app, PUBLIC_URL) as http:
                a = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
                b = (await login(http, PERSON_B, resource=RESOURCE)).tokens["access_token"]
                first_a = asyncio.create_task(_call(net, a, "list_communities"))
                while "A" not in started:
                    await asyncio.sleep(0.01)
                queued = [asyncio.create_task(_call(net, a, "list_communities")) for _ in range(3)]
                # Le chiamate in coda arrivano al server e si mettono in attesa.
                await asyncio.sleep(0.5)
                other = await asyncio.wait_for(_call(net, b, "list_communities"), 5)
                assert started.count("A") == 1
                release.set()
                results = await asyncio.wait_for(asyncio.gather(first_a, *queued), 10)
        finally:
            release.set()
            limiter.total_tokens = saved
        assert data_of(other) == {"items": []}
        assert started.count("A") == 4  # noqa: PLR2004
        assert not overlapped
        assert all(data_of(result) == {"items": []} for result in results)
        queues = [mw for mw in net.mcp.middleware if isinstance(mw, PersonQueueMiddleware)]
        assert len(queues) == 1
        assert queues[0].waiting == {}

    # criterio: 14-C19
    @pytest.mark.asyncio
    @respx.mock
    async def test_renewed_google_token_is_used_for_the_next_exchange(self, tmp_path: Path) -> None:
        interacta = FakeInteracta(seconds=-60)  # token Interacta già scaduti
        interacta.install()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            trace = await login(http, PERSON_A, resource=RESOURCE)
            first = await _call(net, trace.tokens["access_token"], "get_current_identity")
            renewed = await refresh(http, trace.client_id, trace.tokens["refresh_token"])
            second = await _call(net, json_of(renewed)["access_token"], "get_current_identity")
        assert data_of(first)["user"]["id"] == USER_IDS["A"]
        assert data_of(second)["user"]["id"] == USER_IDS["A"]
        assert interacta.exchanged[0] == PERSON_A.access_token(1)
        assert interacta.exchanged[-1] == PERSON_A.access_token(2)
        assert not any("/authorize" in call for call in net.google.calls)

    # criterio: 14-C20
    @pytest.mark.asyncio
    @pytest.mark.parametrize("status", [401, 403])
    @respx.mock
    async def test_rejected_exchange_asks_to_sign_in_again(
        self, tmp_path: Path, status: int
    ) -> None:
        respx.post(GOOGLE_EXCHANGE_URL).mock(return_value=httpx.Response(status, json={}))
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            token = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            first = await _call(net, token, "get_current_identity")
            second = await _call(net, token, "list_communities")
        for result in (first, second):
            assert result.is_error is True
            text = text_of(result)
            assert text.startswith("[authentication]"), text
            assert "Sign in again from your MCP client" in text
            assert "pynteracta auth login" not in text

    # criterio: 14-C20
    @pytest.mark.asyncio
    @respx.mock
    async def test_token_rejected_by_google_gets_401_before_the_tool(self, tmp_path: Path) -> None:
        interacta = FakeInteracta()
        routes = interacta.install()
        net = network_server(tmp_path)
        async with http_client(net.app, PUBLIC_URL) as http:
            token = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            net.google.revoked.add(PERSON_A.access_token(1))
            response = await http.post(
                "/mcp",
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json, text/event-stream",
                },
            )
            health = await http.get("/health")
        assert response.status_code == 401  # noqa: PLR2004
        assert routes["exchange"].call_count == 0
        assert health.status_code == 200  # noqa: PLR2004


class TestRateLimit:
    # criterio: 14-C22
    @pytest.mark.asyncio
    @respx.mock
    async def test_third_call_in_a_minute_is_rate_limited(self, tmp_path: Path) -> None:
        interacta = FakeInteracta()
        interacta.install()
        net = network_server(tmp_path, rate_limit=2)
        (limiter,) = [m for m in net.mcp.middleware if isinstance(m, PersonRateLimitMiddleware)]
        clock = _Clock()
        limiter.clock = clock
        async with http_client(net.app, PUBLIC_URL) as http:
            a = (await login(http, PERSON_A, resource=RESOURCE)).tokens["access_token"]
            b = (await login(http, PERSON_B, resource=RESOURCE)).tokens["access_token"]
            first = [await _call(net, a, "get_current_identity") for _ in range(2)]
            calls_before = interacta.identity_calls.count("A")
            limited = await _call(net, a, "get_current_identity")
            calls_after = interacta.identity_calls.count("A")
            other = await _call(net, b, "get_current_identity")
            clock.now += 61
            later = await _call(net, a, "get_current_identity")
        assert all(result.is_error is False for result in first)
        assert limited.is_error is True
        assert text_of(limited).startswith("[rate_limited]")
        assert "Wait a minute" in text_of(limited)
        assert calls_after == calls_before
        assert data_of(other)["user"]["id"] == USER_IDS["B"]
        assert data_of(later)["user"]["id"] == USER_IDS["A"]
