# SPDX-License-Identifier: Apache-2.0
"""Sessioni per persona del server MCP di rete (spec 14)."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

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

    def test_identity_fields(self) -> None:
        assert _Harness().sessions().identity_fields() == {
            "identity_type": "google_oauth2",
            "origin": "server_login",
            "task_writes_enabled": False,
            "warnings": (),
        }

    def test_person_repr_hides_the_token(self) -> None:
        assert "ya29" not in repr(Person("sub-A", "ya29.segreto"))
