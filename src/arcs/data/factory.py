"""Build the right vector-store connector from runtime settings.

Returns an **instance** (not a class) — this matches the new
:class:`~arcs.data.connectors.BaseConnector` surface.
"""

from __future__ import annotations

from arcs.config import Settings
from arcs.data.connectors.base import BaseConnector


def build_connector(settings: Settings) -> BaseConnector:
    """Configure and return the connector instance chosen by settings."""
    if settings.vector_backend == "milvus":
        from arcs.data.connectors.milvus import MilvusConnector

        return MilvusConnector(
            host=settings.milvus_host,
            port=settings.milvus_port,
            embedding_model=settings.embedding_model,
            libraries_dir=settings.libraries_dir,
        )

    from arcs.data.connectors.chroma import ChromaConnector

    return ChromaConnector(
        chroma_path=settings.chroma_path,
        embedding_model=settings.embedding_model,
        libraries_dir=settings.libraries_dir,
    )
