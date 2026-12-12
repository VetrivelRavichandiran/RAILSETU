"""Phase 8: CrowdSense endpoints."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import get_db, Train, Station
from app.services.crowd import get_crowd_service
from app.services.seed_data import ensure_seed_data
from sqlalchemy import select

router = APIRouter(prefix="/crowd", tags=["crowdsense"])


@router.get("/train/{train_number}")
async def get_train_crowd(
    train_number: str,
    db: AsyncSession = Depends(get_db),
):
    """Get crowd estimate for a train."""
    await ensure_seed_data(db)
    train = (
        (await db.execute(
            select(Train).where(Train.number == train_number)
        )).scalar_one_or_none()
    )
    if not train:
        raise HTTPException(status_code=404, detail="Train not found")

    service = get_crowd_service()
    estimate = await service.estimate_train_crowd(db, train_number)
    if estimate is None:
        raise HTTPException(status_code=404, detail="Crowd estimate not available")
    return estimate


@router.get("/station/{station_code}")
async def get_station_crowd(
    station_code: str,
    db: AsyncSession = Depends(get_db),
):
    """Get crowd estimate for a station."""
    await ensure_seed_data(db)
    station = (
        (await db.execute(
            select(Station).where(Station.code == station_code)
        )).scalar_one_or_none()
    )
    if not station:
        raise HTTPException(status_code=404, detail="Station not found")

    service = get_crowd_service()
    estimate = await service.estimate_station_crowd(db, station_code)
    if estimate is None:
        raise HTTPException(status_code=404, detail="Crowd estimate not available")
    return estimate


@router.get("/reports")
async def get_crowd_reports(
    train_number: str = Query(None),
    station_code: str = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Get community crowd reports."""
    service = get_crowd_service()
    reports = await service.get_crowd_reports(db, train_number, station_code)
    return {"reports": reports, "count": len(reports)}


@router.get("/forecast/{entity_type}/{entity_id}")
async def get_crowd_forecast(
    entity_type: str,
    entity_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get crowd forecast for next 24 hours."""
    if entity_type not in ("train", "station"):
        raise HTTPException(status_code=400, detail="entity_type must be 'train' or 'station'")

    service = get_crowd_service()
    forecast = await service.get_crowd_forecast(db, entity_type, entity_id)
    return forecast


@router.get("/hotspots")
async def get_crowd_hotspots(
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    """Get top crowd hotspots."""
    service = get_crowd_service()
    hotspots = await service.get_crowd_hotspots(db, limit)
    return {"hotspots": hotspots, "count": len(hotspots)}


@router.get("/alerts")
async def get_crowd_alerts(
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    """Get active crowd alerts."""
    service = get_crowd_service()
    alerts = await service.get_crowd_alerts(db, limit)
    return {"alerts": alerts, "count": len(alerts)}


@router.get("/full")
async def get_full_crowd_sense(
    train_number: str = Query(None),
    station_code: str = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Get complete CrowdSense data."""
    await ensure_seed_data(db)
    service = get_crowd_service()
    return await service.get_full_crowd_sense(db, train_number, station_code)
