from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator
import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.health import router as health_router
from app.core.config import get_settings
from app.core.limiter import limiter
from app.core.logging import setup_logging

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    setup_logging()
    from app.services.face_engine import FaceEngine
    from app.core.logging import get_logger
    log = get_logger(__name__)

    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, FaceEngine.get)
    except Exception as exc:
        log.warning("face_engine_preload_failed", error=str(exc))

    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Face Search Investigation API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from app.api.auth import router as auth_router
    from app.api.detect import router as detect_router
    from app.api.gallery import router as gallery_router
    from app.api.ingest import router as ingest_router
    from app.api.search import router as search_router
    from app.api.cases import router as cases_router
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(detect_router)
    app.include_router(gallery_router)
    app.include_router(ingest_router)
    app.include_router(search_router)
    app.include_router(cases_router)

    return app


app = create_app()
