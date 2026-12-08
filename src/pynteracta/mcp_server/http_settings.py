# SPDX-License-Identifier: Apache-2.0
"""Impostazioni e controlli d'avvio del server MCP di rete (spec 14, RF-028a).

Ogni impostazione si dà con l'opzione della CLI (o l'argomento di ``serve()``), con la
variabile d'ambiente ``PYNTERACTA_MCP_<NOME>`` o con la chiave omonima della tabella
``[mcp_server]`` di ``config.toml``, con precedenza opzione > variabile > file > predefinito.
I segreti (client secret, chiave del server, chiave TLS) si danno solo come percorso di un file
riservato: nessuna impostazione accetta il loro valore.

Ogni errore è una :class:`~pynteracta.exceptions.ConfigurationError` che nomina l'impostazione o
il file, mai il contenuto di un segreto. Questo modulo non importa fastmcp.
"""

from __future__ import annotations

import math
import os
import stat
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import platformdirs
import structlog

from pynteracta.exceptions import ConfigurationError
from pynteracta.mcp_server.writes import (
    DEFAULT_MAX_WRITES,
    WriteGroup,
    WritePolicy,
    parse_communities,
    parse_groups,
    parse_max_writes,
)

_log = structlog.get_logger("pynteracta.mcp_server.http_settings")

ENV_PREFIX = "PYNTERACTA_MCP_"
MIN_SERVER_KEY_BYTES = 32
_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1"})
_MAX_PORT = 65535
# Oltre, la data di scadenza di una registrazione non si calcola più (`OverflowError`).
MAX_CLIENT_REGISTRATION_TTL = 10 * 365 * 24 * 3600
# Sotto, la registrazione di un client attivo può scadere tra un rinnovo di token e l'altro:
# i token di accesso durano circa un'ora.
SHORT_CLIENT_REGISTRATION_TTL = 2 * 3600

REQUIRED = ("public_url", "web_client_id", "client_secret_file", "server_key_file")


def default_state_dir() -> Path:
    """La cartella dello stato predefinita: ``mcp-server`` nella cartella dati di pynteracta."""
    return Path(platformdirs.user_data_dir("pynteracta")) / "mcp-server"


DEFAULTS: dict[str, Any] = {
    "profile": None,
    "host": "127.0.0.1",
    "port": 8765,
    "tls_cert_file": None,
    "tls_key_file": None,
    "session_idle_timeout": 3600.0,
    "max_sessions": 200,
    "rate_limit": 60,
    "client_registration_ttl": 30 * 24 * 3600,
    "enable_writes": frozenset(),
    "write_communities": frozenset(),
    "max_writes": DEFAULT_MAX_WRITES,
    "dry_run_writes": False,
}
WRITE_KEYS = ("enable_writes", "write_communities", "max_writes", "dry_run_writes")


class SecretBytes:
    """Il contenuto di un file segreto: ``repr`` e ``str`` non lo mostrano mai."""

    __slots__ = ("_value",)

    def __init__(self, value: bytes) -> None:
        self._value = value

    def reveal(self) -> bytes:
        """Il valore, da passare solo a chi lo usa (fastmcp, HKDF)."""
        return self._value

    def __repr__(self) -> str:
        return "SecretBytes('***')"

    __str__ = __repr__


@dataclass(frozen=True)
class HttpSettings:
    """Le impostazioni risolte del server di rete; i file segreti non sono ancora letti."""

    profile: str | None
    host: str
    port: int
    public_url: str
    web_client_id: str
    client_secret_file: Path
    server_key_file: Path
    state_dir: Path
    tls_cert_file: Path | None
    tls_key_file: Path | None
    session_idle_timeout: float
    max_sessions: int
    rate_limit: int
    # Durata in secondi della registrazione di un client MCP dall'ultimo token ottenuto.
    client_registration_ttl: int = 30 * 24 * 3600
    enable_writes: frozenset[WriteGroup] = frozenset()
    write_communities: frozenset[int] = frozenset()
    max_writes: int = DEFAULT_MAX_WRITES
    dry_run_writes: bool = False

    @property
    def policy(self) -> WritePolicy:
        """La politica delle scritture (spec 15): gruppi, allowlist, tetto e prova."""
        return WritePolicy(
            groups=self.enable_writes,
            communities=self.write_communities,
            max_writes=self.max_writes,
            dry_run=self.dry_run_writes,
        )


