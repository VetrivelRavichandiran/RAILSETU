"""Phase 4: Provider integration endpoints.

Provides access to external railway data providers with caching,
retry logic, and graceful degradation.
"""
from dataclasses import asdict
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models import get_db, Train, Station, RouteStop
from app.services.provider_service import get_provider_service
from app.services.providers import ProviderError
from app.services.seed_data import ensure_seed_data
from app.schemas import (
    ProviderTrainInfo, ProviderStationInfo, ProviderTrainRoute,
    ProviderRunningStatus, ProviderHealthDetail, ProviderHealthResponse,
    ProviderRouteStop,
)

router = APIRouter(prefix="/provider", tags=["provider"])


@router.get("/health", response_model=ProviderHealthResponse)
async def provider_health(db: AsyncSession = Depends(get_db)):
    """Get health status of all configured providers."""
    service = get_provider_service()
    health_list = await service.health_check_all()
    primary = service.provider.name
    return ProviderHealthResponse(
        providers=[ProviderHealthDetail.model_validate(asdict(h)) for h in health_list],
        primary=primary,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/trains/search", response_model=list[ProviderTrainInfo])
async def provider_train_search(
    q: str = Query(..., min_length=2, description="Train number or name"),
    limit: int = Query(20, ge=1, le=100),
    use_cache: bool = Query(True, description="Use cached results"),
    db: AsyncSession = Depends(get_db),
):
    """Search trains via external provider."""
    await ensure_seed_data(db)
    service = get_provider_service()
    try:
        results = await service.search_trains(q, limit, use_cache=use_cache)
        return [ProviderTrainInfo.model_validate(asdict(r)) for r in results]
    except Exception:
        # Fallback to local database search
        q_upper = q.upper()
        stmt = (
            select(Train)
            .where(
                (Train.number.like(f"{q}%")) | (Train.name.ilike(f"%{q}%"))
            )
            .limit(limit)
        )
        trains = (await db.execute(stmt)).scalars().all()
        return [
            ProviderTrainInfo(
                number=t.number,
                name=t.name,
                train_type=t.train_type,
                source_station_code=t.source_station.code if t.source_station else None,
                destination_station_code=t.destination_station.code if t.destination_station else None,
                days_of_operation=t.days_of_operation,
                average_speed=t.average_speed,
                source_timestamp=datetime.now(timezone.utc),
                provider="local_db",
            )
            for t in trains
        ]


@router.get("/stations/search", response_model=list[ProviderStationInfo])
async def provider_station_search(
    q: str = Query(..., min_length=2, description="Station code or name"),
    limit: int = Query(20, ge=1, le=100),
    use_cache: bool = Query(True, description="Use cached results"),
    db: AsyncSession = Depends(get_db),
):
    """Search stations via external provider."""
    await ensure_seed_data(db)
    service = get_provider_service()
    try:
        results = await service.search_stations(q, limit, use_cache=use_cache)
        return [ProviderStationInfo.model_validate(r) for r in results]
    except Exception:
        # Fallback to local database search
        q_upper = q.upper()
        from sqlalchemy import or_
        stmt = (
            select(Station)
            .where(
                or_(
                    Station.code.like(f"{q_upper}%"),
                    Station.name.ilike(f"%{q}%"),
                    Station.city.ilike(f"%{q}%"),
                )
            )
            .limit(limit)
        )
        stations = (await db.execute(stmt)).scalars().all()
        return [
            ProviderStationInfo(
                code=s.code,
                name=s.name,
                city=s.city,
                state=s.state,
                latitude=s.latitude,
                longitude=s.longitude,
                platform_count=s.platform_count,
                is_major=s.is_major,
                source_timestamp=datetime.now(timezone.utc),
                provider="local_db",
            )
            for s in stations
        ]


@router.get("/trains/{train_number}", response_model=ProviderTrainInfo)
async def provider_train_details(
    train_number: str,
    use_cache: bool = Query(True),
    db: AsyncSession = Depends(get_db),
):
    """Get train details via external provider."""
    await ensure_seed_data(db)
    service = get_provider_service()
    try:
        result = await service.get_train_details(train_number, use_cache=use_cache)
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=f"Provider unavailable: {exc}")
    if result is None:
        raise HTTPException(status_code=404, detail="Train not found in provider")
    return ProviderTrainInfo.model_validate(asdict(result))


@router.get("/trains/{train_number}/route", response_model=ProviderTrainRoute)
async def provider_train_route(
    train_number: str,
    use_cache: bool = Query(True),
    db: AsyncSession = Depends(get_db),
):
    """Get train route via external provider."""
    await ensure_seed_data(db)
    service = get_provider_service()
    try:
        result = await service.get_train_route(train_number, use_cache=use_cache)
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=f"Provider unavailable: {exc}")
    if result is None:
        raise HTTPException(status_code=404, detail="Route not found in provider")
    return ProviderTrainRoute.model_validate(asdict(result))


@router.get("/trains/{train_number}/running-status", response_model=ProviderRunningStatus)
async def provider_running_status(
    train_number: str,
    use_cache: bool = Query(True),
    db: AsyncSession = Depends(get_db),
):
    """Get real-time running status via external provider."""
    await ensure_seed_data(db)
    service = get_provider_service()
    try:
        result = await service.get_train_running_status(train_number, use_cache=use_cache)
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=f"Provider unavailable: {exc}")
    if result is None:
        raise HTTPException(status_code=404, detail="Running status not available")
    return ProviderRunningStatus.model_validate(asdict(result))
