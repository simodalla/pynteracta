# SPDX-License-Identifier: Apache-2.0
"""Fotografia dell'interfaccia pubblica del login Google riusabile (spec 19).

I nomi esportati da ``pynteracta.keychain``, ``pynteracta.google_oauth`` e
``pynteracta.google_session`` sono usati da altri pacchetti: nomi, firme e campi sono
confrontati con una fotografia salvata. Se questo test fallisce l'interfaccia è cambiata: la
fotografia si aggiorna (``--snapshot-update``) solo insieme a una spec di ``pynteracta``, e una
modifica incompatibile porta una nota di rottura nel changelog.
"""

from __future__ import annotations

import dataclasses
import importlib
import inspect
import re
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from signature_helpers import describe_callable, describe_fields
from syrupy.assertion import SnapshotAssertion

from pynteracta import google_oauth, google_session, keychain

_ROOT = Path(__file__).resolve().parents[2]
_REFERENCE_PAGE = _ROOT / "docs" / "api" / "google_session.md"
MODULES: tuple[ModuleType, ...] = (keychain, google_oauth, google_session)

_EXPECTED_NAMES = {
    "pynteracta.keychain": {"Keychain", "KeyringBackend", "open_service_keychain"},
    "pynteracta.google_oauth": {
        "DEFAULT_SCOPES",
        "GoogleTokens",
        "LoginHints",
        "LoopbackReceiver",
        "OAuthClient",
        "Pkce",
        "build_auth_url",
        "exchange_code",
        "fetch_email",
        "google_transport",
        "loopback_redirect_uri",
        "new_pkce",
        "read_client_file",
        "read_redirect_url",
        "refresh_access_token",
        "revoke",
    },
    "pynteracta.google_session": {
        "KEYCHAIN_AVAILABLE",
        "GoogleSession",
        "GoogleSignIn",
        "ManualSignIn",
        "SessionStatus",
        "begin_manual_sign_in",
        "complete_sign_in",
        "delete_client_secret",
        "delete_session",
        "read_client_secret",
        "read_session",
        "renew_session",
        "revoke_session",
        "save_client_secret",
        "save_session",
        "session_status",
        "sign_in",
    },
}


def _describe_class(cls: type) -> dict[str, Any]:
    """Campi (se dataclass), costruttore, metodi e proprietà pubblici di una classe."""
    described: dict[str, Any] = {"kind": "class"}
    if dataclasses.is_dataclass(cls):
        described["kind"] = "dataclass"
        described["fields"] = describe_fields(cls)
    elif getattr(cls, "_is_protocol", False):
        # Un Protocol non si costruisce: il suo __init__ è di typing e cambia con Python.
        described["kind"] = "protocol"
    elif "__init__" in vars(cls):
        described["init"] = describe_callable(cls)
    members: dict[str, Any] = {}
    for name, member in sorted(vars(cls).items()):
        if name.startswith("_"):
            continue
        if isinstance(member, property):
            assert member.fget is not None
            members[name] = ["property", *describe_callable(member.fget)[-1:]]
        elif inspect.isfunction(member):
            members[name] = describe_callable(member)
    if members:
        described["members"] = members
    return described


def _describe(value: Any) -> Any:
    if inspect.isclass(value):
        return _describe_class(value)
    if callable(value):
        return describe_callable(value)
    return {"kind": "constant", "value": repr(value)}


def _public_interface() -> dict[str, dict[str, Any]]:
    return {
        module.__name__: {name: _describe(getattr(module, name)) for name in sorted(module.__all__)}
        for module in MODULES
    }


def _reference_members() -> dict[str, set[str]]:
    """Per ogni modulo della pagina di riferimento, i nomi elencati sotto ``members``."""
    listed: dict[str, set[str]] = {}
    current: str | None = None
    for line in _REFERENCE_PAGE.read_text(encoding="utf-8").splitlines():
        block = re.fullmatch(r"::: (pynteracta\.[a-z_.]+)", line)
        if block:
            current = block.group(1)
            listed[current] = set()
            continue
        member = re.fullmatch(r"        - ([A-Za-z_]+)", line)
        if member and current is not None:
            listed[current].add(member.group(1))
        elif line and not line.startswith(" "):
            current = None
    return listed


# criterio: 19-C27
@pytest.mark.parametrize("module", MODULES, ids=lambda module: module.__name__)
def test_every_public_name_is_importable_and_exported(module: ModuleType) -> None:
    assert set(module.__all__) == _EXPECTED_NAMES[module.__name__]
    assert len(module.__all__) == len(set(module.__all__))
    fresh = importlib.import_module(module.__name__)
    for name in module.__all__:
        assert hasattr(fresh, name), f"{module.__name__}.{name} is exported but missing"


# criterio: 19-C27
def test_names_and_signatures_match_the_saved_picture(snapshot: SnapshotAssertion) -> None:
    # Se fallisce, l'interfaccia usata da altri pacchetti è cambiata: aggiornare la fotografia
    # solo con una spec, e segnare la rottura nel changelog se la modifica è incompatibile.
    assert _public_interface() == snapshot


# criterio: 19-C27, 19-C30
def test_reference_page_lists_exactly_the_public_names() -> None:
    listed = _reference_members()
    assert listed == {module.__name__: set(module.__all__) for module in MODULES}


# criterio: 19-C27
def test_hidden_fields_stay_out_of_repr() -> None:
    # La fotografia fissa anche quali campi restano fuori dal repr: qui i nomi, per esteso.
    hidden = {
        "GoogleTokens": ["access_token", "refresh_token"],
        "Pkce": ["verifier", "state"],
        "OAuthClient": ["client_secret"],
        "GoogleSignIn": ["access_token", "refresh_token", "email"],
        "GoogleSession": ["refresh_token", "email"],
        "ManualSignIn": ["auth_url"],
        "SessionStatus": ["account"],
    }
    for module in (google_oauth, google_session):
        for name in module.__all__:
            cls = getattr(module, name)
            if not dataclasses.is_dataclass(cls):
                continue
            no_repr = [f.name for f in dataclasses.fields(cls) if not f.repr]
            assert no_repr == hidden.get(name, []), name
