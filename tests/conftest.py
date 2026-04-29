"""Shared pytest fixtures.

The tests deliberately avoid hitting any real LLM or vector store. The
fixtures below provide in-memory stand-ins that satisfy the interfaces
used by the unit under test.
"""

from __future__ import annotations

from typing import Any

import pytest

from arcs.data.connectors.base import BaseConnector


class FakeLLM:
    """Deterministic LLM used in unit tests.

    Satisfies :class:`~arcs.llm.LLMClient`. Set :attr:`responses` to a
    list to script specific replies; once the list is exhausted the
    fake echoes the prompt prefix.
    """

    def __init__(self, responses: list[str] | None = None) -> None:
        self.responses = list(responses or [])
        self.calls: list[Any] = []

    def invoke(self, prompt: Any, *_, **__) -> str:
        self.calls.append(prompt)
        if self.responses:
            return self.responses.pop(0)
        text = prompt if isinstance(prompt, str) else str(prompt)
        return f"echo: {text[:80]}"


class FakeConnector(BaseConnector):
    """Instance-based vector store stand-in. Returns canned documents."""

    def __init__(self, documents: list[str] | None = None) -> None:
        self._documents = list(documents or [])
        self.last_query: str | None = None
        self.last_n: int = 0
        self._collection: str | None = None

    def vector_search(self, query: str, n_results: int = 3) -> dict:
        self.last_query = query
        self.last_n = n_results
        return {
            "documents": [self._documents[:n_results]],
            "ids": [["1", "2", "3"][:n_results]],
        }

    def search(self, function_names: list[str]) -> list:
        return []

    def set_collection(self, collection: str) -> None:
        self._collection = collection

    def create_from_config(self, collection_name: str) -> dict:
        self._collection = collection_name
        return {"message": "ok"}

    def list_collections(self) -> list[str]:
        return ["test-collection"]


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def fake_connector() -> FakeConnector:
    return FakeConnector(documents=['{"id": 1, "function_name": "foo"}'])
