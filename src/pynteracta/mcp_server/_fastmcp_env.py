# SPDX-License-Identifier: Apache-2.0
"""Impostazioni di fastmcp forzate dal server, prima del primo import di fastmcp.

Il canale stdio è riservato al protocollo e l'avvio non fa richieste di rete (RNF-013,
RF-027a): niente banner, niente controllo degli aggiornamenti, niente telemetria, niente
logging proprio di fastmcp, niente file ``.env`` letto dalla cartella di lavoro. I valori sono
forzati, non predefiniti: una variabile ``FASTMCP_*`` nell'ambiente del client MCP non li cambia.
"""

from __future__ import annotations

import os

FORCED_SETTINGS: dict[str, str] = {
    "FASTMCP_SHOW_SERVER_BANNER": "false",
    "FASTMCP_CHECK_FOR_UPDATES": "off",
    "FASTMCP_TELEMETRY_MODE": "off",
    "FASTMCP_LOG_ENABLED": "false",
    "FASTMCP_ENV_FILE": os.devnull,
}


def force_fastmcp_settings() -> None:
    """Scrive in ``os.environ`` le impostazioni forzate; va chiamata prima di importare fastmcp."""
    os.environ.update(FORCED_SETTINGS)
