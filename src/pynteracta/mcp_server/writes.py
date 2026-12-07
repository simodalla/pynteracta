# SPDX-License-Identifier: Apache-2.0
"""Politica delle scritture a gruppi e contatore del tetto del server MCP (spec 15, spec 18).

La politica è decisa all'avvio (riga di comando su stdio, impostazioni in rete) ed è immutabile:
gruppi accesi, allowlist di community, tetto di scritture e modalità di prova. Il contatore
conta le scritture di tutti i gruppi, task compresi (ADR 0008), per chiave: ``"local"`` su
stdio, che dura quanto il processo; il ``sub`` Google della persona in rete, azzerato dopo
``idle_timeout`` secondi senza chiamate di quella persona.

Il modulo non importa fastmcp.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum

from pynteracta.exceptions import ConfigurationError

DEFAULT_MAX_WRITES = 20
LOCAL_KEY = "local"

GROUPS_OPTION = "--enable-writes"
COMMUNITIES_OPTION = "--write-communities"
MAX_WRITES_OPTION = "--max-writes"


class WriteGroup(StrEnum):
    """Gruppi di scritture, nell'ordine fisso in cui si elencano."""

    TASKS = "tasks"
    COMMENTS = "comments"
    POSTS = "posts"
    WORKFLOW = "workflow"

    @property
    def needs_allowlist(self) -> bool:
        """Se il gruppo si accende solo con un'allowlist di community (non i soli task)."""
        return self is not WriteGroup.TASKS


def _items(values: Iterable[object]) -> list[object]:
    """Gli elementi di elenchi ripetuti e separati da virgole, senza spazi né vuoti."""
    items: list[object] = []
    for value in values:
        if isinstance(value, str):
            items.extend(part.strip() for part in value.split(",") if part.strip())
        else:
            items.append(value)
    return items


def parse_groups(values: Iterable[str], *, option: str = GROUPS_OPTION) -> frozenset[WriteGroup]:
    """I gruppi da elenchi con virgole, anche ripetuti; un nome sconosciuto è un errore."""
    groups: set[WriteGroup] = set()
    for item in _items(values):
        try:
            groups.add(WriteGroup(str(item).lower()))
        except ValueError:
            known = ", ".join(group.value for group in WriteGroup)
            msg = f"Unknown write group '{item}' in {option}: use one or more of {known}."
            raise ConfigurationError(msg) from None
    return frozenset(groups)


