# SPDX-License-Identifier: Apache-2.0
"""Prototipo usa e getta: server MCP su HTTP con login Google per persona.

Non fa parte del pacchetto e non va rilasciato. Serve a rispondere a quattro domande prima
dell'ADR sul server di rete (vedi ``README.md`` in questa cartella):

1. il tenant accetta i token Google emessi da un client OAuth "Web";
2. ``GoogleProvider`` di fastmcp consegna allo strumento il token Google della persona;
3. Claude Code completa il login contro il server;
4. Claude Desktop lo raggiunge.

Gira solo su ``localhost``. Il client secret sta nel portachiavi di sistema, l'id del client in
una variabile d'ambiente, l'indirizzo del tenant nel profilo corrente di pynteracta. I token
(Google, Interacta, quelli emessi dal proxy) restano in memoria e spariscono alla chiusura.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
import threading
from dataclasses import dataclass, field
from typing import Any

import anyio
import structlog

from pynteracta import keychain
from pynteracta.client import InteractaClient
from pynteracta.config import resolve_profile, resolve_profile_name
from pynteracta.exceptions import InteractaError
from pynteracta.logging import setup_default_logging
from pynteracta.mcp_server._fastmcp_env import force_fastmcp_settings

CLIENT_ID_ENV = "PYNTERACTA_PROTO_GOOGLE_CLIENT_ID"
HOST = "127.0.0.1"
DEFAULT_PORT = 8765
# Lo scope minimo che il tenant accetta allo scambio (ADR 0002, verifica del 2026-11-20).
SCOPES = ["openid", "email"]

_log = structlog.get_logger("pynteracta.prototipo_mcp_http")


@dataclass
class UserSession:
    """Il client Interacta di una persona, con il token Google della richiesta in corso."""

    client: InteractaClient | None = None
    google_token: str = ""
    lock: threading.Lock = field(default_factory=threading.Lock)


@dataclass
class Sessions:
    """Una sessione per persona, indicizzata dal ``sub`` di Google."""

    base_url: str
    base_path: str
    api_version: int
    _by_subject: dict[str, UserSession] = field(default_factory=dict)
    _guard: threading.Lock = field(default_factory=threading.Lock)

    def get(self, subject: str) -> UserSession:
        with self._guard:
            return self._by_subject.setdefault(subject, UserSession())

    def call_me(self, subject: str, google_token: str) -> dict[str, Any]:
        """Scambia il token Google con Interacta e legge l'utente corrente.

        Senza profilo il client usa una cache del token in memoria, sua soltanto: il token
        Interacta di una persona non può servire la richiesta di un'altra.
        """
        from pynteracta.mcp_server import results  # noqa: PLC0415

        session = self.get(subject)
        with session.lock:
            session.google_token = google_token
            if session.client is None:
                session.client = InteractaClient(
                    self.base_url,
                    base_path=self.base_path,
                    api_version=self.api_version,
                    google_token_provider=lambda: session.google_token,
                )
            return results.person(session.client.users.me().raw.userData)


def _client_id() -> str:
    client_id = os.environ.get(CLIENT_ID_ENV, "").strip()
    if not client_id:
        sys.exit(f"Variabile d'ambiente {CLIENT_ID_ENV} mancante (id del client OAuth 'Web').")
    return client_id


def store_secret() -> None:
    """Chiede il client secret senza eco e lo salva nel portachiavi di sistema."""
    client_id = _client_id()
    secret = getpass.getpass("Client secret del client OAuth 'Web': ").strip()
    if not secret:
        sys.exit("Nessun segreto inserito.")
    keychain.open_keychain().set(keychain.client_secret_entry(client_id), secret)
    _log.info("prototipo.secret_stored")


def delete_secret() -> None:
    """Toglie dal portachiavi il client secret del prototipo."""
    keychain.open_keychain().delete(keychain.client_secret_entry(_client_id()))
    _log.info("prototipo.secret_deleted")


def build_server(port: int) -> Any:
    """Costruisce il server: provider Google, due strumenti di prova, nessuna rete."""
    force_fastmcp_settings()
    from fastmcp import FastMCP  # noqa: PLC0415
    from fastmcp.server.auth.providers.google import GoogleProvider  # noqa: PLC0415
    from fastmcp.server.dependencies import get_access_token  # noqa: PLC0415
    from key_value.aio.stores.memory import MemoryStore  # noqa: PLC0415

    client_id = _client_id()
    secret = keychain.open_keychain().get(keychain.client_secret_entry(client_id))
    if not secret:
        sys.exit("Client secret assente dal portachiavi: eseguire prima 'store-secret'.")

    profile = resolve_profile(profile_name=resolve_profile_name(None, None))
    sessions = Sessions(
        base_url=str(profile.base_url),
        base_path=profile.base_path,
        api_version=profile.api_version,
    )

    auth = GoogleProvider(
        client_id=client_id,
        client_secret=secret,
        base_url=f"http://localhost:{port}",
        required_scopes=SCOPES,
        # Solo client MCP sulla stessa macchina (Claude Code, ponti locali).
        allowed_client_redirect_uris=["http://localhost:*", "http://127.0.0.1:*"],
        # In memoria: nessun refresh token su disco, si rifà il login a ogni avvio.
        client_storage=MemoryStore(),
    )
    mcp: FastMCP[Any] = FastMCP(
        "interacta-prototipo-http",
        instructions="Throwaway prototype: two probes for the per-user Google identity.",
        auth=auth,
        mask_error_details=True,
    )

    @mcp.tool(description="Probe 2: who Google says the caller is. No Interacta call.")
    async def whoami_google() -> dict[str, Any]:
        token = get_access_token()
        if token is None:
            return {"ok": False, "reason": "no access token in the request"}
        claims = token.claims or {}
        return {
            "ok": True,
            "email": claims.get("email"),
            "email_verified": claims.get("email_verified"),
            "audience_is_web_client": claims.get("aud") == client_id,
            "scopes": sorted(token.scopes),
            # Il token consegnato allo strumento è quello di Google e non il JWT del proxy:
            # lo dice la forma, senza mostrarne il valore.
            "token_looks_like_google": token.token.startswith("ya29."),
        }

    @mcp.tool(description="Probe 1: exchange the caller's Google token with Interacta.")
    async def whoami_interacta() -> dict[str, Any]:
        token = get_access_token()
        if token is None or not token.subject:
            return {"ok": False, "reason": "no access token in the request"}
        subject, google_token = token.subject, token.token
        try:
            user = await anyio.to_thread.run_sync(sessions.call_me, subject, google_token)
        except InteractaError as error:
            # Niente body né messaggio: possono contenere dati del tenant.
            return {
                "ok": False,
                "error": type(error).__name__,
                "status_code": error.status_code,
            }
        return {"ok": True, "user": user, "sessions_in_memory": len(sessions._by_subject)}

    return mcp


def serve(port: int) -> None:
    """Avvia il server su ``localhost``; i log vanno sullo standard error."""
    setup_default_logging(level="INFO")
    server = build_server(port)
    _log.info(
        "prototipo.listening",
        mcp_url=f"http://localhost:{port}/mcp",
        google_redirect_uri=f"http://localhost:{port}/auth/callback",
    )
    server.run(transport="http", host=HOST, port=port, show_banner=False)


def bridge(url: str) -> None:
    """Ponte stdio → HTTP per i client che avviano solo processi locali (Claude Desktop).

    Il client parla stdio con questo processo, che inoltra al server HTTP e fa il login OAuth
    nel browser al primo collegamento. Lo standard output porta solo messaggi MCP. I token
    del ponte restano in memoria: a ogni avvio del client si rifà il login.

    Qui il browser lo apre il ponte, non il server: la regola "il server non apre mai il
    browser" (ADR 0002) riguarda il server stdio di oggi, e l'ADR nuovo dovrà dire se un
    ponte la può derogare.
    """
    setup_default_logging(level="INFO")
    force_fastmcp_settings()
    from fastmcp import Client  # noqa: PLC0415
    from fastmcp.client.auth import OAuth  # noqa: PLC0415
    from fastmcp.server import create_proxy  # noqa: PLC0415

    client = Client(url, auth=OAuth(scopes=SCOPES, client_name="pynteracta prototype bridge"))
    proxy = create_proxy(client, name="interacta-prototipo-ponte")
    _log.info("prototipo.bridge_started", target=url)
    proxy.run(transport="stdio", show_banner=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("store-secret", help="salva il client secret nel portachiavi")
    commands.add_parser("delete-secret", help="toglie il client secret dal portachiavi")
    serve_parser = commands.add_parser("serve", help="avvia il server su localhost")
    serve_parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    bridge_parser = commands.add_parser("bridge", help="ponte stdio verso il server HTTP")
    bridge_parser.add_argument("--url", default=f"http://localhost:{DEFAULT_PORT}/mcp")
    args = parser.parse_args()

    if args.command == "bridge":
        bridge(args.url)
    elif args.command == "store-secret":
        setup_default_logging(level="INFO")
        store_secret()
    elif args.command == "delete-secret":
        setup_default_logging(level="INFO")
        delete_secret()
    else:
        serve(args.port)


if __name__ == "__main__":
    main()
