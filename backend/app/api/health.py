"""Health check and system info endpoints."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import get_db
from app.schemas import HealthResponse, ProviderHealth
from app.core.config import settings

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db)):
    """System health check."""
    db_status = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        version="1.0.0",
        database=db_status,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/providers", response_model=list[ProviderHealth])
async def provider_health():
    """Check external provider availability."""
    providers = []
    # RailRadar
    providers.append(ProviderHealth(
        name="railradar",
        status="configured" if settings.RAILRADAR_API_KEY else "not_configured",
        configured=bool(settings.RAILRADAR_API_KEY),
    ))
    return providers
