"""RAILSETU FastAPI Application."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.logging import setup_logging
from app.core.config import settings
from app.core.ratelimit import RateLimitMiddleware, SecurityHeadersMiddleware
from app.models import init_db
from app.api import health, auth, users, favorites, railway
from app.api import provider, tracking, map as map_api, prediction, crowd
from app.api import community, operations, digital_twin, assistant
from app.api import journeys_notifications as jn_api
from app.api import pnr
from app.api import knowledge


def _cors_origins() -> list[str]:
    """Return allowed CORS origins. Uses env list or sensible defaults."""
    raw = settings.CORS_ORIGINS.strip()
    if raw:
        return [o.strip() for o in raw.split(",") if o.strip()]
    # Development defaults
    return ["http://localhost:3000", "http://127.0.0.1:3000"]

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: refuse an unsafe production configuration before serving traffic.
    from app.core.config import validate_production_settings

    validate_production_settings()
    await init_db()
    yield
    # Shutdown
    from app.models import close_db
    from app.services.ai.providers import close_http_client

    await close_http_client()
    await close_db()


app = FastAPI(
    title=settings.APP_NAME,
    description="RAILSETU — Connecting Journeys. Predicting Tomorrow.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API version prefix
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, limit=settings.RATE_LIMIT_PER_MINUTE)

app.include_router(health.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(favorites.router, prefix="/api/v1")
app.include_router(railway.router, prefix="/api/v1")
# Phase 4-8 routers
app.include_router(provider.router, prefix="/api/v1")
app.include_router(tracking.router, prefix="/api/v1")
app.include_router(map_api.router, prefix="/api/v1")
app.include_router(prediction.router, prefix="/api/v1")
app.include_router(crowd.router, prefix="/api/v1")
# Phase 9-12 routers
app.include_router(community.router, prefix="/api/v1")
app.include_router(operations.router, prefix="/api/v1")
app.include_router(digital_twin.router, prefix="/api/v1")
app.include_router(assistant.router, prefix="/api/v1")
# Phase 13 router
app.include_router(jn_api.router, prefix="/api/v1")
# PNR enquiry (needs a provider)
app.include_router(pnr.router, prefix="/api/v1")
# Dataset knowledge layer (read-only reference, unverified)
app.include_router(knowledge.router, prefix="/api/v1")


@app.get("/", tags=["root"])
async def root():
    return {
        "name": settings.APP_NAME,
        "tagline": "Connecting Journeys. Predicting Tomorrow.",
        "version": "1.0.0",
        "docs": "/docs",
    }
