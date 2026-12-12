"""Phase 5: Real-time train tracking endpoints."""
from dataclasses import asdict
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import get_db, Train
from app.services.provider_service import get_provider_service
from app.services.providers import ProviderError
from app.services.tracking import get_tracking_manager
from app.services.seed_data import ensure_seed_data
from app.schemas import TrackingSnapshot, TrackingTimeline, ProviderRunningStatus
from sqlalchemy import select

router = APIRouter(prefix="/tracking", tags=["tracking"])


@router.get("/{train_number}", response_model=TrackingTimeline)
async def get_train_tracking(
    train_number: str,
    db: AsyncSession = Depends(get_db),
):
    """Get current tracking timeline for a train."""
    await ensure_seed_data(db)
    manager = get_tracking_manager()
    timeline = await manager.get_tracking_timeline(train_number, db)
    if not timeline:
        raise HTTPException(status_code=404, detail="Train not found")
    return timeline


@router.get("/{train_number}/status", response_model=ProviderRunningStatus)
async def get_train_status(
    train_number: str,
    use_cache: bool = True,
    db: AsyncSession = Depends(get_db),
):
    """Get current running status for a train."""
    await ensure_seed_data(db)
    service = get_provider_service()
    try:
        status = await service.get_train_running_status(train_number, use_cache=use_cache)
    except ProviderError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Live status provider is unavailable: {exc}",
        )
    if status is None:
        raise HTTPException(status_code=404, detail="Status not available")
    return ProviderRunningStatus.model_validate(asdict(status))


@router.websocket("/{train_number}/ws")
async def train_tracking_websocket(
    websocket: WebSocket,
    train_number: str,
    db: AsyncSession = Depends(get_db),
):
    """WebSocket endpoint for real-time train tracking updates."""
    manager = get_tracking_manager()

    # Verify train exists
    from sqlalchemy import select
    from app.models import Train
    train = (
        (await db.execute(
            select(Train).where(Train.number == train_number)
        )).scalar_one_or_none()
    )
    if not train:
        await websocket.close(code=4004, reason="Train not found")
        return

    await manager.connect(train_number, websocket)

    # Send initial status
    status = await manager.get_current_status(train_number)
    if status:
        await websocket.send_json({
            "type": "init",
            "train_number": train_number,
            "data": {
                "status": status.status,
                "current_station_code": status.current_station_code,
                "previous_station_code": status.previous_station_code,
                "next_station_code": status.next_station_code,
                "latitude": status.latitude,
                "longitude": status.longitude,
                "delay_minutes": status.delay_minutes,
                "speed_kmph": status.speed_kmph,
                "source_timestamp": status.source_timestamp.isoformat() if status.source_timestamp else None,
                "provider": status.provider,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    try:
        while True:
            # Keep connection alive, handle client messages
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({
                    "type": "heartbeat",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(train_number, websocket)


@router.get("/{train_number}/snapshots")
async def get_train_snapshots(
    train_number: str,
    limit: int = 10,
    db: AsyncSession = Depends(get_db),
):
    """Get historical status snapshots for a train."""
    from sqlalchemy import select
    from app.models import Train, TrainStatusSnapshot

    await ensure_seed_data(db)
    train = (
        (await db.execute(
            select(Train).where(Train.number == train_number)
        )).scalar_one_or_none()
    )
    if not train:
        raise HTTPException(status_code=404, detail="Train not found")

    snapshots = (
        (await db.execute(
            select(TrainStatusSnapshot)
            .where(TrainStatusSnapshot.train_id == train.id)
            .order_by(TrainStatusSnapshot.captured_at.desc())
            .limit(limit)
        )).scalars().all()
    )

    return {
        "train_number": train_number,
        "snapshots": [
            {
                "status": s.status.value,
                "delay_minutes": s.delay_minutes,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "speed_kmph": s.speed_kmph,
                "source": s.source.value,
                "source_timestamp": s.source_timestamp.isoformat() if s.source_timestamp else None,
                "captured_at": s.captured_at.isoformat(),
            }
            for s in snapshots
        ],
    }
