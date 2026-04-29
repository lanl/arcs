"""Pluggable vector-store connectors.

Both connectors are imported lazily so the data subpackage stays
importable without the ``chroma`` / ``milvus`` extras installed.
"""

from arcs.data.connectors.base import BaseConnector, LegacyClassmethodAdapter


def __getattr__(name: str):
    if name == "ChromaConnector":
        from arcs.data.connectors.chroma import ChromaConnector

        return ChromaConnector
    if name == "MilvusConnector":
        from arcs.data.connectors.milvus import MilvusConnector

        return MilvusConnector
    raise AttributeError(name)


__all__ = ["BaseConnector", "ChromaConnector", "LegacyClassmethodAdapter", "MilvusConnector"]
