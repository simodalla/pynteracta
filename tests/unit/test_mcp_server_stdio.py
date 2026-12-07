# SPDX-License-Identifier: Apache-2.0
"""Lo standard output del server MCP porta solo il protocollo, su un processo reale (spec 11).

Il server gira come sottoprocesso, lanciato come lo lancia un client MCP; Interacta è un server
HTTP finto su ``127.0.0.1``. Il test parla JSON-RPC a righe sullo standard input e legge lo
standard output grezzo, riga per riga. Sequenza di apertura: ``initialize`` con la revisione
``2025-11-25``, l'ultima che usa la stretta di mano (la ``2026-07-28`` non ha ``initialize``).
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import IO, Any

import pytest
from mcp_helpers import PERSON_EMAIL, SA_KEY, SA_PROFILE, fresh_jwt, identity_payload

_PROTOCOL_REVISION = "2025-11-25"
_TIMEOUT = 30.0
_TOKEN_PATH = "/portal/api/external/v2/core/auth/create-access-token-by-service-account"
_IDENTITY_PATH = "/portal/api/external/v2/core/auth/current-user-data"
_DELETE_TASK_PATH = "/portal/api/external/v2/communication/tasks/manage/delete-task/7001"
_READ_TOOLS = 13


class _FakeInteracta(BaseHTTPRequestHandler):
    """Interacta finta: token del service account e identità corrente."""

    requests: list[str]

    def _reply(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.requests.append(f"POST {self.path}")
        if self.path == _TOKEN_PATH:
            self._reply({"accessToken": fresh_jwt()})
        else:
            self.send_error(404)

    def do_DELETE(self) -> None:
        self.requests.append(f"DELETE {self.path}")
        if self.path == _DELETE_TASK_PATH:
            self._reply({"postId": 501})
        else:
            self.send_error(404)

    def do_GET(self) -> None:
        self.requests.append(f"GET {self.path}")
        if self.path == _IDENTITY_PATH:
            self._reply(identity_payload())
        else:
            self.send_error(404)

    def log_message(self, format: str, *args: Any) -> None:
        """Nessun log su stderr del processo di test."""


@pytest.fixture
def fake_interacta() -> Iterator[tuple[str, list[str]]]:
    """Avvia Interacta finta su loopback; restituisce l'indirizzo e le richieste ricevute."""
    received: list[str] = []
    handler = type("Handler", (_FakeInteracta,), {"requests": received})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", received
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _pump(stream: IO[str], lines: queue.Queue[str | None]) -> None:
    for line in stream:
        lines.put(line)
    lines.put(None)


class _Server:
    """Il sottoprocesso del server e un client JSON-RPC minimo a righe."""

    def __init__(self, command: list[str], env: dict[str, str]) -> None:
        self.process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
        )
        assert self.process.stdin is not None
        assert self.process.stdout is not None
        assert self.process.stderr is not None
        self.stdout_lines: list[str] = []
        self.stderr_lines: list[str] = []
        self._out: queue.Queue[str | None] = queue.Queue()
        self._err: queue.Queue[str | None] = queue.Queue()
        for stream, lines in ((self.process.stdout, self._out), (self.process.stderr, self._err)):
            threading.Thread(target=_pump, args=(stream, lines), daemon=True).start()

    def send(self, message: dict[str, Any]) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def response(self, request_id: int) -> dict[str, Any]:
        """Legge lo standard output fino alla risposta con l'id indicato."""
        while True:
            try:
                line = self._out.get(timeout=_TIMEOUT)
            except queue.Empty:
                pytest.fail(f"no response to request {request_id}: {self.stderr_text()[-2000:]}")
            if line is None:
                pytest.fail(f"server closed stdout early: {self.stderr_text()[-2000:]}")
            self.stdout_lines.append(line)
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue  # la riga resta in stdout_lines: il test la rifiuta alla fine
            if isinstance(message, dict) and message.get("id") == request_id:
                return message

    def stderr_text(self) -> str:
        while True:
            try:
                line = self._err.get_nowait()
            except queue.Empty:
                break
            if line is not None:
                self.stderr_lines.append(line)
        return "".join(self.stderr_lines)

    def close(self) -> int:
        """Chiude lo standard input e aspetta l'uscita; raccoglie ciò che resta sui due canali."""
        assert self.process.stdin is not None
        self.process.stdin.close()
        code = self.process.wait(timeout=_TIMEOUT)
        for lines, collected in ((self._out, self.stdout_lines), (self._err, self.stderr_lines)):
            while (line := lines.get(timeout=_TIMEOUT)) is not None:
                collected.append(line)
        return code

    def kill(self) -> None:
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=_TIMEOUT)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream is not None and not stream.closed:
                stream.close()


