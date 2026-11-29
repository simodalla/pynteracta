# SPDX-License-Identifier: Apache-2.0
"""Chiavi del server MCP di rete, derivate dalla chiave del server (spec 14, RNF-014a).

La chiave del server è l'unico materiale da cui si derivano, con HKDF-SHA256 ed etichette
distinte, la chiave di cifratura dell'archivio dello stato, la chiave di firma dei token emessi
ai client e la chiave dell'identificativo opaco delle persone. Non è mai derivata dal client
secret: cambiarlo lascia l'archivio leggibile.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from dataclasses import dataclass, field

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_KEY_BYTES = 32
_OPAQUE_ID_CHARS = 12
_LABEL_STORAGE = b"pynteracta-mcp-storage"
_LABEL_JWT = b"pynteracta-mcp-jwt"
_LABEL_PERSON = b"pynteracta-mcp-person-id"


def _hkdf(server_key: bytes, label: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=_KEY_BYTES, salt=None, info=label).derive(
        server_key
    )


@dataclass(frozen=True)
class ServerKeys:
    """Le tre chiavi derivate; ``repr`` non le mostra."""

    storage_fernet_key: bytes = field(repr=False)
    jwt_signing_key: bytes = field(repr=False)
    person_id_key: bytes = field(repr=False)

    @classmethod
    def derive(cls, server_key: bytes) -> ServerKeys:
        """Deriva le tre chiavi dalla chiave del server (almeno 32 byte, controllati all'avvio)."""
        return cls(
            storage_fernet_key=base64.urlsafe_b64encode(_hkdf(server_key, _LABEL_STORAGE)),
            jwt_signing_key=_hkdf(server_key, _LABEL_JWT),
            person_id_key=_hkdf(server_key, _LABEL_PERSON),
        )

    def opaque_id(self, sub: str) -> str:
        """L'identificativo di una persona nei log: HMAC-SHA256 del ``sub``, troncato.

        Stabile tra riavvii con la stessa chiave, non reversibile senza la chiave.
        """
        digest = hmac.new(self.person_id_key, sub.encode(), hashlib.sha256).hexdigest()
        return digest[:_OPAQUE_ID_CHARS]