@dataclass(frozen=True)
class HttpSecrets:
    """I segreti del server di rete, letti dai loro file."""

    client_secret: SecretBytes
    server_key: SecretBytes


ALLOWED_KEYS = frozenset(field.name for field in fields(HttpSettings))


def _option_hint(name: str) -> str:
    return f"--{name.replace('_', '-')}, {ENV_PREFIX}{name.upper()} or {name} in [mcp_server]"


def _pick(
    name: str, options: Mapping[str, Any], environ: Mapping[str, str], table: Mapping[str, Any]
) -> Any:
    if options.get(name) is not None:
        return options[name]
    env_value = environ.get(f"{ENV_PREFIX}{name.upper()}", "")
    if env_value.strip():
        return env_value.strip()
    if table.get(name) is not None:
        return table[name]
    if name == "state_dir":
        return default_state_dir()
    if name in REQUIRED:
        msg = f"Missing required setting '{name}' of the network MCP server ({_option_hint(name)})."
        raise ConfigurationError(msg)
    return DEFAULTS[name]


def _number(name: str, value: Any, kind: type[int] | type[float], minimum: float) -> Any:
    """Un numero dell'impostazione ``name``: mai un booleano, intero dove serve, finito."""
    invalid = f"Setting '{name}' must be {'a whole number' if kind is int else 'a number'}."
    if isinstance(value, bool):
        raise ConfigurationError(invalid)
    try:
        number = float(value) if kind is float else _whole(value)
    except (TypeError, ValueError):
        raise ConfigurationError(invalid) from None
    if not math.isfinite(number):
        raise ConfigurationError(invalid)
    too_big = (name == "port" and number > _MAX_PORT) or (
        name == "client_registration_ttl" and number > MAX_CLIENT_REGISTRATION_TTL
    )
    if number < minimum or too_big:
        msg = f"Setting '{name}' is out of range."
        raise ConfigurationError(msg)
    return number


def _whole(value: Any) -> int:
    """Un intero da un intero, da un decimale senza parte frazionaria o da un testo intero."""
    if isinstance(value, float):
        if not value.is_integer():
            raise ValueError(value)
        return int(value)
    return int(value)


def _source(
    name: str, options: Mapping[str, Any], environ: Mapping[str, str], table: Mapping[str, Any]
) -> tuple[str, Any]:
    """Da dove viene un'impostazione delle scritture (``option``, ``env``, ``file``) e il valore.

    Un elenco vuoto passato come opzione vale "non data", come ``None``.
    """
    option = options.get(name)
    if option is not None and option not in ([], ()):
        return "option", option
    env_value = environ.get(f"{ENV_PREFIX}{name.upper()}", "")
    if env_value.strip():
        return "env", env_value.strip()
    if table.get(name) is not None:
        return "file", table[name]
    return "default", DEFAULTS[name]


def _list(name: str, origin: str, value: Any) -> list[Any]:
    """Un elenco: testo con virgole nella variabile, lista TOML nel file, lista nell'opzione."""
    if origin == "env":
        return [value]
    if isinstance(value, list | tuple | frozenset | set):
        return list(value)
    if origin == "option" and isinstance(value, str):
        return [value]
    msg = f"Setting '{name}' must be a list ({_option_hint(name)})."
    raise ConfigurationError(msg)