def _serve_command(
    tmp_path: Path, base_url: str, log_level: str, *options: str, serve: tuple[str, ...] = ()
) -> tuple[list[str], dict[str, str]]:
    """Comando e ambiente di ``pynteracta mcp serve`` su un profilo service account."""
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        f'current_profile = "{SA_PROFILE}"\n\n[profiles.{SA_PROFILE}]\n'
        f'base_url = "{base_url}"\n'
        f'service_account_key = "{SA_KEY.as_posix()}"\n'
        'token_cache = "memory"\n',
        encoding="utf-8",
    )
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("PYNTERACTA_", "FASTMCP_")) and "proxy" not in key.lower()
    }
    env["NO_PROXY"] = "127.0.0.1"
    command = [
        sys.executable,
        "-c",
        "from pynteracta.cli import app; app()",
        "--config-file",
        str(config_file),
        "--log-level",
        log_level,
        *options,
        "mcp",
        "serve",
        *serve,
    ]
    return command, env


def _only_protocol(server: _Server, at_least: int) -> None:
    """Ogni riga dello standard output è un messaggio JSON-RPC."""
    lines = [line for line in server.stdout_lines if line.strip()]
    assert len(lines) >= at_least
    for line in lines:
        message = json.loads(line)
        assert isinstance(message, dict), line
        assert message.get("jsonrpc") == "2.0", line


# criterio: 11-C03
def test_stdout_carries_only_the_protocol(
    tmp_path: Path, fake_interacta: tuple[str, list[str]]
) -> None:
    base_url, received = fake_interacta
    command, env = _serve_command(tmp_path, base_url, "DEBUG", "--audit-log")
    server = _Server(command, env)
    try:
        initialized = server.response(_send_initialize(server))
        server.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        server.send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        listed = server.response(2)
        # Avvio ed elenco degli strumenti: ancora nessuna richiesta verso Interacta (11-C04).
        assert received == []
        server.send(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "get_current_identity", "arguments": {}},
            }
        )
        called = server.response(3)
        exit_code = server.close()
    finally:
        server.kill()

    assert exit_code == 0
    assert initialized["result"]["serverInfo"]["name"] == "interacta"
    assert len(listed["result"]["tools"]) == _READ_TOOLS
    assert called["result"]["isError"] is False
    assert called["result"]["structuredContent"]["user"]["email"] == PERSON_EMAIL
    assert received == [f"POST {_TOKEN_PATH}", f"GET {_IDENTITY_PATH}"]

    _only_protocol(server, 3)  # le tre risposte

    # Log, audit e avvisi sono sullo standard error.
    stderr = server.stderr_text()
    assert "http.request" in stderr
    assert "audit" in stderr
    assert "mcp.identity_warning" in stderr
    assert PERSON_EMAIL not in stderr


# criterio: 18-C14
def test_write_trace_goes_to_stderr(tmp_path: Path, fake_interacta: tuple[str, list[str]]) -> None:
    base_url, received = fake_interacta
    command, env = _serve_command(
        tmp_path, base_url, "INFO", serve=("--enable-writes", "tasks", "--max-writes", "1")
    )
    server = _Server(command, env)
    try:
        server.response(_send_initialize(server))
        server.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        answers = []
        for request_id in (2, 3):
            server.send(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "method": "tools/call",
                    "params": {"name": "delete_task", "arguments": {"task_id": 7001}},
                }
            )
            answers.append(server.response(request_id))
        exit_code = server.close()
    finally:
        server.kill()

    assert exit_code == 0
    assert [answer["result"]["isError"] for answer in answers] == [False, True]
    assert received.count(f"DELETE {_DELETE_TASK_PATH}") == 1
    _only_protocol(server, 3)
    assert "mcp.write" not in "".join(server.stdout_lines)

    traced = [line for line in server.stderr_text().splitlines() if "mcp.write" in line]
    assert len(traced) == 2  # noqa: PLR2004  la scrittura riuscita e il rifiuto del tetto
    assert "delete_task" in traced[0]
    assert "ok" in traced[0]
    assert "7001" in traced[0]
    assert "write_limit_reached" in traced[1]


def _send_initialize(server: _Server) -> int:
    server.send(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": _PROTOCOL_REVISION,
                "capabilities": {},
                "clientInfo": {"name": "pynteracta-test", "version": "0"},
            },
        }
    )
    return 1
