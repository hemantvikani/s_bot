from fastapi import APIRouter, Depends

from app.core.dependencies import get_embedding_provider, get_vector_store
from app.models.schemas import HealthResponse
from app.services.chroma_vector_store import ChromaVectorStore
from app.services.embedding_service import OllamaEmbedding
from fastapi import HTTPException
import logging

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    embedding_provider: OllamaEmbedding = Depends(get_embedding_provider),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
) -> HealthResponse:
    return HealthResponse(
        status="ok",
        embedding_model_ready=embedding_provider.is_ready,
        chroma_connected=vector_store.ping(),
        document_count=vector_store.count(),
    )


@router.get("/chroma_debug")
def chroma_debug(
    vector_store: ChromaVectorStore = Depends(get_vector_store),
):
    """Return detailed diagnostics about the configured Chroma collection."""
    logger = logging.getLogger(__name__)
    try:
        info = vector_store.debug_info()
        return info
    except Exception as e:
        logger.exception("Failed to gather Chroma debug info")
        raise HTTPException(status_code=500, detail=str(e))
