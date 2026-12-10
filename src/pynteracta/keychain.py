# SPDX-License-Identifier: Apache-2.0
"""Accesso al portachiavi di sistema per la sessione Google e il client secret (spec 10).

È l'unico modulo che legge e scrive refresh token e client secret. ``keyring`` arriva con
l'extra ``pynteracta[google]`` ed è importato solo dentro :func:`open_service_keychain`, così
l'installazione base non lo richiede. Sono accettati solo i portachiavi di sistema elencati in
``_ACCEPTED_MODULES``: un backend assente, nullo, che conserva in chiaro su file o sconosciuto è
rifiutato, senza ripiego (RNF-012).

Un altro pacchetto usa lo stesso portachiavi con un nome di servizio proprio (spec 19):
:func:`open_service_keychain`, :class:`Keychain` e :class:`KeyringBackend` sono l'interfaccia
pubblica. Il servizio ``pynteracta``, :func:`open_keychain` e i nomi delle voci che
``pynteracta`` usa per sé restano interni.
"""

from __future__ import annotations

import importlib
from typing import Any, Protocol

from pynteracta.auth import build_cache_key
from pynteracta.exceptions import ConfigurationError

__all__ = ["Keychain", "KeyringBackend", "open_service_keychain"]

SERVICE = "pynteracta"

_ACCEPTED_MODULES = frozenset(
    {
        "keyring.backends.macOS",
        "keyring.backends.Windows",
        "keyring.backends.SecretService",
        "keyring.backends.libsecret",
        "keyring.backends.kwallet",
    }
)
_CHAINER_MODULE = "keyring.backends.chainer"

_MISSING_KEYRING = "The integrated Google login needs the system keychain support"
_NO_KEYCHAIN = "No system keychain available"
# I suggerimenti di pynteracta: con questi i due messaggi sono quelli di sempre.
_INSTALL_HINT = "install pynteracta[google]."
_UNAVAILABLE_HINT = (
    "use a static Google token instead (--google-token or $PYNTERACTA_GOOGLE_OAUTH2_TOKEN)."
)


def _with_hint(problem: str, hint: str | None) -> str:
    """Il problema seguito dal suggerimento di chi chiama, o dal solo punto."""
    return f"{problem}: {hint}" if hint else f"{problem}."


class KeyringBackend(Protocol):
    """Le tre operazioni di un backend di ``keyring`` usate da :class:`Keychain`."""

    def get_password(self, service: str, username: str) -> str | None: ...

    def set_password(self, service: str, username: str, password: str) -> None: ...

    def delete_password(self, service: str, username: str) -> None: ...


class Keychain:
    """Voci di un servizio nel portachiavi di sistema.

    Il servizio è dell'istanza: voci con lo stesso nome in servizi diversi non si vedono. Un
    errore del backend diventa :class:`ConfigurationError` con il solo tipo dell'errore: il
    messaggio originale potrebbe contenere il valore, quindi non è riportato né concatenato.

    Si ottiene da :func:`open_service_keychain`, che sceglie il backend e rifiuta i portachiavi
    assenti o in chiaro su file. Costruita a mano prende il backend così com'è: quel controllo
    non c'è.

    Raises:
        ConfigurationError: nome del servizio vuoto, prima di qualunque accesso al backend.
    """

    def __init__(self, backend: KeyringBackend, service: str = SERVICE) -> None:
        _check_service(service)
        self._backend = backend
        self._service = service

    @property
    def service(self) -> str:
        """Il nome del servizio a cui appartengono le voci."""
        return self._service

    # Gli errori del backend si sollevano fuori dai blocchi ``except``: ``from None`` nasconde
    # l'eccezione originale ma la lascia in ``__context__``, e quella può portare il valore.

    def get(self, entry: str) -> str | None:
        """Il valore della voce, o ``None`` se non c'è."""
        _check_entry(entry)
        error: ConfigurationError | None = None
        value: str | None = None
        try:
            value = self._backend.get_password(self._service, entry)
        except Exception as exc:
            error = _keychain_error("read", exc)
        if error is not None:
            raise error
        return value

    def set(self, entry: str, value: str) -> None:
        """Scrive (o sostituisce) la voce."""
        _check_entry(entry)
        error: ConfigurationError | None = None
        try:
            self._backend.set_password(self._service, entry, value)
        except Exception as exc:
            error = _keychain_error("write", exc)
        if error is not None:
            raise error

    def delete(self, entry: str) -> None:
        """Elimina la voce; una voce assente non è un errore."""
        if self.get(entry) is None:
            return
        error: ConfigurationError | None = None
        try:
            self._backend.delete_password(self._service, entry)
        except Exception as exc:
            error = _keychain_error("delete", exc)
        if error is not None:
            raise error


