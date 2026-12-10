# SPDX-License-Identifier: Apache-2.0
"""Test del modulo ``keychain``: portachiavi accettati e rifiutati, extra assente (spec 10).

Con la spec 19 anche il portachiavi di un altro pacchetto: servizio proprio e suggerimenti.
"""

from __future__ import annotations

import importlib
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from google_fakes import CLIENT_ID, CLIENT_SECRET, MemoryKeychain
from keyring.backends import chainer, fail, null
from keyring.errors import PasswordSetError
from typer.testing import CliRunner

from pynteracta import keychain
from pynteracta.auth import build_cache_key
from pynteracta.cli import app
from pynteracta.exceptions import ConfigurationError

_PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


def _backend_of_module(module: str) -> Any:
    """Un backend finto il cui tipo dichiara il modulo ``module``."""
    cls = type("Keyring", (), {"__module__": module})
    return cls()


def _use_backend(monkeypatch: pytest.MonkeyPatch, backend: Any) -> None:
    import keyring  # noqa: PLC0415

    monkeypatch.setattr(keyring, "get_keyring", lambda: backend)


class TestOpenKeychain:
    # criterio: 10-C05
    def test_missing_keyring_names_the_extra(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setitem(sys.modules, "keyring", None)
        with pytest.raises(ConfigurationError, match=r"pynteracta\[google\]"):
            keychain.open_keychain()

    # criterio: 10-C06
    @pytest.mark.parametrize(
        "backend",
        [fail.Keyring(), null.Keyring(), _backend_of_module("keyrings.alt.file")],
        ids=["fail", "null", "plaintext-file"],
    )
    def test_rejected_backends_point_to_static_token(
        self, monkeypatch: pytest.MonkeyPatch, backend: Any
    ) -> None:
        _use_backend(monkeypatch, backend)
        with pytest.raises(ConfigurationError, match="static Google token"):
            keychain.open_keychain()

    # criterio: 10-C06
    @pytest.mark.parametrize(
        "module",
        [
            "keyring.backends.macOS",
            "keyring.backends.Windows",
            "keyring.backends.SecretService",
            "keyring.backends.libsecret",
            "keyring.backends.kwallet",
        ],
    )
    def test_accepted_backends(self, monkeypatch: pytest.MonkeyPatch, module: str) -> None:
        _use_backend(monkeypatch, _backend_of_module(module))
        assert isinstance(keychain.open_keychain(), keychain.Keychain)

    # criterio: 10-C06
    def test_homogeneous_chainer_accepted(self, monkeypatch: pytest.MonkeyPatch) -> None:
        backend = chainer.ChainerBackend.__new__(chainer.ChainerBackend)
        monkeypatch.setattr(
            chainer.ChainerBackend,
            "backends",
            [_backend_of_module("keyring.backends.SecretService")],
        )
        _use_backend(monkeypatch, backend)
        assert isinstance(keychain.open_keychain(), keychain.Keychain)

    # criterio: 10-C06
    @pytest.mark.parametrize(
        "inner",
        [
            [_backend_of_module("keyring.backends.SecretService"), null.Keyring()],
            [],
        ],
        ids=["mixed", "empty"],
    )
    def test_mixed_or_empty_chainer_rejected(
        self, monkeypatch: pytest.MonkeyPatch, inner: list[Any]
    ) -> None:
        backend = chainer.ChainerBackend.__new__(chainer.ChainerBackend)
        monkeypatch.setattr(chainer.ChainerBackend, "backends", inner)
        _use_backend(monkeypatch, backend)
        with pytest.raises(ConfigurationError, match="static Google token"):
            keychain.open_keychain()


class TestKeychainEntries:
    def test_get_set_delete(self) -> None:
        kc = MemoryKeychain()
        assert kc.get("x") is None
        kc.set("x", "v")
        assert kc.get("x") == "v"
        kc.delete("x")
        assert kc.get("x") is None
        kc.delete("x")  # voce assente: nessun errore

    def test_entry_names(self) -> None:
        api_base = "https://api.example.com/portal/api/external/v2"
        assert keychain.session_entry(api_base, "prod") == (
            f"google-session:{build_cache_key(api_base, 'prod')}"
        )
        assert keychain.client_secret_entry(CLIENT_ID) == f"google-client-secret:{CLIENT_ID}"

    def test_service_name(self) -> None:
        kc = MemoryKeychain()
        kc.set("x", "v")
        assert ("pynteracta", "x") in kc._memory.store

    # criterio: 10-C06
    def test_keyring_error_becomes_configuration_error_without_value(self) -> None:
        class _Broken:
            def get_password(self, service: str, username: str) -> str | None:
                raise PasswordSetError(CLIENT_SECRET)

            def set_password(self, service: str, username: str, password: str) -> None:
                raise PasswordSetError(password)

            def delete_password(self, service: str, username: str) -> None:
                raise RuntimeError(CLIENT_SECRET)

        kc = keychain.Keychain(_Broken())
        for call in (
            lambda: kc.set("x", CLIENT_SECRET),
            lambda: kc.get("x"),
            lambda: kc.delete("x"),
        ):
            with pytest.raises(ConfigurationError) as info:
                call()
            assert CLIENT_SECRET not in str(info.value)
            assert CLIENT_SECRET not in repr(info.value)
            assert info.value.__cause__ is None
            # Nemmeno ``__context__``: ``from None`` lo nasconde ma lo lascia raggiungibile.
            assert info.value.__context__ is None


class TestPackaging:
    # criterio: 10-C37
    def test_keyring_only_in_google_extra(self) -> None:
        project = tomllib.loads(_PYPROJECT.read_text(encoding="utf-8"))["project"]
        assert not any(dep.startswith("keyring") for dep in project["dependencies"])
        assert any(dep.startswith("keyring") for dep in project["optional-dependencies"]["google"])

    # criterio: 10-C37
    def test_imports_without_keyring(self) -> None:
        code = (
            "import sys; sys.modules['keyring'] = None; "
            "import pynteracta, pynteracta.client, pynteracta.cli, pynteracta.keychain"
        )
        result = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=False
        )
        assert result.returncode == 0, result.stderr

    # criterio: 10-C37
    def test_service_account_whoami_without_keyring(
        self, monkeypatch: pytest.MonkeyPatch, respx_mock: Any
    ) -> None:
        from api_helpers import load_payload, mock_json  # noqa: PLC0415

        monkeypatch.setitem(sys.modules, "keyring", None)
        mock_json(
            "GET", "core/auth/current-user-data", load_payload("current_user_data_response.json")
        )
        result = CliRunner().invoke(
            app, ["auth", "whoami"], env={"PYNTERACTA_BASE_URL": "https://api.example.com"}
        )
        assert result.exit_code == 0, result.output


