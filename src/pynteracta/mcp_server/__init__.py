# SPDX-License-Identifier: Apache-2.0
"""Server MCP locale su stdio (ADR 0002, spec 11).

Espone a un client MCP (Claude Desktop, Claude Code…) gli strumenti di lettura di Interacta e,
solo se abilitate, le scritture dei task, con l'identità del profilo.

Serve l'extra ``pynteracta[mcp]``. Importare questo modulo non importa fastmcp e non configura
il logging: lo fa :func:`serve`, quando viene chiamata.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any, Literal

from pynteracta.exceptions import ConfigurationError
from pynteracta.logging import setup_default_logging
from pynteracta.mcp_server._fastmcp_env import force_fastmcp_settings

if TYPE_CHECKING:
    import httpx2
    from fastmcp import FastMCP
    from starlette.types import ASGIApp

    from pynteracta.config import Profile
    from pynteracta.mcp_server.http_settings import HttpSecrets, HttpSettings
    from pynteracta.mcp_server.writes import WritePolicy

__all__ = [
    "bridge",
    "bridge_logout",
    "build_asgi_app",
    "build_http_server",
    "build_server",
    "serve",
]

MISSING_EXTRA_MESSAGE = (
    "The MCP server needs the optional 'mcp' extra. Install it with: pip install 'pynteracta[mcp]'"
)


def _server_module() -> ModuleType:
    """Importa fastmcp con le impostazioni forzate e restituisce il modulo del server.

    Raises:
        ImportError: se fastmcp non è installato; il messaggio nomina ``pynteracta[mcp]``.
    """
    force_fastmcp_settings()
    try:
        import fastmcp  # noqa: F401, PLC0415
    except ImportError as exc:
        raise ImportError(MISSING_EXTRA_MESSAGE) from exc
    from pynteracta.mcp_server import server  # noqa: PLC0415

    return server


def _http_module() -> ModuleType:
    """Come :func:`_server_module`, per il modulo del server di rete."""
    _server_module()
    from pynteracta.mcp_server import http_server  # noqa: PLC0415

    return http_server


def build_http_server(
    settings: HttpSettings,
    profile_name: str,
    profile: Profile,
    secrets: HttpSecrets,
    *,
    google_transport: httpx2.AsyncBaseTransport | None = None,
) -> FastMCP[Any]:
    """Costruisce il server di rete senza avviarlo: nessuna richiesta di rete, nessun logging.

    Lo usano :func:`serve` e i test. ``google_transport`` è interno: sostituisce la rete verso
    Google nei test.

    Raises:
        ImportError: se manca l'extra ``pynteracta[mcp]``.
    """
    server: FastMCP[Any] = _http_module().build_http_server(
        settings, profile_name, profile, secrets, google_transport=google_transport
    )
    return server


def build_asgi_app(server: FastMCP[Any], settings: HttpSettings, secrets: HttpSecrets) -> ASGIApp:
    """L'app ASGI del server di rete, come la serve :func:`serve`."""
    app: ASGIApp = _http_module().build_asgi_app(server, settings, secrets)
    return app


def build_server(  # noqa: PLR0913
    profile_name: str | None = None,
    *,
    enable_task_writes: bool = False,
    config_file: Path | None = None,
    overrides: dict[str, Any] | None = None,
    enable_writes: Iterable[str] | None = None,
    write_communities: Iterable[str | int] | None = None,
    max_writes: int | str | None = None,
    dry_run_writes: bool = False,
) -> FastMCP[Any]:
    """Costruisce il server senza avviarlo: nessuna richiesta di rete, nessun logging.

    Lo usano :func:`serve` e i test. Gli argomenti sono quelli di :func:`serve`.

    Raises:
        ImportError: se manca l'extra ``pynteracta[mcp]``.
        pynteracta.exceptions.ConfigurationError: profilo inesistente, configurazione non
            valida o scritture non valide.
    """
    policy = _write_policy(
        enable_writes, write_communities, max_writes, dry_run_writes, enable_task_writes
    )
    module = _server_module()
    name, profile = module.resolve_server_profile(profile_name, config_file, overrides)
    server: FastMCP[Any] = module.create_server(name, profile, policy=policy)
    return server


