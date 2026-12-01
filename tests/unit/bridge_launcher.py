# SPDX-License-Identifier: Apache-2.0
"""Lanciatore del ponte come sottoprocesso, per i test (spec 14, 14-C34).

Uso: ``python bridge_launcher.py URL CARTELLA``. Il portachiavi è il file JSON di prova in
``CARTELLA`` (scritto da un login precedente), il browser non si può aprire, la cache utente sta
in ``CARTELLA``. Poi avvia ``pynteracta.mcp_server.bridge(URL)`` come lo avvia la CLI.
"""

from __future__ import annotations

import sys
import webbrowser
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))


def main() -> None:
    import platformdirs  # noqa: PLC0415
    from bridge_child import _file_keychain  # noqa: PLC0415

    from pynteracta import keychain, mcp_server  # noqa: PLC0415

    url, workdir = sys.argv[1], Path(sys.argv[2])

    def no_browser(*_args: Any, **_kwargs: Any) -> bool:
        print("TEST: the bridge tried to open the browser", file=sys.stderr)
        raise SystemExit(3)

    webbrowser.open = no_browser  # type: ignore[assignment]
    keychain.open_keychain = lambda: _file_keychain(workdir / "keychain.json")  # type: ignore[assignment]
    platformdirs.user_cache_dir = lambda *_a, **_k: str(workdir / "cache")  # type: ignore[assignment]
    mcp_server.bridge(url, log_level="DEBUG")


if __name__ == "__main__":
    main()
