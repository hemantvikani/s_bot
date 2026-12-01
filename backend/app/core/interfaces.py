from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class VectorSearchResult:
    id: str
    document: str
    metadata: dict[str, Any]
    distance: float

    @property
    def similarity(self) -> float:
        return max(0.0, 1.0 - self.distance)


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        raise NotImplementedError


class VectorStore(ABC):
    @abstractmethod
    def add_documents(
        self,
        ids: list[str],
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, Any]],
    ) -> int:
        raise NotImplementedError

    @abstractmethod
    def query(
        self,
        query_embedding: list[float],
        top_k: int,
    ) -> list[VectorSearchResult]:
        raise NotImplementedError

    @abstractmethod
    def clear(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def count(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def get_last_ingest_time(self) -> str | None:
        raise NotImplementedError


class LLMProvider(ABC):
    @abstractmethod
    def enhance_query(
        self,
        user_query: str,
        context_query: str | None = None,
        context_resolution: str | None = None,
    ) -> str:
        raise NotImplementedError

    @abstractmethod
    def generate_clarification_message(self, user_query: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def rephrase_solution(
        self,
        user_query: str,
        matched_query: str,
        resolution: str,
    ) -> str:
        raise NotImplementedError

    @abstractmethod
    def should_suggest_incident(
        self,
        user_query: str,
        answer: str | None = None,
    ) -> bool:
        raise NotImplementedError

    @abstractmethod
    def build_incident_suggestion_message(
        self,
        user_query: str,
        answer: str | None = None,
    ) -> str:
        raise NotImplementedError
