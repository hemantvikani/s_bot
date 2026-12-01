from functools import lru_cache

from app.config.settings import Settings, get_settings
from app.services.chroma_vector_store import ChromaVectorStore
from app.services.embedding_service import OllamaEmbedding
from app.services.llm_service import OpenAILLMService
from app.services.rag_service import RAGService


@lru_cache
def get_embedding_provider() -> OllamaEmbedding:
    return OllamaEmbedding(get_settings())


@lru_cache
def get_vector_store() -> ChromaVectorStore:
    return ChromaVectorStore(get_settings())


@lru_cache
def get_llm_provider() -> OpenAILLMService:
    return OpenAILLMService(get_settings())


@lru_cache
def get_rag_service() -> RAGService:
    settings = get_settings()
    return RAGService(
        settings=settings,
        embedding_provider=get_embedding_provider(),
        vector_store=get_vector_store(),
        llm_provider=get_llm_provider(),
    )


def get_app_settings() -> Settings:
    return get_settings()