def _positive_int(value: object) -> int | None:
    """``value`` come intero ≥ 1, o ``None`` se non lo è (mai da un booleano o un decimale)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and value.strip().isascii() and value.strip().isdecimal():
        number = int(value.strip())
    else:
        return None
    return number if number >= 1 else None


def parse_communities(
    values: Iterable[object], *, option: str = COMMUNITIES_OPTION
) -> frozenset[int]:
    """Gli id di community da elenchi con virgole, anche ripetuti; solo interi positivi."""
    communities: set[int] = set()
    for item in _items(values):
        number = _positive_int(item)
        if number is None:
            msg = f"Invalid community id '{item}' in {option}: use positive whole numbers."
            raise ConfigurationError(msg)
        communities.add(number)
    return frozenset(communities)


def parse_max_writes(value: object, *, option: str = MAX_WRITES_OPTION) -> int:
    """Il tetto di scritture: un intero ≥ 1."""
    number = _positive_int(value)
    if number is None:
        msg = f"Invalid value '{value}' for {option}: use a whole number of at least 1."
        raise ConfigurationError(msg)
    return number


@dataclass(frozen=True)
class WritePolicy:
    """Le scritture accese all'avvio. Controllata alla costruzione."""

    groups: frozenset[WriteGroup] = frozenset()
    communities: frozenset[int] = frozenset()
    max_writes: int = DEFAULT_MAX_WRITES
    dry_run: bool = False

    def __post_init__(self) -> None:
        parse_max_writes(self.max_writes)
        needing = [group.value for group in self.ordered_groups if group.needs_allowlist]
        if needing and not self.communities:
            msg = (
                f"The write groups {', '.join(needing)} need an allowlist of communities: "
                f"add {COMMUNITIES_OPTION}."
            )
            raise ConfigurationError(msg)

    @classmethod
    def from_values(
        cls,
        *,
        groups: Iterable[str] = (),
        communities: Iterable[object] = (),
        max_writes: object = DEFAULT_MAX_WRITES,
        dry_run: bool = False,
    ) -> WritePolicy:
        """La politica da valori grezzi (opzioni, variabili, chiavi del file)."""
        return cls(
            groups=parse_groups(groups),
            communities=parse_communities(communities),
            max_writes=parse_max_writes(max_writes),
            dry_run=dry_run,
        )

    @classmethod
    def from_arguments(
        cls,
        *,
        enable_writes: Iterable[str] | None = None,
        write_communities: Iterable[object] | None = None,
        max_writes: object | None = None,
        dry_run_writes: bool = False,
        enable_task_writes: bool = False,
    ) -> WritePolicy:
        """La politica dagli argomenti di ``serve()`` e ``build_server()`` (stdio).

        ``enable_task_writes`` equivale a ``tasks`` tra i gruppi; ``None`` vale il predefinito.
        """
        groups = [*(enable_writes or ()), *(["tasks"] if enable_task_writes else [])]
        return cls.from_values(
            groups=groups,
            communities=write_communities or (),
            max_writes=DEFAULT_MAX_WRITES if max_writes is None else max_writes,
            dry_run=dry_run_writes,
        )

    @property
    def ordered_groups(self) -> tuple[WriteGroup, ...]:
        return tuple(group for group in WriteGroup if group in self.groups)

    @property
    def budgeted(self) -> bool:
        """Se il tetto ha effetto: con qualunque gruppo acceso, task compresi (ADR 0008)."""
        return bool(self.groups)

    def enabled(self, group: WriteGroup) -> bool:
        return group in self.groups


class WriteBudget:
    """Scritture fatte per chiave, con azzeramento dopo ``idle_timeout`` senza attività.

    Con ``idle_timeout=None`` (stdio) nessuna voce scade. ``clock`` è iniettabile per i test.
    """

    def __init__(
        self,
        max_writes: int,
        *,
        idle_timeout: float | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_writes < 1:
            msg = "max_writes must be at least 1"
            raise ValueError(msg)
        self.max_writes = max_writes
        self.idle_timeout = idle_timeout
        self._clock = clock
        self._lock = threading.Lock()
        self._entries: dict[str, tuple[int, float]] = {}  # chiave → (scritture, ultima attività)

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)

    def _purge(self, now: float) -> None:
        if self.idle_timeout is None:
            return
        expired = [
            key for key, (_, last) in self._entries.items() if now - last > self.idle_timeout
        ]
        for key in expired:
            del self._entries[key]

    def remaining(self, key: str) -> int:
        """Scritture ancora permesse a ``key``."""
        with self._lock:
            self._purge(self._clock())
            used = self._entries.get(key, (0, 0.0))[0]
            return max(self.max_writes - used, 0)

    def touch(self, key: str) -> None:
        """Segna un'attività di ``key``: rimanda l'azzeramento, non crea voci nuove."""
        with self._lock:
            now = self._clock()
            self._purge(now)
            if key in self._entries:
                self._entries[key] = (self._entries[key][0], now)

    def consume(self, key: str) -> bool:
        """Conta una scrittura di ``key`` se c'è posto; anche un rifiuto è attività."""
        with self._lock:
            now = self._clock()
            self._purge(now)
            used = self._entries.get(key, (0, now))[0]
            if used >= self.max_writes:
                self._entries[key] = (used, now)
                return False
            self._entries[key] = (used + 1, now)
            return True