def _write_policy(
    enable_writes: Iterable[str] | None,
    write_communities: Iterable[str | int] | None,
    max_writes: int | str | None,
    dry_run_writes: bool,
    enable_task_writes: bool,
) -> WritePolicy:
    """La politica delle scritture su stdio: solo dagli argomenti, mai da variabili o file."""
    from pynteracta.mcp_server.writes import WritePolicy  # noqa: PLC0415

    return WritePolicy.from_arguments(
        enable_writes=enable_writes,
        write_communities=write_communities,
        max_writes=max_writes,
        dry_run_writes=dry_run_writes,
        enable_task_writes=enable_task_writes,
    )


Transport = Literal["stdio", "http"]


def serve(  # noqa: PLR0913
    profile_name: str | None = None,
    *,
    enable_task_writes: bool = False,
    log_level: str | None = None,
    config_file: Path | None = None,
    overrides: dict[str, Any] | None = None,
    transport: Transport = "stdio",
    http: Mapping[str, Any] | None = None,
    enable_writes: Iterable[str] | None = None,
    write_communities: Iterable[str | int] | None = None,
    max_writes: int | str | None = None,
    dry_run_writes: bool = False,
) -> None:
    """Avvia il server MCP e resta in ascolto: su stdio (predefinito) o in rete (HTTP).

    Su stdio lo standard output porta solo messaggi del protocollo: prima di ogni altra cosa la
    funzione porta i log di pynteracta sullo standard error (``setup_default_logging``) e
    zittisce i logger di fastmcp. L'avvio non fa richieste di rete e non apre il browser: la
    prima richiesta parte alla prima chiamata di uno strumento.

    In rete il server agisce con l'identità di chi fa il login tramite il server; dal profilo
    prende solo indirizzo, percorso, versione dell'API e timeout del tenant. Le scritture si
    accendono come su stdio, e in rete anche con ``PYNTERACTA_MCP_*`` e ``[mcp_server]``; il
    tetto è per persona. Tutti i controlli d'avvio avvengono prima di aprire la porta.

    Args:
        profile_name: Profilo di ``config.toml``; ``None`` usa, in rete, ``profile`` delle
            impostazioni di rete e poi il profilo corrente.
        enable_task_writes: Registra anche ``create_task``, ``edit_task`` e ``delete_task``
            equivale a ``tasks`` in ``enable_writes``.
        log_level: Livello dei log su standard error; ``None`` usa quello del profilo.
        config_file: Percorso di ``config.toml``; ``None`` usa quello predefinito.
        overrides: Campi del profilo da sovrascrivere (li usa la CLI per le opzioni globali).
        transport: ``"stdio"`` o ``"http"``.
        http: Le impostazioni del server di rete date esplicitamente (nomi della tabella
            ``[mcp_server]``); le altre arrivano da ``PYNTERACTA_MCP_*``, da ``[mcp_server]`` o
            dai valori predefiniti.
        enable_writes: Gruppi di scritture da accendere (``tasks``, ``comments``, ``posts``,
            ``workflow``), anche separati da virgole. Senza, il server espone solo le letture.
        write_communities: Id delle community in cui le scritture sono permesse; obbligatori
            con ``comments``, ``posts`` e ``workflow``.
        max_writes: Tetto delle scritture di tutti i gruppi accesi, task compresi (ADR 0008),
            per processo su stdio, per persona in rete; ``None`` vale 20.
        dry_run_writes: Le scritture restituiscono il corpo che invierebbero, senza inviarlo.

    Raises:
        ImportError: se manca l'extra ``pynteracta[mcp]``.
        pynteracta.exceptions.ConfigurationError: profilo inesistente, configurazione non
            valida o rifiutata in rete; il server non parte.
    """
    setup_default_logging(level=log_level or "INFO")
    module = _server_module()
    module.quiet_third_party_loggers()
    if transport == "http":
        # Gli argomenti delle scritture sono opzioni come le altre: precedenza su variabili e
        # [mcp_server] (RF-031); ``None`` vale "non data".
        groups = [*(enable_writes or ()), *(["tasks"] if enable_task_writes else [])]
        writes = {
            "enable_writes": groups or None,
            "write_communities": list(write_communities) if write_communities else None,
            "max_writes": max_writes,
            "dry_run_writes": True if dry_run_writes else None,
        }
        _serve_http(
            module,
            profile_name,
            log_level=log_level,
            config_file=config_file,
            overrides=overrides,
            http={**(http or {}), **{k: v for k, v in writes.items() if v is not None}},
        )
        return
    if http:
        msg = "Network server settings require --transport http."
        raise ConfigurationError(msg)
    policy = _write_policy(
        enable_writes, write_communities, max_writes, dry_run_writes, enable_task_writes
    )
    name, profile = module.resolve_server_profile(profile_name, config_file, overrides)
    setup_default_logging(
        level=log_level or profile.log_level,
        audit=profile.audit_log,
        audit_file=profile.audit_log_file,
        audit_max_bytes=profile.audit_log_max_bytes,
        audit_backups=profile.audit_log_backups,
        audit_bodies=profile.audit_log_bodies,
        audit_raw=profile.audit_log_raw,
    )
    server = module.create_server(name, profile, policy=policy)
    server.run(transport="stdio", show_banner=False)


