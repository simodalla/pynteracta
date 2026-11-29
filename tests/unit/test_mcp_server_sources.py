# SPDX-License-Identifier: Apache-2.0
"""Sorgente del client del server MCP su stdio: il profilo locale (spec 14, T03)."""

from __future__ import annotations

import threading

import pytest
from google_fakes import CLIENT_ID, MemoryKeychain, save_session
from mcp_helpers import SA_KEY, TENANT

from pynteracta import keychain
from pynteracta.client import InteractaClient
from pynteracta.config import Profile
from pynteracta.mcp_server.server import ServerContext
from pynteracta.mcp_server.sources import ProfileSource

_SA = Profile(base_url=TENANT, service_account_key=SA_KEY)


def test_profile_source_builds_one_client_and_reuses_it() -> None:
    source = ProfileSource(profile=_SA, profile_name="sa", enable_task_writes=False, warnings=())
    with source.acquire() as first:
        assert isinstance(first, InteractaClient)
    with source.acquire() as second:
        assert second is first


def test_profile_source_serialises_calls() -> None:
    source = ProfileSource(profile=_SA, profile_name="sa", enable_task_writes=False, warnings=())
    inside = threading.Event()
    release = threading.Event()
    entered: list[str] = []

    def first() -> None:
        with source.acquire():
            entered.append("first")
            inside.set()
            release.wait(5)

    thread = threading.Thread(target=first)
    thread.start()
    inside.wait(5)
    assert source.lock.acquire(blocking=False) is False
    release.set()
    thread.join(5)
    with source.acquire():
        entered.append("second")
    assert entered == ["first", "second"]


@pytest.mark.parametrize(
    ("profile", "opens_keychain"),
    [
        (_SA, False),
        (Profile(base_url=TENANT, auth_method="google_oauth2", google_oauth2_token="t"), False),
        (Profile(base_url=TENANT, auth_method="google_oauth2", google_client_id=CLIENT_ID), True),
    ],
    ids=["service_account", "google_static_token", "google_session"],
)
def test_profile_source_opens_keychain_only_for_google_session(
    monkeypatch: pytest.MonkeyPatch, profile: Profile, opens_keychain: bool
) -> None:
    kc = MemoryKeychain()
    save_session(kc, "p")
    opened: list[bool] = []

    def open_keychain() -> MemoryKeychain:
        opened.append(True)
        return kc

    monkeypatch.setattr(keychain, "open_keychain", open_keychain)
    source = ProfileSource(profile=profile, profile_name="p", enable_task_writes=False, warnings=())
    with source.acquire():
        pass
    assert bool(opened) is opens_keychain


def test_identity_fields_of_profile_source() -> None:
    source = ProfileSource(
        profile=_SA, profile_name="sa", enable_task_writes=True, warnings=("avviso",)
    )
    assert source.identity_fields() == {
        "identity_type": "service_account",
        "profile_name": "sa",
        "task_writes_enabled": True,
        "warnings": ("avviso",),
    }


def test_server_context_defaults_to_profile_source_on_stdio() -> None:
    context = ServerContext(profile=_SA, profile_name="sa", enable_task_writes=False, warnings=())
    assert isinstance(context.source, ProfileSource)
    assert context.mode == "stdio"
    with context.session() as client:
        assert client is context.get_client()
