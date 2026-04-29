"""Milvus-backed connector. Instance-based; lazy heavy imports.

Install with the ``milvus`` extra (``pip install 'arcs[milvus]'``).
The connector holds its own ``langchain-milvus`` vector store handle
per instance.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from arcs.data.connectors.base import BaseConnector

logger = logging.getLogger(__name__)


class MilvusConnector(BaseConnector):
    """Milvus connector built on top of ``langchain-milvus``."""

    def __init__(
        self,
        host: str = "localhost",
        port: str | int = 19530,
        embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2",
        libraries_dir: str | Path = "./runtime/Libraries",
    ) -> None:
        try:
            from langchain_community.embeddings import SentenceTransformerEmbeddings
        except ImportError as exc:
            raise ImportError(
                "MilvusConnector requires the 'milvus' extra. "
                "Install with: pip install arcs[milvus]"
            ) from exc

        self._host = host
        self._port = str(port)
        self._embedding_model_name = embedding_model
        self._libraries_dir = Path(libraries_dir)
        self._embedding_function = SentenceTransformerEmbeddings(model_name=embedding_model)
        self._vector_store: Any = None
        self._collection_name: str | None = None
        self._file_path: Path | None = None

    def set_collection(self, collection: str) -> None:
        from langchain_milvus.vectorstores import Milvus

        self._collection_name = collection
        self._vector_store = Milvus(
            embedding_function=self._embedding_function,
            collection_name=collection,
            connection_args={"host": self._host, "port": self._port},
        )

    def vector_search(self, query: str, n_results: int = 3) -> list[dict[str, Any]]:
        if self._vector_store is None:
            raise RuntimeError(
                "MilvusConnector has no active collection. Call set_collection(name)."
            )
        results = self._vector_store.similarity_search(query=query, k=n_results)
        return [{"page_content": doc.page_content, "metadata": doc.metadata} for doc in results]

    def search(self, function_names: list[str]) -> list:
        if self._file_path is None or not self._file_path.exists():
            return []
        import pandas as pd

        metadatas = pd.read_json(self._file_path, lines=True)
        return [metadatas.loc[metadatas["function_name"] == fn] for fn in function_names]

    def create_from_config(self, collection_name: str) -> dict[str, str]:
        try:
            from langchain_core.documents import Document
            from langchain_milvus.vectorstores import Milvus

            file_path = self._libraries_dir / collection_name / "metadata.jsonl"
            self._file_path = file_path
            if not file_path.exists():
                logger.warning("metadata.jsonl missing at %s", file_path)
                return {"message": f"metadata.jsonl missing for {collection_name}"}

            import pandas as pd

            df = pd.read_json(file_path, lines=True)
            documents: list[Document] = []
            for rec in df.to_dict(orient="records"):
                try:
                    documents.append(
                        Document(
                            page_content=json.dumps(rec),
                            metadata={"id": str(rec["id"]), "file_path": rec["file_path"]},
                        )
                    )
                except KeyError as exc:
                    logger.debug("Skipping record missing key %s", exc)

            self._vector_store = Milvus.from_documents(
                documents=documents,
                embedding=self._embedding_function,
                collection_name=collection_name,
                connection_args={"host": self._host, "port": self._port},
            )
            self._collection_name = collection_name
            return {"message": f"successfully created {collection_name}"}
        except Exception as exc:
            logger.error("Milvus create_from_config failed: %s", exc)
            return {"message": f"error: {exc}"}