def _write_settings(
    options: Mapping[str, Any], environ: Mapping[str, str], table: Mapping[str, Any]
) -> dict[str, Any]:
    """Le impostazioni delle scritture a gruppi, con la precedenza delle altre (15-C08)."""
    hint = {name: _option_hint(name) for name in WRITE_KEYS}
    origin, value = _source("enable_writes", options, environ, table)
    groups = _list("enable_writes", origin, value)
    if origin == "file" and not all(isinstance(item, str) for item in groups):
        msg = f"Setting 'enable_writes' must be a list of group names ({hint['enable_writes']})."
        raise ConfigurationError(msg)
    origin, value = _source("write_communities", options, environ, table)
    communities = _list("write_communities", origin, value)
    _, max_writes = _source("max_writes", options, environ, table)
    origin, dry_run = _source("dry_run_writes", options, environ, table)
    if origin == "env":
        if dry_run.lower() not in {"true", "false"}:
            msg = f"Setting 'dry_run_writes' must be true or false ({hint['dry_run_writes']})."
            raise ConfigurationError(msg)
        dry_run = dry_run.lower() == "true"
    elif not isinstance(dry_run, bool):
        msg = f"Setting 'dry_run_writes' must be a boolean ({hint['dry_run_writes']})."
        raise ConfigurationError(msg)
    return {
        "enable_writes": parse_groups(groups, option=hint["enable_writes"]),
        "write_communities": parse_communities(communities, option=hint["write_communities"]),
        "max_writes": parse_max_writes(max_writes, option=hint["max_writes"]),
        "dry_run_writes": dry_run,
    }


def _path(value: Any) -> Path:
    return Path(str(value)).expanduser()


def normalize_public_url(value: str) -> str:
    """L'URL pubblico senza spazi né barra finale; ``https``, o ``http`` solo su loopback."""
    parts = urlsplit(value.strip())
    host = (parts.hostname or "").lower()
    loopback_http = parts.scheme == "http" and host in _LOOPBACK_HOSTS
    if not host or not (parts.scheme == "https" or loopback_http):
        msg = (
            "Setting 'public_url' must be an https URL (plain http is accepted only on "
            "localhost and 127.0.0.1, for testing)."
        )
        raise ConfigurationError(msg)
    return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), "", ""))


def resolve_http_settings(
    options: Mapping[str, Any], environ: Mapping[str, str], table: Mapping[str, Any]
) -> HttpSettings:
    """Risolve le impostazioni con precedenza opzione > variabile > ``[mcp_server]`` > predefinito.

    Args:
        options: Le impostazioni date esplicitamente (``None`` vale "non data").
        environ: L'ambiente del processo (``os.environ``).
        table: La tabella ``[mcp_server]`` di ``config.toml``, così com'è.

    Raises:
        ConfigurationError: chiave sconosciuta, impostazione obbligatoria mancante, valore non
            valido, URL pubblico non ``https`` fuori da loopback, TLS incompleto.
    """
    for source, label in ((table, "in [mcp_server]"), (options, "among the server options")):
        unknown = sorted(set(source) - ALLOWED_KEYS)
        if unknown:
            msg = f"Unknown setting {', '.join(repr(k) for k in unknown)} {label}."
            raise ConfigurationError(msg)

    def pick(name: str) -> Any:
        return _pick(name, options, environ, table)

    profile = pick("profile")
    tls_cert, tls_key = pick("tls_cert_file"), pick("tls_key_file")
    if (tls_cert is None) != (tls_key is None):
        msg = "Settings 'tls_cert_file' and 'tls_key_file' must be given together."
        raise ConfigurationError(msg)
    settings = HttpSettings(
        profile=None if profile is None else str(profile),
        host=str(pick("host")),
        port=_number("port", pick("port"), int, 1),
        public_url=normalize_public_url(str(pick("public_url"))),
        web_client_id=str(pick("web_client_id")).strip(),
        client_secret_file=_path(pick("client_secret_file")),
        server_key_file=_path(pick("server_key_file")),
        state_dir=_path(pick("state_dir")),
        tls_cert_file=None if tls_cert is None else _path(tls_cert),
        tls_key_file=None if tls_key is None else _path(tls_key),
        session_idle_timeout=_number(
            "session_idle_timeout", pick("session_idle_timeout"), float, 1
        ),
        max_sessions=_number("max_sessions", pick("max_sessions"), int, 1),
        rate_limit=_number("rate_limit", pick("rate_limit"), int, 1),
        client_registration_ttl=_number(
            "client_registration_ttl", pick("client_registration_ttl"), int, 1
        ),
        **_write_settings(options, environ, table),
    )
    # Gruppi oltre ``tasks`` senza allowlist: errore che nomina ``--write-communities``.
    _ = settings.policy
    return settings


