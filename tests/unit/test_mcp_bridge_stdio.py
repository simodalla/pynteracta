# SPDX-License-Identifier: Apache-2.0
"""Lo standard output del ponte porta solo il protocollo, su un processo reale (spec 14).

Il server di rete gira su uvicorn su ``127.0.0.1`` in questo processo; un primo ponte (processo
figlio) fa il login e salva i token nel portachiavi di prova su file; poi il ponte viene avviato
come lo avvia un client MCP e il test gli parla JSON-RPC a righe.
"""

from __future__ import annotations

import json
import multiprocessing
import os
import socket
import sys
import threading
import time
from pathlib import Path

import respx
from bridge_child import run_child
from mcp_http_helpers import USER_IDS, FakeInteracta, network_server
from test_mcp_server_stdio import _send_initialize, _Server

from pynteracta.mcp_server import http_server

_LAUNCHER = Path(__file__).with_name("bridge_launcher.py")
_READ_TOOLS = 12


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


# criterio: 14-C34
@respx.mock
def test_bridge_stdout_carries_only_the_protocol(tmp_path: Path) -> None:
    FakeInteracta().install()
    respx.route(host="127.0.0.1").pass_through()
    port = _free_port()
    public_url = f"http://127.0.0.1:{port}"
    net = network_server(tmp_path / "server", public_url=public_url, port=port)
    server = http_server.make_uvicorn_server(net.app, net.settings)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert time.monotonic() < deadline, "uvicorn did not start"
        time.sleep(0.02)
    workdir = tmp_path / "ponte"
    workdir.mkdir()
    url = f"{public_url}/mcp"
    try:
        login = multiprocessing.get_context("spawn").Process(
            target=run_child, args=(url, str(workdir), "A")
        )
        login.start()
        login.join(60)
        assert login.exitcode == 0
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("PYNTERACTA_", "FASTMCP_")) and "proxy" not in key.lower()
        }
        env["NO_PROXY"] = "127.0.0.1"
        bridge = _Server([sys.executable, str(_LAUNCHER), url, str(workdir)], env)
        try:
            bridge.response(_send_initialize(bridge))
            bridge.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            bridge.send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            listed = bridge.response(2)
            bridge.send(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "get_current_identity", "arguments": {}},
                }
            )
            called = bridge.response(3)
            assert bridge.close() == 0
        finally:
            bridge.kill()
    finally:
        server.should_exit = True
        thread.join(10)
    for line in bridge.stdout_lines:
        message = json.loads(line)
        assert message["jsonrpc"] == "2.0"
    assert len(listed["result"]["tools"]) == _READ_TOOLS
    assert called["result"]["structuredContent"]["user"]["id"] == USER_IDS["A"]
    stderr = "".join(bridge.stderr_lines)
    assert "mcp.bridge_started" in stderr
    assert "tried to open the browser" not in stderr
