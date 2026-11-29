# SPDX-License-Identifier: Apache-2.0
"""Processo figlio dei test del ponte (spec 14): un ponte che chiama uno strumento.

Gira in un processo separato (``multiprocessing`` con ``spawn``). Il portachiavi è un file JSON
del test, condiviso tra i figli: solo nei test, perché il ponte vero rifiuta i backend su file.
Il "browser" conta le aperture in un file e fa il login sul server vero su ``127.0.0.1``.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any


def _file_keychain(path: Path) -> Any:
    from pynteracta.keychain import Keychain  # noqa: PLC0415

    class _FileBackend:
        def _read(self) -> dict[str, str]:
            return json.loads(path.read_text()) if path.exists() else {}

        def get_password(self, _service: str, name: str) -> str | None:
            return self._read().get(name)

        def set_password(self, _service: str, name: str, value: str) -> None:
            data = self._read()
            data[name] = value
            path.write_text(json.dumps(data))

        def delete_password(self, _service: str, name: str) -> None:
            data = self._read()
            data.pop(name, None)
            path.write_text(json.dumps(data))

    return Keychain(_FileBackend())


def run_child(url: str, workdir: str, person_key: str) -> None:
    """Il corpo del processo figlio; scrive l'esito in ``workdir/result-<pid>.json``."""
    import os  # noqa: PLC0415
    import webbrowser  # noqa: PLC0415

    import httpx2  # noqa: PLC0415
    import platformdirs  # noqa: PLC0415

    sys.path.insert(0, str(Path(__file__).parent))
    from mcp_http_helpers import PEOPLE, HeadlessBrowser  # noqa: PLC0415

    from pynteracta.mcp_server import _server_module  # noqa: PLC0415

    base = Path(workdir)
    _server_module()
    from fastmcp import Client  # noqa: PLC0415

    from pynteracta.mcp_server.bridge_client import (  # noqa: PLC0415
        KeychainTokenStore,
        bridge_entry,
        build_bridge_proxy,
    )

    platformdirs.user_cache_dir = lambda *_a, **_k: str(base / "cache")  # type: ignore[assignment]
    person = next(p for p in PEOPLE if p.key == person_key)
    origin = url.rsplit("/mcp", 1)[0]

    async def main() -> dict[str, Any]:
        async with httpx2.AsyncClient(base_url=origin) as http:
            browser = HeadlessBrowser(http, person)

            def counting_open(target: str, *args: Any, **kwargs: Any) -> bool:
                with (base / "browser.log").open("a") as log:
                    log.write(f"{os.getpid()}\n")
                return browser(target, *args, **kwargs)

            webbrowser.open = counting_open  # type: ignore[assignment]
            store = KeychainTokenStore(_file_keychain(base / "keychain.json"), bridge_entry(url))
            proxy = build_bridge_proxy(url, store, login_timeout=30)
            async with Client(proxy, mode="legacy") as client:
                result = await client.call_tool("get_current_identity", {})
            return {"user": result.structured_content["user"]["id"]}

    outcome = asyncio.run(main())
    (base / f"result-{os.getpid()}.json").write_text(json.dumps(outcome))