def _is_posix() -> bool:
    return os.name == "posix" and sys.platform != "win32"


def _warn(message: str) -> None:
    _log.warning("mcp.permissions_not_checked", detail=message)


def load_secret_file(path: Path, name: str, *, warn: Callable[[str], None] = _warn) -> SecretBytes:
    """Legge un file segreto: deve esistere, non essere vuoto e, su POSIX, essere ``0o600``.

    Su Windows il controllo dei permessi non si applica e ``warn`` lo dice.
    """
    if not path.is_file():
        msg = f"The file of setting '{name}' does not exist: {path}."
        raise ConfigurationError(msg)
    if _is_posix():
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & 0o077:
            msg = (
                f"The file of setting '{name}' is readable by other users ({oct(mode)}): {path}. "
                "Restrict it with chmod 600."
            )
            raise ConfigurationError(msg)
    else:
        warn(f"Permissions of {path} ({name}) are not checked on this system.")
    content = _read(path, name)
    if not content.strip():
        msg = f"The file of setting '{name}' is empty: {path}."
        raise ConfigurationError(msg)
    return SecretBytes(content)


def _read(path: Path, name: str) -> bytes:
    """Il contenuto di un file dell'impostazione ``name``; un errore di lettura lo nomina."""
    try:
        return path.read_bytes()
    except OSError as exc:
        msg = (
            f"The file of setting '{name}' cannot be read by this user "
            f"({type(exc).__name__}): {path}."
        )
        raise ConfigurationError(msg) from None


def load_secrets(settings: HttpSettings) -> HttpSecrets:
    """Legge e controlla client secret, chiave del server e chiave TLS.

    Raises:
        ConfigurationError: file mancante, vuoto, illeggibile o con permessi larghi; chiave del
            server più corta di 32 byte; certificato TLS mancante o illeggibile.
    """
    client_secret = load_secret_file(settings.client_secret_file, "client_secret_file")
    server_key = load_secret_file(settings.server_key_file, "server_key_file")
    if len(server_key.reveal()) < MIN_SERVER_KEY_BYTES:
        msg = (
            f"The server key in {settings.server_key_file} is shorter than "
            f"{MIN_SERVER_KEY_BYTES} bytes."
        )
        raise ConfigurationError(msg)
    if settings.tls_cert_file is not None:
        # Il certificato non è segreto: deve solo esserci ed essere leggibile da uvicorn.
        if not settings.tls_cert_file.is_file():
            msg = f"The file of setting 'tls_cert_file' does not exist: {settings.tls_cert_file}."
            raise ConfigurationError(msg)
        _read(settings.tls_cert_file, "tls_cert_file")
    if settings.tls_key_file is not None:
        load_secret_file(settings.tls_key_file, "tls_key_file")
    return HttpSecrets(
        client_secret=SecretBytes(client_secret.reveal().strip()), server_key=server_key
    )


def prepare_state_dir(path: Path) -> None:
    """Crea la cartella dello stato con ``0o700`` se manca; se c'è, su POSIX deve essere privata.

    Raises:
        ConfigurationError: la cartella esiste con permessi più larghi di ``0o700``.
    """
    if not path.exists():
        path.mkdir(parents=True, mode=0o700)
        if _is_posix():
            path.chmod(0o700)
        return
    if not path.is_dir():
        msg = f"The state directory is not a directory: {path}."
        raise ConfigurationError(msg)
    if _is_posix():
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & 0o077:
            msg = (
                f"The state directory is accessible by other users ({oct(mode)}): {path}. "
                "Restrict it with chmod 700."
            )
            raise ConfigurationError(msg)
    else:
        _warn(f"Permissions of the state directory {path} are not checked on this system.")
