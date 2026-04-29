"""Abstract interface every vector-store connector must satisfy.

This is now an **instance-based** ABC — each :class:`BaseConnector`
instance owns its own embedding model, client handle, and active
collection. The previous classmethod-driven shape is preserved as
:class:`LegacyClassmethodAdapter` so callers that constructed the old
``ChromaConnector`` / ``MilvusConnector`` types directly keep working
while they migrate.

Workflows depend on this interface only. Adding a new backend (Qdrant,
Weaviate, pgvector, …) means subclassing :class:`BaseConnector` and
wiring it into :func:`arcs.data.factory.build_connector`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseConnector(ABC):
    """Minimal vector-store contract used by ARCS workflows.

    All methods are instance methods. Implementations are expected to
    open per-instance handles and not share global state across
    instances; that is what makes multi-tenant / multi-run server use
    safe.
    """

    @abstractmethod
    def vector_search(self, query: str, n_results: int = 3) -> Any:
        """Return ``n_results`` documents most similar to ``query``."""

    @abstractmethod
    def search(self, function_names: list[str]) -> Any:
        """Look up records by function name (used during error recovery)."""

    @abstractmethod
    def set_collection(self, collection: str) -> None:
        """Switch the active collection for subsequent operations."""

    @abstractmethod
    def create_from_config(self, collection_name: str) -> Any:
        """Create the collection from on-disk metadata, if not present."""

    def list_collections(self) -> list[str]:  # pragma: no cover - optional override
        return []

    # ------------------------------------------------------------------
    # Backwards-compatible camel-case aliases. These match the surface
    # of the original ARCsAPP ``BaseConnector`` so existing callers and
    # workflows continue to work without modification.
    # ------------------------------------------------------------------

    def vectorSearch(self, query: str, n_results: int = 3) -> Any:
        return self.vector_search(query, n_results)

    def setCollection(self, collection: str) -> None:
        return self.set_collection(collection)

    def createFromConfig(self, collection_name: str) -> Any:
        return self.create_from_config(collection_name)

    def listCollections(self) -> list[str]:
        return self.list_collections()


class LegacyClassmethodAdapter:
    """Adapt an instance-based connector to the old classmethod surface.

    Use only as a compatibility shim during migration:

    >>> from arcs.data.connectors.chroma import ChromaConnector
    >>> Legacy = LegacyClassmethodAdapter.wrap(ChromaConnector(...))
    >>> Legacy.vectorSearch("query", n_results=3)

    The adapter forwards every call to the wrapped instance, preserving
    the global-singleton behaviour the original code expected.
    """

    _instance: BaseConnector

    @classmethod
    def wrap(cls, instance: BaseConnector) -> type:
        new_cls = type(
            f"{type(instance).__name__}Legacy",
            (cls,),
            {"_instance": instance},
        )
        return new_cls

    @classmethod
    def vectorSearch(cls, query: str, n_results: int = 3) -> Any:
        return cls._instance.vector_search(query, n_results)

    @classmethod
    def setCollection(cls, collection: str) -> None:
        return cls._instance.set_collection(collection)

    @classmethod
    def createFromConfig(cls, collection_name: str) -> Any:
        return cls._instance.create_from_config(collection_name)

    @classmethod
    def search(cls, function_names: list[str]) -> Any:
        return cls._instance.search(function_names)

    @classmethod
    def listCollections(cls) -> list[str]:
        return cls._instance.list_collections()
