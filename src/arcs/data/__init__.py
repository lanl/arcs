"""Vector-store connectors and codebase metadata generation.

Only the typed contracts (``BaseConnector``, ``LegacyClassmethodAdapter``,
``MemoryConnector``, ``InMemoryStore``, ``Interaction``) and the connector
factory are imported eagerly. The metadata generator and the
``DataDistributor`` pull in ``tqdm`` / ``stdlib_list`` (and concrete
connectors pull in ``chromadb`` / ``sentence_transformers``), all of
which live behind extras — so they are loaded on first attribute access.

This is what lets ``import arcs`` and even ``from arcs.data import
BaseConnector`` succeed on the bare-bones core install.
"""

from arcs.data.connectors.base import BaseConnector, LegacyClassmethodAdapter
from arcs.data.factory import build_connector
from arcs.data.memory.store import InMemoryStore, Interaction, MemoryConnector


def __getattr__(name: str):
    if name == "ChromaConnector":
        from arcs.data.connectors.chroma import ChromaConnector

        return ChromaConnector
    if name == "MilvusConnector":
        from arcs.data.connectors.milvus import MilvusConnector

        return MilvusConnector
    if name == "DataDistributor":
        from arcs.data.distributor import DataDistributor

        return DataDistributor
    if name == "CodeMetadataGenerator":
        from arcs.data.memory.world import CodeMetadataGenerator

        return CodeMetadataGenerator
    raise AttributeError(f"module 'arcs.data' has no attribute {name!r}")


__all__ = [
    "BaseConnector",
    "ChromaConnector",
    "CodeMetadataGenerator",
    "DataDistributor",
    "InMemoryStore",
    "Interaction",
    "LegacyClassmethodAdapter",
    "MemoryConnector",
    "MilvusConnector",
    "build_connector",
]
