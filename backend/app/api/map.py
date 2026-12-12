"""Phase 6: Unified railway intelligence map endpoints."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import get_db, Train
from app.services.map_service import get_map_service
from app.services.seed_data import ensure_seed_data
from sqlalchemy import select

router = APIRouter(prefix="/map", tags=["map"])


@router.get("/data")
async def get_map_data(
    train_number: str = Query(None, description="Filter to a specific train"),
    db: AsyncSession = Depends(get_db),
):
    """Get complete map data: stations, trains, and routes."""
    await ensure_seed_data(db)
    if train_number:
        train = (
            (await db.execute(
                select(Train).where(Train.number == train_number)
            )).scalar_one_or_none()
        )
        if not train:
            raise HTTPException(status_code=404, detail="Train not found")

    service = get_map_service()
    return await service.get_map_data(db, train_number)


@router.get("/stations")
async def get_map_stations(
    is_major: bool = Query(None, description="Filter by major stations"),
    db: AsyncSession = Depends(get_db),
):
    """Get station markers for the map."""
    await ensure_seed_data(db)
    service = get_map_service()
    stations = await service.get_all_stations(db, is_major)
    return {"stations": stations, "timestamp": datetime.now(timezone.utc)}


@router.get("/trains")
async def get_map_trains(
    db: AsyncSession = Depends(get_db),
):
    """Get train markers for the map."""
    await ensure_seed_data(db)
    service = get_map_service()
    trains = await service.get_all_trains(db, include_live=True)
    return {"trains": trains, "timestamp": datetime.now(timezone.utc)}


@router.get("/routes")
async def get_map_routes(
    train_number: str = Query(None, description="Filter to a specific train"),
    db: AsyncSession = Depends(get_db),
):
    """Get route lines for the map."""
    await ensure_seed_data(db)
    service = get_map_service()
    routes = await service.get_route_lines(db, train_number)
    return {"routes": routes, "timestamp": datetime.now(timezone.utc)}


@router.get("/delay-layer")
async def get_delay_layer(
    threshold: int = Query(15, ge=0, description="Delay threshold in minutes"),
    db: AsyncSession = Depends(get_db),
):
    """Get delay layer data for trains above threshold."""
    await ensure_seed_data(db)
    service = get_map_service()
    delays = await service.get_delay_layer(db, threshold)
    return {
        "threshold": threshold,
        "trains": delays,
        "count": len(delays),
        "timestamp": datetime.now(timezone.utc),
    }