def _serve_http(  # noqa: PLR0913
    module: ModuleType,
    profile_name: str | None,
    *,
    log_level: str | None,
    config_file: Path | None,
    overrides: dict[str, Any] | None,
    http: Mapping[str, Any],
) -> None:
    """Il ramo di rete di :func:`serve`: controlli, logging, costruzione, ascolto."""
    from pynteracta.mcp_server import http_settings  # noqa: PLC0415

    table = module.load_server_config(config_file).mcp_server
    options = {**http, "profile": profile_name} if profile_name is not None else dict(http)
    settings = http_settings.resolve_http_settings(options, os.environ, table)
    name, profile = module.resolve_server_profile(settings.profile, config_file, overrides)
    module.check_network_profile(name, profile)
    secrets = http_settings.load_secrets(settings)
    http_settings.prepare_state_dir(settings.state_dir)
    setup_default_logging(
        level=log_level or profile.log_level,
        audit=profile.audit_log,
        audit_file=profile.audit_log_file,
        audit_max_bytes=profile.audit_log_max_bytes,
        audit_backups=profile.audit_log_backups,
    )
    http_module = _http_module()
    server = http_module.build_http_server(settings, name, profile, secrets)
    # fastmcp, se è stato importato con il suo logging attivo, lo riconfigura costruendo il
    # server: i logger di terze parti si zittiscono di nuovo.
    module.quiet_third_party_loggers()
    http_module.run_http(http_module.build_asgi_app(server, settings, secrets), settings)


def _bridge_module() -> ModuleType:
    """Come :func:`_server_module`, per il modulo del ponte."""
    _server_module()
    from pynteracta.mcp_server import bridge_client  # noqa: PLC0415

    return bridge_client


def bridge(url: str, *, login_timeout: float = 300.0, log_level: str | None = None) -> None:
    """Avvia il ponte stdio verso il server MCP di rete all'indirizzo ``url``.

    Lo standard output porta solo messaggi del protocollo; i log vanno sullo standard error.
    Il portachiavi di sistema è aperto prima di parlare il protocollo. Al primo collegamento il
    ponte apre il browser per il login e aspetta al più ``login_timeout`` secondi; i token
    vanno nel portachiavi, in voci legate all'URL.

    Raises:
        ImportError: se manca l'extra ``pynteracta[mcp]``.
        pynteracta.exceptions.ConfigurationError: portachiavi non disponibile.
    """
    setup_default_logging(level=log_level or "INFO")
    module = _bridge_module()
    _server_module().quiet_third_party_loggers()
    module.run_bridge(url, login_timeout=login_timeout)


def bridge_logout(url: str) -> bool:
    """Elimina dal portachiavi i token del ponte per il server ``url``, senza rete.

    Returns:
        ``True`` se c'era qualcosa da eliminare.

    Raises:
        ImportError: se manca l'extra ``pynteracta[mcp]``.
        pynteracta.exceptions.ConfigurationError: portachiavi non disponibile.
    """
    removed: bool = _bridge_module().logout_bridge(url)
    return removed
