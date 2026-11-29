# SPDX-License-Identifier: Apache-2.0
"""Server MCP locale su stdio (ADR 0002, spec 11).

Espone a un client MCP (Claude Desktop, Claude Code…) gli strumenti di lettura di Interacta e,
solo se abilitate, le scritture dei task, con l'identità del profilo.

Serve l'extra ``pynteracta[mcp]``. Importare questo modulo non importa fastmcp e non configura
il logging: lo fa :func:`serve`, quando viene chiamata.
"""

from __future__ import annotations

from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any

from pynteracta.logging import setup_default_logging
from pynteracta.mcp_server._fastmcp_env import force_fastmcp_settings

if TYPE_CHECKING:
    import httpx2
    from fastmcp import FastMCP
    from starlette.types import ASGIApp

    from pynteracta.config import Profile
    from pynteracta.mcp_server.http_settings import HttpSecrets, HttpSettings

__all__ = ["build_asgi_app", "build_http_server", "build_server", "serve"]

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


def build_server(
    profile_name: str | None = None,
    *,
    enable_task_writes: bool = False,
    config_file: Path | None = None,
    overrides: dict[str, Any] | None = None,
) -> FastMCP[Any]:
    """Costruisce il server senza avviarlo: nessuna richiesta di rete, nessun logging.

    Lo usano :func:`serve` e i test. Gli argomenti sono quelli di :func:`serve`.

    Raises:
        ImportError: se manca l'extra ``pynteracta[mcp]``.
        pynteracta.exceptions.ConfigurationError: profilo inesistente o configurazione non
            valida.
    """
    module = _server_module()
    name, profile = module.resolve_server_profile(profile_name, config_file, overrides)
    server: FastMCP[Any] = module.create_server(
        name, profile, enable_task_writes=enable_task_writes
    )
    return server


def serve(
    profile_name: str | None = None,
    *,
    enable_task_writes: bool = False,
    log_level: str | None = None,
    config_file: Path | None = None,
    overrides: dict[str, Any] | None = None,
) -> None:
    """Avvia il server MCP sullo standard input/output e resta in ascolto finché il client chiude.

    Lo standard output porta solo messaggi del protocollo: prima di ogni altra cosa la funzione
    porta i log di pynteracta sullo standard error (``setup_default_logging``) e zittisce i
    logger di fastmcp. L'avvio non fa richieste di rete e non apre il browser: la prima
    richiesta parte alla prima chiamata di uno strumento.

    Args:
        profile_name: Profilo di ``config.toml``; ``None`` usa il profilo corrente.
        enable_task_writes: Registra anche ``create_task``, ``edit_task`` e ``delete_task``.
            Senza, il server espone solo le letture.
        log_level: Livello dei log su standard error; ``None`` usa quello del profilo.
        config_file: Percorso di ``config.toml``; ``None`` usa quello predefinito.
        overrides: Campi del profilo da sovrascrivere (li usa la CLI per le opzioni globali).

    Raises:
        ImportError: se manca l'extra ``pynteracta[mcp]``.
        pynteracta.exceptions.ConfigurationError: profilo inesistente o configurazione non
            valida; il protocollo non parte.
    """
    setup_default_logging(level=log_level or "INFO")
    module = _server_module()
    module.quiet_third_party_loggers()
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
    server = module.create_server(name, profile, enable_task_writes=enable_task_writes)
    server.run(transport="stdio", show_banner=False)