def _check_service(service: str) -> None:
    """Rifiuta un nome di servizio vuoto prima di qualunque accesso al portachiavi."""
    if not service.strip():
        raise ConfigurationError("Keychain service name is empty.")


def _check_entry(entry: str) -> None:
    """Rifiuta un nome di voce vuoto prima di qualunque chiamata al backend."""
    if not entry.strip():
        raise ConfigurationError("Keychain entry name is empty.")


def _keychain_error(action: str, exc: Exception) -> ConfigurationError:
    return ConfigurationError(f"System keychain error ({action}): {type(exc).__name__}.")


def session_entry(api_base: str, profile_name: str) -> str:
    """Nome della voce della sessione Google: per tenant e profilo, come la cache del token."""
    return f"google-session:{build_cache_key(api_base, profile_name)}"


def client_secret_entry(client_id: str) -> str:
    """Nome della voce del client secret: legata all'id del client OAuth."""
    return f"google-client-secret:{client_id}"


def _module_of(backend: Any) -> str:
    return str(type(backend).__module__)


def _is_accepted(backend: Any) -> bool:
    module = _module_of(backend)
    if module == _CHAINER_MODULE:
        inner = list(getattr(backend, "backends", []) or [])
        return bool(inner) and all(_module_of(b) in _ACCEPTED_MODULES for b in inner)
    return module in _ACCEPTED_MODULES


def open_service_keychain(
    service: str,
    *,
    install_hint: str | None = None,
    unavailable_hint: str | None = None,
) -> Keychain:
    """Apre il portachiavi di sistema per le voci del servizio ``service``.

    Args:
        service: nome del servizio, proprio di chi chiama.
        install_hint: frase aggiunta al messaggio quando ``keyring`` non è installato (per
            esempio cosa installare).
        unavailable_hint: frase aggiunta al messaggio quando il sistema non ha un portachiavi
            accettato (per esempio cosa usare al suo posto).

    Raises:
        ConfigurationError: nome del servizio vuoto; ``keyring`` non installato; backend non
            accettato (assente, nullo, in chiaro su file, sconosciuto). Senza suggerimenti il
            messaggio dice solo il problema.
    """
    _check_service(service)
    try:
        keyring = importlib.import_module("keyring")
    except ImportError:
        raise ConfigurationError(_with_hint(_MISSING_KEYRING, install_hint)) from None
    backend: Any = None
    try:
        backend = keyring.get_keyring()
    except Exception:
        backend = None
    if backend is None or not _is_accepted(backend):
        raise ConfigurationError(_with_hint(_NO_KEYCHAIN, unavailable_hint))
    return Keychain(backend, service)


def open_keychain() -> Keychain:
    """Apre il portachiavi di sistema per le voci di ``pynteracta``.

    Raises:
        ConfigurationError: ``keyring`` non installato (il messaggio cita
            ``pynteracta[google]``), oppure backend non accettato (il messaggio rimanda al token
            statico).
    """
    return open_service_keychain(
        SERVICE, install_hint=_INSTALL_HINT, unavailable_hint=_UNAVAILABLE_HINT
    )
