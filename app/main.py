from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator
import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.core.config import get_settings
from app.core.logging import setup_logging

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    setup_logging()
    # Pre-load the face engine in a thread pool at startup
    # Errors are logged but do NOT prevent the app from starting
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

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from app.api.detect import router as detect_router
    from app.api.gallery import router as gallery_router
    app.include_router(health_router)
    app.include_router(detect_router)
    app.include_router(gallery_router)

    return app


app = create_app()
