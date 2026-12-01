from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import chromadb
from chromadb.errors import NotFoundError

from app.config.settings import Settings
from app.core.interfaces import VectorSearchResult, VectorStore
import logging


class ChromaVectorStore(VectorStore):
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._logger = logging.getLogger(__name__)

        # Use the local persistent Chroma store instead of the HTTP server.
        # Prefer the existing backend-level Chroma data directory so we reuse the old persisted data.
        backend_root = Path(__file__).resolve().parents[2]
        storage_path = backend_root / "chroma"
        if not storage_path.exists():
            storage_path = Path(__file__).resolve().parents[3] / "chroma"
        self._client = chromadb.PersistentClient(path=str(storage_path))

        # Old HTTP-based code kept for reference:
        # self._client = chromadb.HttpClient(
        #     host=settings.chroma_host,
        #     port=settings.chroma_port,
        # )

        self._collection = self._client.get_or_create_collection(
            name=settings.chroma_collection,
            metadata={"hnsw:space": "cosine"},
        )

    def debug_info(self) -> dict:
        """Return diagnostics about the Chroma client and configured collection."""
        info: dict = {
            "configured_collection": self._settings.chroma_collection,
            "chroma_host": self._settings.chroma_host,
            "chroma_port": self._settings.chroma_port,
        }
        try:
            info["connected"] = True
            info["collections"] = [c.get("name") for c in self._client.list_collections()]
        except Exception as e:
            info["connected"] = False
            info["collections_error"] = str(e)
            self._logger.exception("Failed to list Chroma collections")

        try:
            info["collection_count"] = self.count()
        except Exception as e:
            info["collection_count_error"] = str(e)
            self._logger.exception("Failed to get collection count")

        try:
            last = self.get_last_ingest_time()
            info["last_ingest_time"] = last
        except Exception as e:
            info["last_ingest_time_error"] = str(e)
            self._logger.exception("Failed to get last ingest time")

        try:
            sample = self._collection.get(limit=1, include=["documents", "metadatas"])
            info["sample"] = sample
        except Exception as e:
            info["sample_error"] = str(e)
            self._logger.exception("Failed to fetch sample document from collection")

        return info

    def add_documents(
        self,
        ids: list[str],
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, Any]],
    ) -> int:
        if not ids:
            return 0
        self._collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        return len(ids)

    def query(
        self,
        query_embedding: list[float],
        top_k: int,
    ) -> list[VectorSearchResult]:
        try:
            if self.count() == 0:
                return []

            result = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, self.count()),
                include=["documents", "metadatas", "distances"],
            )
        except NotFoundError:
            # collection was deleted on the server-side; recreate and return empty
            self._logger.warning("Chroma collection not found during query; recreating collection '%s'", self._settings.chroma_collection)
            self._collection = self._client.get_or_create_collection(
                name=self._settings.chroma_collection,
                metadata={"hnsw:space": "cosine"},
            )
            return []

        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        return [
            VectorSearchResult(
                id=doc_id,
                document=document or "",
                metadata=metadata or {},
                distance=distance,
            )
            for doc_id, document, metadata, distance in zip(
                ids, documents, metadatas, distances, strict=True
            )
        ]

    def clear(self) -> None:
        self._client.delete_collection(name=self._settings.chroma_collection)
        self._collection = self._client.get_or_create_collection(
            name=self._settings.chroma_collection,
            metadata={"hnsw:space": "cosine"},
        )

    def count(self) -> int:
        try:
            return self._collection.count()
        except NotFoundError:
            # collection doesn't exist on server; recreate it and return 0
            self._logger.warning("Chroma collection '%s' not found when counting; recreating.", self._settings.chroma_collection)
            self._collection = self._client.get_or_create_collection(
                name=self._settings.chroma_collection,
                metadata={"hnsw:space": "cosine"},
            )
            return 0

    def get_last_ingest_time(self) -> str | None:
        try:
            if self.count() == 0:
                return None

            result = self._collection.get(
                include=["metadatas"],
                limit=1,
            )
            metadatas = result.get("metadatas") or []
            if not metadatas:
                return None
            return metadatas[0].get("ingested_at")
        except NotFoundError:
            # collection doesn't exist; recreate and return None
            self._logger.warning("Chroma collection '%s' not found when fetching last ingest time; recreating.", self._settings.chroma_collection)
            self._collection = self._client.get_or_create_collection(
                name=self._settings.chroma_collection,
                metadata={"hnsw:space": "cosine"},
            )
            return None

    def ping(self) -> bool:
        try:
            self._client.heartbeat()
            return True
        except Exception:
            return False
