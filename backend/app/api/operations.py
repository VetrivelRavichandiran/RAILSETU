"""Phase 10: Operations Intelligence Centre endpoints.

Railway network analytics for administrators:
- Network overview
- Delayed train analysis
- Station activity
- Delay distribution
- Punctuality trends
- Crowd demand
- Incident distribution
- Community analytics
- Provider health
- Prediction performance
- Data freshness
- Operational alerts
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import get_db, User
from app.api.dependencies import get_current_user, get_current_admin
from app.services.operations import get_operations_service

router = APIRouter(prefix="/operations", tags=["operations"])


@router.get("/overview")
async def get_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get network overview statistics. (Authenticated users)"""
    service = get_operations_service()
    return await service.get_network_overview(db)


@router.get("/full")
async def get_full_operations(
    date_filter: str | None = None,
    route_filter: str | None = None,
    station_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get complete operations intelligence data. (Authenticated users)"""
    service = get_operations_service()
    return await service.get_full_operations_data(
        db, date_filter, route_filter, station_filter
    )


@router.get("/delayed-trains")
async def get_delayed_trains(
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get currently delayed trains."""
    service = get_operations_service()
    return {"delayed_trains": await service.get_delayed_trains(db, limit)}


@router.get("/station-activity")
async def get_station_activity(
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get station activity metrics."""
    service = get_operations_service()
    return {"station_activity": await service.get_station_activity(db, limit)}


@router.get("/delay-distribution")
async def get_delay_distribution(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get delay distribution across ranges."""
    service = get_operations_service()
    return {"delay_distribution": await service.get_delay_distribution(db)}


@router.get("/punctuality-trends")
async def get_punctuality_trends(
    days: int = Query(7, ge=1, le=30),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get punctuality trends over time."""
    service = get_operations_service()
    return {"punctuality_trends": await service.get_punctuality_trends(db, days)}


@router.get("/crowd-demand")
async def get_crowd_demand(
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get crowd demand data."""
    service = get_operations_service()
    return {"crowd_demand": await service.get_crowd_demand(db, limit)}


@router.get("/incidents")
async def get_incident_distribution(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get incident distribution by category."""
    service = get_operations_service()
    return {"incidents": await service.get_incident_distribution(db)}


@router.get("/community-analytics")
async def get_community_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get community reporting analytics."""
    service = get_operations_service()
    return await service.get_community_analytics(db)


@router.get("/provider-health")
async def get_provider_health(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get provider health status."""
    service = get_operations_service()
    return {"providers": await service.get_provider_health(db)}


@router.get("/prediction-performance")
async def get_prediction_performance(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get prediction model performance metrics."""
    service = get_operations_service()
    return {"performance": await service.get_prediction_performance(db)}


@router.get("/data-freshness")
async def get_data_freshness(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get data freshness across all sources."""
    service = get_operations_service()
    return await service.get_data_freshness(db)


@router.get("/alerts")
async def get_operational_alerts(
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get operational alerts."""
    service = get_operations_service()
    return {"alerts": await service.get_operational_alerts(db, limit)}
