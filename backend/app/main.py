from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import agent_observability, bmc_proxy, chat, health, ingest
from app.api.routes import insights
from app.config.settings import get_settings
from app.core.database import create_tables, seed_branch_users
from app.core.dependencies import get_embedding_provider, get_llm_provider, get_vector_store

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    logger.info(
        "Embedding model: %s; chat model: %s",
        settings.embedding_model_name,
        settings.llm_model,
    )
    get_embedding_provider()
    get_llm_provider()
    get_vector_store()
    create_tables()
    seed_branch_users()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(chat.router)
    app.include_router(ingest.router)
    app.include_router(health.router)
    app.include_router(insights.router)
    app.include_router(agent_observability.router)
    app.include_router(bmc_proxy.router)
    from app.api.routes import auth

    app.include_router(auth.router)

    return app


app = create_app()
