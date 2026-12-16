# SPDX-License-Identifier: Apache-2.0
"""Validazione e conversione dei campi custom e di screen del server MCP (spec 15).

I valori arrivano dal modello nella forma d'ingresso degli strumenti e vanno a Interacta nella
forma di scrittura (tabella "Validazione dei campi" della spec 15):

- ``DELTA_AREA``: Markdown → delta ``{"ops": [...]}`` (formato ``1``);
- ``DATETIME``: ISO 8601 con offset → epoch in millisecondi;
- ``LINK``: URL ``http``/``https`` → ``{"url": ...}``, oppure oggetto ``{"url", "label"}``;
- ``DATE``: ``AAAA-MM-GG`` com'è (mai l'epoch, che Interacta legge in UTC);
- riferimenti (voci, post, persone): id interi.

In lettura :func:`to_input_value` fa il cammino inverso, così un valore letto si rimanda tale e
quale. Ogni problema è un :class:`ArgumentError` che nomina il campo (id ed etichetta) e il
motivo, mai il valore. Questo modulo non fa richieste di rete.

Un campo che la definizione dei post dichiara ``readonly`` si legge ma non si scrive: Interacta
rifiuterebbe l'intera richiesta (spec 23). Gli screen del workflow non lo considerano.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

from pynteracta._post_patch import readonly_fields
from pynteracta.mcp_server.delta import delta_to_markdown, markdown_to_delta
from pynteracta.mcp_server.errors import ArgumentError
from pynteracta.models.facade.communities import FieldType, PostDefinition

# Valori di ``metadata.generic_entity_list_config_id`` e tipo di entità che indicano.
_ENTITY_KINDS = {
    "communication.catalog": "catalog",
    "communication.post": "post",
    "core.user": "user",
}
_INTEGER_TYPES = {FieldType.INT, FieldType.BIGINT}
_TEXT_TYPES = {FieldType.STRING, FieldType.TEXT_AREA}
_ENUM_TYPES = {FieldType.ENUM, FieldType.HIERARCHICAL_ENUM}
# I tipi che il server sa scrivere; gli altri (``FEEDBACK`` o sconosciuti) sono rifiutati.
_WRITABLE = {
    *_INTEGER_TYPES,
    *_TEXT_TYPES,
    *_ENUM_TYPES,
    FieldType.DECIMAL,
    FieldType.DATE,
    FieldType.DATETIME,
    FieldType.DELTA_AREA,
    FieldType.FLAG,
    FieldType.LINK,
    FieldType.ENUM_LIST,
    FieldType.GENERIC_ENTITY_LIST,
}
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_MILLISECOND = timedelta(milliseconds=1)

CatalogCheck = Callable[[int, int], bool]
"""Dice se una voce (secondo argomento) è nel catalogo (primo argomento)."""


def _flag(metadata: Mapping[str, Any], key: str) -> bool:
    """Un flag dei metadati, che Interacta scrive come stringa ``"true"``/``"false"``."""
    value = metadata.get(key)
    # ``bool()``: ``value`` viene da un ``Mapping[str, Any]`` e il confronto resterebbe ``Any``.
    return bool(value is True or (isinstance(value, str) and value.strip().lower() == "true"))


def _int_or_none(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class FieldSpec:
    """Ciò che serve a validare e mostrare un campo custom o di screen."""

    id: int
    label: str | None
    type_raw: int | None
    required: bool
    enum_ids: frozenset[int] = frozenset()
    entity_kind: str | None = None
    catalog_id: int | None = None
    notifies: bool = False
    creates_comment: bool = False
    readonly: bool = False  # solo dalla definizione dei post, mai dagli screen

    @property
    def type(self) -> FieldType | None:
        """Il tipo, se è uno di quelli noti."""
        try:
            return FieldType(self.type_raw) if self.type_raw is not None else None
        except ValueError:
            return None

    @property
    def type_name(self) -> str | None:
        """Il nome del tipo (``DATETIME``), o il numero se il tipo non è noto."""
        kind = self.type
        if kind is not None:
            return kind.name
        return str(self.type_raw) if self.type_raw is not None else None

    @property
    def name(self) -> str:
        """Il campo come compare nei messaggi: ``field <id> (<etichetta>)``."""
        return f"field {self.id} ({self.label})" if self.label else f"field {self.id}"

    @classmethod
    def from_metadata(cls, data: Mapping[str, Any]) -> FieldSpec:
        """Da un campo di ``fieldDefinitions`` (definizione dei post) o di
        ``screen.fieldMetadatas`` (screen del workflow): le chiavi sono le stesse."""
        metadata: Mapping[str, Any] = data.get("metadata") or {}
        kind = _ENTITY_KINDS.get(str(metadata.get("generic_entity_list_config_id") or ""))
        enum_ids = {
            item_id
            for item in data.get("enumValues") or []
            if isinstance(item, Mapping) and (item_id := _int_or_none(item.get("id"))) is not None
        }
        type_raw = _int_or_none(data.get("type"))
        return cls(
            id=int(data["id"]),
            label=data.get("label"),
            type_raw=type_raw,
            required=bool(data.get("required")),
            enum_ids=frozenset(enum_ids),
            entity_kind=kind if type_raw == FieldType.GENERIC_ENTITY_LIST else None,
            catalog_id=_int_or_none(metadata.get("catalog_id")) if kind == "catalog" else None,
            notifies=kind == "user" and _flag(metadata, "sends_notifications"),
            creates_comment=type_raw == FieldType.DELTA_AREA
            and _flag(metadata, "generate_post_comment"),
        )

    def describe(self) -> dict[str, Any]:
        """Il campo come lo vede il modello, senza il valore."""
        return {
            "id": self.id,
            "label": self.label,
            "type": self.type_name,
            "required": self.required,
            "catalog_id": self.catalog_id,
            "notifies": self.notifies,
            "creates_comment": self.creates_comment,
        }


def specs_from_items(items: Iterable[Any]) -> dict[int, FieldSpec]:
    """I campi di un elenco di definizioni o di metadati di screen, per id."""
    specs = [FieldSpec.from_metadata(item) for item in items if isinstance(item, Mapping)]
    return {spec.id: spec for spec in specs}


def specs_from_definition(definition: PostDefinition) -> dict[int, FieldSpec]:
    """I campi custom della definizione dei post di una community, con il loro ``readonly``."""
    readonly = readonly_fields(definition)
    specs = specs_from_items(
        field.raw.model_dump(mode="json") for field in definition.field_definitions
    )
    return {
        field_id: replace(spec, readonly=field_id in readonly) for field_id, spec in specs.items()
    }


def specs_from_screen(screen: Mapping[str, Any] | None) -> dict[int, FieldSpec]:
    """I campi di uno screen del workflow (``screen.fieldMetadatas``)."""
    return specs_from_items((screen or {}).get("fieldMetadatas") or [])


# --- validazione -----------------------------------------------------------------------------


def _fail(spec: FieldSpec, reason: str) -> ArgumentError:
    return ArgumentError(f"{spec.name}: {reason}")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _int_list(spec: FieldSpec, value: Any) -> list[int]:
    if not isinstance(value, list) or not all(_is_int(item) for item in value):
        raise _fail(spec, "expected a list of integer ids")
    return list(value)


def _url(spec: FieldSpec, value: Any) -> str:
    if not isinstance(value, str):
        raise _fail(spec, "expected an http or https URL")
    text: str = value.strip()
    parts = urlsplit(text)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise _fail(spec, "expected an http or https URL")
    return text


def _link(spec: FieldSpec, value: Any) -> dict[str, Any]:
    if isinstance(value, Mapping):
        if set(value) - {"url", "label"}:
            raise _fail(spec, "a link object has only `url` and `label`")
        label = value.get("label")
        if label is not None and not isinstance(label, str):
            raise _fail(spec, "the link label must be a string")
        link: dict[str, Any] = {"url": _url(spec, value.get("url"))}
        if label is not None:
            link["label"] = label
        return link
    return {"url": _url(spec, value)}


def _date(spec: FieldSpec, value: Any) -> str:
    if not isinstance(value, str) or not _DATE_RE.fullmatch(value):
        raise _fail(spec, "expected a date as YYYY-MM-DD")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise _fail(spec, "expected an existing date as YYYY-MM-DD") from None
    return value


def _datetime(spec: FieldSpec, value: Any) -> int:
    reason = "expected an ISO 8601 date-time with a time zone offset"
    if not isinstance(value, str):
        raise _fail(spec, reason)
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        raise _fail(spec, reason) from None
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise _fail(spec, reason)
    return (moment - _EPOCH) // _MILLISECOND


def _enum(spec: FieldSpec, value: Any) -> int:
    if not _is_int(value):
        raise _fail(spec, "expected the integer id of an entry")
    if value not in spec.enum_ids:
        raise _fail(spec, "the entry is not one of the field's values")
    return int(value)


def _entities(spec: FieldSpec, value: Any, catalog_check: CatalogCheck | None) -> list[int]:
    ids = _int_list(spec, value)
    if spec.entity_kind == "catalog" and spec.catalog_id is not None and catalog_check:
        for entry_id in ids:
            if not catalog_check(spec.catalog_id, entry_id):
                raise _fail(spec, f"entry {entry_id} is not in catalog {spec.catalog_id}")
    return ids


def _convert(  # noqa: PLR0911, PLR0912
    spec: FieldSpec, value: Any, catalog_check: CatalogCheck | None
) -> Any:
    """Il valore nella forma di scrittura, o ``ArgumentError``."""
    kind = spec.type
    if kind not in _WRITABLE:
        raise _fail(spec, "this field cannot be written by this server")
    if value is None:
        return None
    if kind in _INTEGER_TYPES:
        if not _is_int(value):
            raise _fail(spec, "expected an integer")
        return value
    if kind is FieldType.DECIMAL:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise _fail(spec, "expected a number")
        return value
    if kind in _TEXT_TYPES:
        if not isinstance(value, str):
            raise _fail(spec, "expected a string")
        return value
    if kind is FieldType.DELTA_AREA:
        if not isinstance(value, str):
            raise _fail(spec, "expected Markdown text")
        return markdown_to_delta(value)
    if kind is FieldType.FLAG:
        if not isinstance(value, bool):
            raise _fail(spec, "expected true or false")
        return value
    if kind is FieldType.DATE:
        return _date(spec, value)
    if kind is FieldType.DATETIME:
        return _datetime(spec, value)
    if kind is FieldType.LINK:
        return _link(spec, value)
    if kind in _ENUM_TYPES:
        return _enum(spec, value)
    if kind is FieldType.ENUM_LIST:
        return [_enum(spec, item) for item in _int_list(spec, value)]
    return _entities(spec, value, catalog_check)


def _field_id(key: Any) -> int | None:
    """La chiave di ``custom_fields`` come id intero; ``"123"`` vale ``123`` (JSON)."""
    if _is_int(key):
        return int(key)
    if isinstance(key, str) and key.strip().isascii() and key.strip().isdecimal():
        return int(key.strip())
    return None


def _empty(value: Any) -> bool:
    return value is None or value in ("", [])


def require_fields(specs: Mapping[int, FieldSpec], values: Mapping[int, Any]) -> None:
    """Rifiuta un campo obbligatorio vuoto o assente nei valori che verrebbero inviati.

    Un obbligatorio ``readonly`` non blocca: chi scrive non potrebbe riempirlo.
    """
    for spec in specs.values():
        if spec.required and not spec.readonly and _empty(values.get(spec.id)):
            raise _fail(spec, "the field is required")


def validate_values(
    specs: Mapping[int, FieldSpec],
    values: Mapping[Any, Any],
    *,
    check_required: bool,
    catalog_check: CatalogCheck | None = None,
) -> dict[int, Any]:
    """I valori dati dal modello nella forma di scrittura, per id del campo.

    ``check_required`` controlla gli obbligatori sui soli valori dati (creazione non in bozza);
    per una modifica il chiamante li controlla con :func:`require_fields` sul risultato unito.

    Raises:
        ArgumentError: campo sconosciuto o di sola lettura, tipo sbagliato o non scrivibile,
            voce inesistente, obbligatorio mancante. Il messaggio nomina il campo e il
            motivo, mai il valore.
    """
    converted: dict[int, Any] = {}
    for key, value in values.items():
        field_id = _field_id(key)
        spec = specs.get(field_id) if field_id is not None else None
        if spec is None:
            msg = f"field {key}: unknown field"
            raise ArgumentError(msg)
        if spec.readonly:
            raise _fail(spec, "the field is read-only")
        converted[spec.id] = _convert(spec, value, catalog_check)
    if check_required:
        require_fields(specs, converted)
    return converted


# --- lettura ---------------------------------------------------------------------------------


def _local_iso(value: Any) -> Any:
    """L'epoch in millisecondi come ISO 8601 con l'offset locale; i millesimi restano."""
    if not _is_int(value) and not isinstance(value, float):
        return value
    moment = (_EPOCH + timedelta(milliseconds=value)).astimezone()
    timespec = "milliseconds" if moment.microsecond else "seconds"
    return moment.isoformat(timespec=timespec)


def _reference_id(value: Any) -> Any:
    if isinstance(value, Mapping):
        return value.get("id")
    return value


def _delta_input(value: Any) -> tuple[str, bool]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return value, False
    return delta_to_markdown(value)


def read_input_value(spec: FieldSpec, value: Any) -> tuple[Any, bool]:  # noqa: PLR0911
    """Il valore letto nella forma d'ingresso, e se la conversione ha perso formattazione."""
    if value is None:
        return None, False
    kind = spec.type
    if kind is FieldType.DELTA_AREA:
        return _delta_input(value)
    if kind is FieldType.DATETIME:
        return _local_iso(value), False
    if kind is FieldType.LINK and isinstance(value, Mapping):
        label = value.get("label")
        return (value.get("url") if not label else {"url": value.get("url"), "label": label}), False
    if kind in _ENUM_TYPES:
        return _reference_id(value), False
    if kind in {FieldType.ENUM_LIST, FieldType.GENERIC_ENTITY_LIST} and isinstance(value, list):
        return [_reference_id(item) for item in value], False
    return value, False


