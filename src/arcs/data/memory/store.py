"""Pluggable conversational-memory store.

The orchestrator can persist (question, solution) pairs across runs and
recall similar prior interactions. This is intentionally minimal — a
``Protocol`` plus an in-memory default. Production deployments are
expected to provide their own backend (SQLite, Postgres, vector index)
that satisfies the protocol.

The original ``InteractionMemory`` stubs in
:mod:`arcs.data.memory.interaction` are now wrapped by
:class:`InMemoryStore` so existing imports keep working but new code
flows through this typed surface.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


@dataclass
class Interaction:
    """A single (question, solution, optional description) record."""

    question: str
    solution: str
    description: str = ""
    tags: list[str] = field(default_factory=list)


@runtime_checkable
class MemoryConnector(Protocol):
    """Storage abstraction for conversational memory."""

    def add(self, interaction: Interaction) -> None: ...
    def recall(self, query: str, k: int = 5) -> list[Interaction]: ...
    def all(self) -> Iterable[Interaction]: ...
    def clear(self) -> None: ...


class InMemoryStore:
    """Thread-safe list-backed store. The default if nothing else is configured.

    ``recall`` does a simple substring + token-overlap ranking — good
    enough for tests and demos, deliberately not vectorised so it has no
    third-party dependencies. Swap in a vector-store-backed
    implementation for real workloads.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: list[Interaction] = []

    def add(self, interaction: Interaction) -> None:
        with self._lock:
            self._items.append(interaction)

    def all(self) -> list[Interaction]:
        with self._lock:
            return list(self._items)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def recall(self, query: str, k: int = 5) -> list[Interaction]:
        if not query:
            return []
        query_tokens = set(query.lower().split())
        with self._lock:
            scored = [
                (self._score(item, query, query_tokens), item) for item in self._items
            ]
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for score, item in scored[:k] if score > 0]

    @staticmethod
    def _score(item: Interaction, query: str, query_tokens: set[str]) -> float:
        haystack = f"{item.question} {item.solution} {item.description}".lower()
        if query.lower() in haystack:
            return 100.0
        item_tokens = set(haystack.split())
        return float(len(query_tokens & item_tokens))


__all__ = ["InMemoryStore", "Interaction", "MemoryConnector"]
