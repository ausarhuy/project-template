import logging
from contextlib import asynccontextmanager

import sentry_sdk
from fastapi import FastAPI
from fastapi.routing import APIRoute
from starlette.middleware.cors import CORSMiddleware

from app.api.main import api_router
from app.core.config import settings
from app.core.db import get_db_session, init_db

logger = logging.getLogger(__name__)


def custom_generate_unique_id(route: APIRoute) -> str:
    return f"{route.tags[0]}-{route.name}"


if settings.SENTRY_DSN and settings.ENVIRONMENT != "local":
    sentry_sdk.init(dsn=str(settings.SENTRY_DSN), enable_tracing=True)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing database...")
    try:
        import time
        from pathlib import Path

        from alembic import command
        from alembic.config import Config
        from sqlalchemy.exc import OperationalError

        # Let's run migrations with retry
        backend_dir = Path(__file__).resolve().parent.parent
        cfg = Config(str(backend_dir / "alembic.ini"))
        cfg.set_main_option("script_location", str(backend_dir / "app/alembic"))
        cfg.set_main_option(
            "sqlalchemy.url", str(settings.SQLALCHEMY_DATABASE_URI).replace("%", "%%")
        )

        max_attempts = 15
        delay_seconds = 2.0
        last_exc = None
        for attempt in range(1, max_attempts + 1):
            try:
                command.upgrade(cfg, "head")
                logger.info("Database migrations applied successfully")
                break
            except OperationalError as exc:
                last_exc = exc
                logger.warning(
                    "Database not ready (attempt %d/%d): %s", attempt, max_attempts, exc
                )
                time.sleep(delay_seconds)
        else:
            raise RuntimeError(
                f"Could not connect to the database after {max_attempts} attempts: {last_exc}"
            )

        # Seed initial data
        async with get_db_session() as session:
            await init_db(session)
            logger.info("Initial database seed completed")
    except Exception as exc:
        logger.error(f"Error during app startup: {exc}", exc_info=True)
        raise exc

    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    generate_unique_id_function=custom_generate_unique_id,
    lifespan=lifespan,
)

# Set all CORS enabled origins
if settings.all_cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.all_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(api_router, prefix=settings.API_V1_STR)
