import shutil
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile

from app.config.settings import Settings
from app.core.dependencies import get_app_settings, get_rag_service, get_vector_store
from app.models.schemas import IngestResponse, IngestStatusResponse
from app.services.chroma_vector_store import ChromaVectorStore
from app.services.rag_service import RAGService

router = APIRouter(prefix="/api/ingest", tags=["ingest"])
logger = logging.getLogger(__name__)


@router.post("/upload", response_model=IngestResponse)
async def upload_csv(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_app_settings),
    rag_service: RAGService = Depends(get_rag_service),
) -> IngestResponse:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        return IngestResponse(
            success=False,
            message="Please upload a CSV file.",
            documents_ingested=0,
        )

    csv_path = settings.resolved_csv_path
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    with csv_path.open("wb") as destination:
        shutil.copyfileobj(file.file, destination)

    loader = rag_service.get_csv_loader()
    try:
        count = loader.load_from_path(csv_path, clear_existing=True)
    except Exception:
        logger.exception("CSV upload ingestion failed for %s.", csv_path)
        raise
    logger.info("CSV upload ingestion succeeded: stored=%d, path=%s", count, csv_path)

    return IngestResponse(
        success=True,
        message=f"Ingested {count} records from uploaded CSV.",
        documents_ingested=count,
    )


@router.post("/rebuild", response_model=IngestResponse)
def rebuild_from_configured_path(
    settings: Settings = Depends(get_app_settings),
    rag_service: RAGService = Depends(get_rag_service),
) -> IngestResponse:
    csv_path = settings.resolved_csv_path
    loader = rag_service.get_csv_loader()
    try:
        count = loader.load_from_path(csv_path, clear_existing=True)
    except FileNotFoundError:
        return IngestResponse(
            success=False,
            message=f"CSV file not found at {csv_path}.",
            documents_ingested=0,
        )
    except ValueError as exc:
        return IngestResponse(
            success=False,
            message=str(exc),
            documents_ingested=0,
        )
    except Exception:
        logger.exception("Configured CSV ingestion failed for %s.", csv_path)
        raise

    logger.info("Configured CSV ingestion succeeded: stored=%d, path=%s", count, csv_path)
    return IngestResponse(
        success=True,
        message=f"Rebuilt vector database with {count} records.",
        documents_ingested=count,
    )


@router.get("/status", response_model=IngestStatusResponse)
def ingest_status(
    settings: Settings = Depends(get_app_settings),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
) -> IngestStatusResponse:
    return IngestStatusResponse(
        collection_name=settings.chroma_collection,
        document_count=vector_store.count(),
        last_ingest_time=vector_store.get_last_ingest_time(),
        csv_path=str(settings.resolved_csv_path),
    )
