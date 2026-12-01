# SPDX-License-Identifier: Apache-2.0
"""Server MCP di rete su uvicorn vero, su ``127.0.0.1``: TLS, log di accesso, arresto (spec 14).

Unici test della spec con una porta vera: nessuna rete esterna, porta scelta dal sistema.
"""

from __future__ import annotations

import asyncio
import dataclasses
import datetime
import ipaddress
import logging
import ssl
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from mcp_http_helpers import network_server, write_secret

from pynteracta.mcp_server import http_server

_START_TIMEOUT = 10.0
# Margine del test oltre i 5 secondi dell'arresto (14-C44).
_STOP_TOLERANCE = 2.0


def _self_signed(directory: Path) -> tuple[Path, Path]:
    """Certificato e chiave di prova per ``127.0.0.1``, generati al momento."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")])
    now = datetime.datetime.now(tz=datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    cert_file = directory / "cert.pem"
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file = write_secret(
        directory / "key.pem",
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
    )
    return cert_file, key_file


@contextmanager
def _running(app: Any, settings: Any) -> Iterator[tuple[Any, int]]:
    server = http_server.make_uvicorn_server(app, dataclasses.replace(settings, port=0))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + _START_TIMEOUT
    while not server.started:
        assert time.monotonic() < deadline, "uvicorn did not start"
        time.sleep(0.02)
    port = server.servers[0].sockets[0].getsockname()[1]
    try:
        yield server, port
    finally:
        server.should_exit = True
        thread.join(_START_TIMEOUT)


# criterio: 14-C12
def test_server_answers_over_https_with_certificate_and_key(tmp_path: Path) -> None:
    cert, key = _self_signed(tmp_path)
    net = network_server(tmp_path, tls_cert_file=cert, tls_key_file=key)
    context = ssl.create_default_context(cafile=str(cert))
    with _running(net.app, net.settings) as (_server, port):
        response = httpx.get(f"https://127.0.0.1:{port}/health", verify=context)
    assert response.status_code == 200  # noqa: PLR2004
    assert response.json() == {"status": "ok"}


# criterio: 14-C30
def test_uvicorn_access_log_is_off(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    net = network_server(tmp_path)
    with _running(net.app, net.settings) as (server, port):
        httpx.get(f"http://127.0.0.1:{port}/auth/callback?code=CODICE-FINTO&state=STATO-FINTO")
    assert server.config.access_log is False
    assert not [record for record in caplog.records if record.name == "uvicorn.access"]
    # Il client ``httpx`` del test registra il proprio URL: contano solo i log del server.
    server_records = [
        record.getMessage()
        for record in caplog.records
        if record.name.split(".")[0] in {"uvicorn", "fastmcp", "mcp", "pynteracta"}
    ]
    assert not [message for message in server_records if "CODICE-FINTO" in message]


async def _endless_stream(scope: Any, receive: Any, send: Any) -> None:
    """App ASGI di prova: risponde in streaming senza fine, come uno stream ``GET /mcp``."""
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return
    await send({"type": "http.response.start", "status": 200, "headers": []})
    while True:
        await send({"type": "http.response.body", "body": b".", "more_body": True})
        await asyncio.sleep(0.1)


def _read_forever(url: str, first_chunk: threading.Event) -> None:
    try:
        with httpx.stream("GET", url, timeout=30) as response:
            for _chunk in response.iter_bytes():
                first_chunk.set()
    except httpx.HTTPError:
        pass  # La connessione chiusa dal server all'arresto è l'esito atteso.


# criterio: 14-C44
def test_stop_with_an_open_stream_ends_within_five_seconds(tmp_path: Path) -> None:
    net = network_server(tmp_path)
    settings = dataclasses.replace(net.settings, port=0)
    server = http_server.make_uvicorn_server(_endless_stream, settings)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + _START_TIMEOUT
    while not server.started:
        assert time.monotonic() < deadline, "uvicorn did not start"
        time.sleep(0.02)
    port = server.servers[0].sockets[0].getsockname()[1]
    first_chunk = threading.Event()
    reader = threading.Thread(
        target=_read_forever, args=(f"http://127.0.0.1:{port}/mcp", first_chunk), daemon=True
    )
    reader.start()
    assert first_chunk.wait(_START_TIMEOUT), "the stream did not start"
    stopping = time.monotonic()
    # Lo stesso effetto del segnale di terminazione.
    server.should_exit = True
    thread.join(5 + _STOP_TOLERANCE)
    elapsed = time.monotonic() - stopping
    assert not thread.is_alive(), f"server still running after {elapsed:.1f} s"
    assert elapsed < 5 + _STOP_TOLERANCE
