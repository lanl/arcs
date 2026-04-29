"""ChromaDB-backed implementation of :class:`~arcs.data.connectors.BaseConnector`.

Now instance-based: each :class:`ChromaConnector` owns its own client
handle, embedding model, and active collection. Multiple instances can
coexist in the same process safely, which is essential for multi-tenant
/ multi-run server deployments.

Heavy deps (``chromadb``, ``sentence-transformers``, ``pandas``) are
imported lazily so the package core stays installable without the
``chroma`` extra.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from arcs.data.connectors.base import BaseConnector

logger = logging.getLogger(__name__)


class ChromaConnector(BaseConnector):
    """Embedded ChromaDB connector."""

    def __init__(
        self,
        chroma_path: str | Path = "./runtime/chroma_db",
        embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2",
        libraries_dir: str | Path = "./runtime/Libraries",
    ) -> None:
        try:
            import chromadb
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ImportError(
                "ChromaConnector requires the 'chroma' extra. "
                "Install with: pip install arcs[chroma]"
            ) from exc

        Path(chroma_path).mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(chroma_path))
        self._embedding_model_name = embedding_model
        self._embedding_model = SentenceTransformer(embedding_model)
        self._libraries_dir = Path(libraries_dir)
        self._collection: Any = None
        self._collection_name: str | None = None
        self._file_path: Path | None = None

    # -- BaseConnector overrides -----------------------------------------

    def set_collection(self, collection: str) -> None:
        self._collection_name = collection
        self._collection = self._client.get_collection(collection)

    def list_collections(self) -> list[str]:
        try:
            return [col.name for col in self._client.list_collections()]
        except Exception as exc:
            logger.error("Failed to list collections: %s", exc)
            return []

    def vector_search(self, query: str, n_results: int = 3) -> dict[str, Any]:
        if self._collection is None:
            raise RuntimeError(
                "ChromaConnector has no active collection. Call set_collection(name)."
            )
        embeddings = self._embedding_model.encode([query])
        return self._collection.query(query_embeddings=embeddings, n_results=n_results)

    def search(self, function_names: list[str]) -> list:
        if self._file_path is None or not self._file_path.exists():
            return []
        import pandas as pd

        metadatas = pd.read_json(self._file_path, lines=True)
        return [metadatas.loc[metadatas["function_name"] == fn] for fn in function_names]

    def create_from_config(self, collection_name: str) -> dict[str, str]:
        try:
            file_path = self._libraries_dir / collection_name / "metadata.jsonl"
            self._file_path = file_path

            existing = {col.name for col in self._client.list_collections()}
            if collection_name in existing:
                self._collection = self._client.get_collection(collection_name)
                self._collection_name = collection_name
                return {"message": f"Collection {collection_name!r} already existed"}

            self._collection = self._client.create_collection(name=collection_name)
            self._collection_name = collection_name

            if not file_path.exists():
                logger.warning(
                    "metadata.jsonl missing at %s; created empty collection.", file_path
                )
                return {"message": f"Created empty collection {collection_name!r}"}

            import pandas as pd

            df = pd.read_json(file_path, lines=True)
            documents: list[str] = []
            metadatas: list[dict[str, Any]] = []
            ids: list[str] = []
            for rec in df.to_dict(orient="records"):
                try:
                    ids.append(str(rec["id"]))
                    metadatas.append({"file_path": rec["file_path"]})
                    documents.append(json.dumps(rec))
                except KeyError as exc:
                    logger.debug("Skipping record missing key %s", exc)

            embeddings = self._embedding_model.encode(documents)
            self._collection.add(
                documents=documents,
                metadatas=metadatas,
                ids=ids,
                embeddings=[e.tolist() for e in embeddings],
            )
            return {"message": f"Created collection {collection_name!r} with {len(ids)} docs"}
        except Exception as exc:
            logger.error("create_from_config failed: %s", exc)
            return {"message": f"error: {exc}"}

    # ------------------------------------------------------------------
    # Read-only properties for callers that want the underlying handles.
    # ------------------------------------------------------------------

    @property
    def collection_name(self) -> str | None:
        return self._collection_name

    @property
    def file_path(self) -> Path | None:
        return self._file_path