# ---------------------------------------------------------------------------
# Portachiavi con il servizio di chi chiama (spec 19)
# ---------------------------------------------------------------------------

# Stringhe dei messaggi di pynteracta che un altro pacchetto non deve vedere (19-C20).
PYNTERACTA_HINTS = (
    "pynteracta auth login",
    "--replace-client-secret",
    "--google-token",
    "pynteracta[google]",
)

_ACCEPTED = "keyring.backends.macOS"


class _CountingBackend:
    """Backend che conta le chiamate: serve a provare che non ne arriva nessuna."""

    def __init__(self) -> None:
        self.calls = 0

    def get_password(self, service: str, username: str) -> str | None:
        self.calls += 1
        return None

    def set_password(self, service: str, username: str, password: str) -> None:
        self.calls += 1

    def delete_password(self, service: str, username: str) -> None:
        self.calls += 1


class TestServiceKeychain:
    # criterio: 19-C07
    def test_services_do_not_see_each_other(self) -> None:
        mine = MemoryKeychain()
        other = mine.for_service("svc-a")
        third = mine.for_service("svc-b")
        other.set("entry", "value-a")
        mine.set("entry", "value-pynteracta")
        assert other.get("entry") == "value-a"
        assert mine.get("entry") == "value-pynteracta"
        assert third.get("entry") is None
        other.delete("entry")
        assert other.get("entry") is None
        assert mine.get("entry") == "value-pynteracta"

    def test_service_attribute(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _use_backend(monkeypatch, _backend_of_module(_ACCEPTED))
        assert keychain.open_service_keychain("svc-a").service == "svc-a"
        assert keychain.open_keychain().service == "pynteracta"
        assert keychain.Keychain(_CountingBackend()).service == "pynteracta"

    # criterio: 19-C09
    @pytest.mark.parametrize(
        "backend",
        [fail.Keyring(), null.Keyring(), _backend_of_module("keyrings.alt.file")],
        ids=["fail", "null", "plaintext-file"],
    )
    def test_rejected_backends_for_any_service(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, backend: Any
    ) -> None:
        monkeypatch.chdir(tmp_path)
        _use_backend(monkeypatch, backend)
        with pytest.raises(ConfigurationError, match="No system keychain available"):
            keychain.open_service_keychain("svc-a")
        assert list(tmp_path.iterdir()) == []

    # criterio: 19-C09
    def test_mixed_chainer_rejected_for_any_service(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.chdir(tmp_path)
        backend = chainer.ChainerBackend.__new__(chainer.ChainerBackend)
        monkeypatch.setattr(
            chainer.ChainerBackend,
            "backends",
            [_backend_of_module(_ACCEPTED), _backend_of_module("keyrings.alt.file")],
        )
        _use_backend(monkeypatch, backend)
        with pytest.raises(ConfigurationError, match="No system keychain available"):
            keychain.open_service_keychain("svc-a")
        assert list(tmp_path.iterdir()) == []

    # criterio: 19-C09
    def test_keyring_failure_is_no_keychain(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import keyring  # noqa: PLC0415

        def broken() -> Any:
            raise RuntimeError("backend exploded")

        monkeypatch.setattr(keyring, "get_keyring", broken)
        with pytest.raises(ConfigurationError) as info:
            keychain.open_service_keychain("svc-a")
        assert info.value.args[0] == "No system keychain available."
        assert info.value.__cause__ is None
        assert info.value.__context__ is None

    # criterio: 19-C10
    @pytest.mark.parametrize("service", ["", "   ", "\t\n"], ids=["empty", "spaces", "blank"])
    def test_empty_service_never_reaches_keyring(
        self, monkeypatch: pytest.MonkeyPatch, service: str
    ) -> None:
        def forbidden(name: str) -> Any:
            pytest.fail(f"import_module({name!r}) called for an empty service")

        monkeypatch.setattr(importlib, "import_module", forbidden)
        with pytest.raises(ConfigurationError) as info:
            keychain.open_service_keychain(service)
        assert info.value.args[0] == "Keychain service name is empty."

    # criterio: 19-C10
    @pytest.mark.parametrize("service", ["", "   ", "\t\n"], ids=["empty", "spaces", "blank"])
    def test_hand_built_keychain_refuses_an_empty_service(self, service: str) -> None:
        # Keychain è un nome pubblico: il controllo vale anche per chi lo costruisce a mano,
        # non solo per open_service_keychain.
        backend = _CountingBackend()
        with pytest.raises(ConfigurationError) as info:
            keychain.Keychain(backend, service)
        assert info.value.args[0] == "Keychain service name is empty."
        assert backend.calls == 0

    # criterio: 19-C10
    @pytest.mark.parametrize("entry", ["", "  "], ids=["empty", "spaces"])
    def test_empty_entry_never_reaches_the_backend(self, entry: str) -> None:
        backend = _CountingBackend()
        kc = keychain.Keychain(backend, "svc-a")
        for call in (
            lambda: kc.get(entry),
            lambda: kc.set(entry, CLIENT_SECRET),
            lambda: kc.delete(entry),
        ):
            with pytest.raises(ConfigurationError) as info:
                call()
            assert info.value.args[0] == "Keychain entry name is empty."
            assert CLIENT_SECRET not in str(info.value)
        assert backend.calls == 0

    # criterio: 19-C20
    def test_missing_keyring_with_caller_hint(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setitem(sys.modules, "keyring", None)
        with pytest.raises(ConfigurationError) as info:
            keychain.open_service_keychain("svc-a", install_hint="install example[extra].")
        message = info.value.args[0]
        assert message == (
            "The integrated Google login needs the system keychain support: install example[extra]."
        )
        assert not any(text in message for text in PYNTERACTA_HINTS)

    # criterio: 19-C20
    def test_no_keychain_with_caller_hint(self) -> None:
        # Il fixture automatico _no_system_keychain dà il backend "fail".
        with pytest.raises(ConfigurationError) as info:
            keychain.open_service_keychain("svc-a", unavailable_hint="set EXAMPLE_TOKEN instead.")
        message = info.value.args[0]
        assert message == "No system keychain available: set EXAMPLE_TOKEN instead."
        assert not any(text in message for text in PYNTERACTA_HINTS)

    # criterio: 19-C20
    def test_messages_without_hints_name_no_command(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with pytest.raises(ConfigurationError) as info:
            keychain.open_service_keychain("svc-a")
        assert info.value.args[0] == "No system keychain available."
        monkeypatch.setitem(sys.modules, "keyring", None)
        with pytest.raises(ConfigurationError) as info:
            keychain.open_service_keychain("svc-a")
        assert info.value.args[0] == (
            "The integrated Google login needs the system keychain support."
        )

    # criterio: 19-C28
    def test_open_without_keyring_in_a_clean_process(self) -> None:
        code = (
            "import sys; sys.modules['keyring'] = None\n"
            "import pynteracta\n"
            "from pynteracta import google_oauth, google_session, keychain\n"
            "assert google_session.__all__ and google_oauth.__all__ and keychain.__all__\n"
            "from pynteracta.exceptions import ConfigurationError\n"
            "try:\n"
            "    keychain.open_service_keychain('svc', install_hint='install example[extra].')\n"
            "except ConfigurationError as exc:\n"
            "    print(exc.args[0])\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=False
        )
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == (
            "The integrated Google login needs the system keychain support: install example[extra]."
        )

    def test_public_names(self) -> None:
        assert keychain.__all__ == ["Keychain", "KeyringBackend", "open_service_keychain"]
