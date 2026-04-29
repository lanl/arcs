"""Tests for the conversational-memory store."""

from __future__ import annotations

from arcs.data.memory.store import InMemoryStore, Interaction, MemoryConnector


def test_in_memory_store_implements_protocol() -> None:
    store: MemoryConnector = InMemoryStore()
    store.add(Interaction(question="hi", solution="bye"))
    assert len(store.all()) == 1


def test_recall_substring_match() -> None:
    store = InMemoryStore()
    store.add(Interaction(question="how do I sort a list?", solution="use sorted()"))
    store.add(Interaction(question="completely unrelated", solution="..."))
    hits = store.recall("sort")
    assert hits and "sort" in hits[0].question


def test_clear_resets_store() -> None:
    store = InMemoryStore()
    store.add(Interaction(question="a", solution="b"))
    store.clear()
    assert list(store.all()) == []