def to_input_value(spec: FieldSpec, value: Any) -> Any:
    """Il valore letto da Interacta nella forma d'ingresso degli strumenti."""
    return read_input_value(spec, value)[0]


# --- cache dei cataloghi ----------------------------------------------------------------------

CATALOG_TTL_SECONDS = 300.0


class CatalogCache:
    """Le voci dei cataloghi dei ``GENERIC_ENTITY_LIST`` di catalogo, per sessione e catalogo.

    La chiave di sessione separa le persone in rete: ognuna vede solo le voci lette con i propri
    permessi. Le voci valgono ``ttl`` secondi; una voce mancante fa rileggere il catalogo una
    volta, prima di rifiutarla.
    """

    def __init__(
        self, ttl: float = CATALOG_TTL_SECONDS, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._ttl = ttl
        self._clock = clock
        self._entries: dict[tuple[str, int], tuple[frozenset[int], float]] = {}
        self._lock = threading.Lock()

    def _load(
        self, key: tuple[str, int], load: Callable[[int], Iterable[int]], now: float
    ) -> frozenset[int]:
        ids = frozenset(load(key[1]))
        with self._lock:
            self._entries[key] = (ids, now)
        return ids

    def contains(
        self,
        session_key: str,
        catalog_id: int,
        entry_id: int,
        load: Callable[[int], Iterable[int]],
    ) -> bool:
        """Dice se ``entry_id`` è una voce del catalogo; ``load`` legge tutte le sue voci."""
        key = (session_key, catalog_id)
        now = self._clock()
        with self._lock:
            self._entries = {
                item: cached
                for item, cached in self._entries.items()
                if now - cached[1] <= self._ttl
            }
            cached = self._entries.get(key)
        if cached is None:
            return entry_id in self._load(key, load, now)
        if entry_id in cached[0]:
            return True
        return entry_id in self._load(key, load, now)

    def checker(self, session_key: str, load: Callable[[int], Iterable[int]]) -> CatalogCheck:
        """La funzione di controllo delle voci per una sessione, da dare a
        :func:`validate_values`."""
        return lambda catalog_id, entry_id: self.contains(session_key, catalog_id, entry_id, load)
