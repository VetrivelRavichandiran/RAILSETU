"""Phase 5: Real-time train tracking service.

Implements the real-time data pipeline:
External Provider → Provider Adapter → Validation → Cache/DB → Update Service → WebSocket → Frontend
"""
import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, List, Set, Callable, Any
from collections import defaultdict
from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import get_db, TrainStatusSnapshot, Train, Station, RouteStop, DataSource
from app.services.provider_service import get_provider_service
from app.services.providers import ProviderError, TrainRunningStatus
from app.models.railway import TrainStatus
from app.models import async_session_factory
from app.services.cache import get_tracking_cache

logger = logging.getLogger(__name__)


class TrackingManager:
    """Manages real-time train tracking with WebSocket connections."""

    def __init__(self):
        # WebSocket connections: train_number -> set of websockets
        self._connections: Dict[str, Set[WebSocket]] = defaultdict(set)
        # Background tasks for tracking
        self._tasks: Dict[str, asyncio.Task] = {}
        # Last known status per train
        self._last_status: Dict[str, TrainRunningStatus] = {}
        # Track which trains we're polling
        self._tracked_trains: Set[str] = set()
        self._lock = asyncio.Lock()
        self._refresh_interval = 30  # seconds

    async def connect(self, train_number: str, websocket: WebSocket) -> None:
        """Add a WebSocket connection for a train."""
        async with self._lock:
            self._connections[train_number].add(websocket)
            await websocket.accept()
            # Start tracking if not already
            if train_number not in self._tracked_trains:
                await self._start_tracking(train_number)

    async def disconnect(self, train_number: str, websocket: WebSocket) -> None:
        """Remove a WebSocket connection for a train."""
        async with self._lock:
            self._connections[train_number].discard(websocket)
            if not self._connections[train_number]:
                self._connections.pop(train_number, None)
                # Stop tracking if no more connections
                if train_number in self._tracked_trains:
                    await self._stop_tracking(train_number)

    async def _start_tracking(self, train_number: str) -> None:
        """Start background tracking for a train."""
        if train_number in self._tasks:
            return
        task = asyncio.create_task(self._track_loop(train_number))
        self._tasks[train_number] = task
        self._tracked_trains.add(train_number)

    async def _stop_tracking(self, train_number: str) -> None:
        """Stop background tracking for a train."""
        task = self._tasks.pop(train_number, None)
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._tracked_trains.discard(train_number)

    async def _track_loop(self, train_number: str) -> None:
        """Background loop to fetch and broadcast train status."""
        service = get_provider_service()
        while True:
            try:
                status = await service.get_train_running_status(train_number, use_cache=False)
                if status:
                    async with self._lock:
                        self._last_status[train_number] = status
                    await self._broadcast_update(train_number, status)
                    # Persist to database
                    await self._persist_snapshot(train_number, status)
            except Exception as e:
                await self._broadcast_error(train_number, str(e))
            await asyncio.sleep(self._refresh_interval)

    async def _broadcast_update(self, train_number: str, status: TrainRunningStatus) -> None:
        """Broadcast status update to all connected clients."""
        message = {
            "type": "update",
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
        }
        async with self._lock:
            connections = list(self._connections.get(train_number, set()))
        for ws in connections:
            try:
                await ws.send_json(message)
            except Exception:
                pass

    async def _broadcast_error(self, train_number: str, error: str) -> None:
        """Broadcast error to connected clients."""
        message = {
            "type": "error",
            "train_number": train_number,
            "data": {"error": error},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        async with self._lock:
            connections = list(self._connections.get(train_number, set()))
        for ws in connections:
            try:
                await ws.send_json(message)
            except Exception:
                pass

    async def _persist_snapshot(self, train_number: str, status: TrainRunningStatus) -> None:
        """Persist status snapshot to database."""
        try:
            async with async_session_factory() as session:
                train = (
                    (await session.execute(
                        select(Train).where(Train.number == train_number)
                    )).scalar_one_or_none()
                )
                if train:
                    snapshot = TrainStatusSnapshot(
                        train_id=train.id,
                        status=TrainStatus.MOVING if status.status == "moving" else
                               (TrainStatus.DELAYED if status.status == "delayed" else
                                (TrainStatus.ARRIVED if status.status == "arrived" else
                                 (TrainStatus.ON_TIME if status.status == "on_time" else
                                  TrainStatus.UNKNOWN))),
                        current_station_id=None,
                        previous_station_id=None,
                        next_station_id=None,
                        latitude=status.latitude,
                        longitude=status.longitude,
                        delay_minutes=status.delay_minutes,
                        speed_kmph=status.speed_kmph,
                        source=DataSource.THIRD_PARTY,
                        source_timestamp=status.source_timestamp,
                    )
                    session.add(snapshot)
                    await session.commit()
        except Exception:
            pass  # Don't fail tracking due to DB issues

    async def get_current_status(self, train_number: str) -> Optional[TrainRunningStatus]:
        """Get current status from cache or fetch fresh.

        A provider failure must not break the page: the route timeline is still
        useful, and the caller reports the live status as unavailable.
        """
        if train_number in self._last_status:
            return self._last_status[train_number]
        service = get_provider_service()
        try:
            return await service.get_train_running_status(train_number)
        except ProviderError as exc:
            logger.warning("Live status unavailable for %s: %s", train_number, exc)
            return None

    async def get_tracking_timeline(
        self, train_number: str, db: AsyncSession
    ) -> dict:
        """Build a complete tracking timeline for a train."""
        # Get train details
        train = (
            (await db.execute(
                select(Train)
                .where(Train.number == train_number)
            )).scalar_one_or_none()
        )
        if not train:
            return {}

        # Get route stops with eager-loaded station relationship
        stops = (
            (
                await db.execute(
                    select(RouteStop)
                    .options(selectinload(RouteStop.station))
                    .where(RouteStop.train_id == train.id)
                    .order_by(RouteStop.sequence)
                )
            )
            .scalars()
            .all()
        )

        # Get current status
        status = await self.get_current_status(train_number)

        # Get recent snapshots from DB
        snapshots = (
            (await db.execute(
                select(TrainStatusSnapshot)
                .where(TrainStatusSnapshot.train_id == train.id)
                .order_by(TrainStatusSnapshot.captured_at.desc())
                .limit(10)
            )).scalars().all()
        )

        # Calculate route progress
        total_stops = len(stops)
        current_idx = 0
        if status and status.current_station_code:
            for i, stop in enumerate(stops):
                if stop.station.code == status.current_station_code:
                    current_idx = i
                    break

        route_progress = (current_idx / max(total_stops - 1, 1)) * 100 if total_stops > 1 else 0

        next_station = None
        if current_idx + 1 < total_stops:
            ns = stops[current_idx + 1].station
            next_station = {
                "id": ns.id,
                "code": ns.code,
                "name": ns.name,
                "city": ns.city,
                "state": ns.state,
                "latitude": ns.latitude,
                "longitude": ns.longitude,
                "platform_count": ns.platform_count,
                "is_major": ns.is_major,
                "source": ns.source.value,
                "created_at": ns.created_at,
                "updated_at": ns.updated_at,
            }

        # A provider position is only "live" when the provider says it is based
        # on real observations. RailRadar reports isLive=false for estimates.
        is_live = bool(status and status.is_live)
        if status and not status.is_live:
            notice = (
                "The provider reported an estimated position, not an observed "
                "live signal. Treat it as approximate."
            )
        elif status:
            notice = None
        else:
            notice = (
                "No live running status source is configured. Route and schedule "
                "times below are static timetable data, not live positions. "
                "Set RAILRADAR_API_KEY to enable live tracking."
            )

        return {
            "train_number": train.number,
            "train_name": train.name,
            "current_status": status.status if status else "unknown",
            "delay_minutes": status.delay_minutes if status else 0,
            "route_progress": round(route_progress, 1),
            "stations_passed": current_idx,
            "stations_remaining": max(total_stops - current_idx - 1, 0),
            "next_station": next_station,
            "total_stops": total_stops,
            "eta": None,
            "data_status": "live" if is_live else "unavailable",
            "notice": notice,
            "snapshots": [
                {
                    "status": s.status.value,
                    "delay_minutes": s.delay_minutes,
                    "captured_at": s.captured_at.isoformat(),
                    "source": s.source.value,
                }
                for s in snapshots
            ],
        }

    async def stop_all(self) -> None:
        """Stop all tracking tasks."""
        for train_number in list(self._tracked_trains):
            await self._stop_tracking(train_number)


# Global tracking manager
_tracking_manager: Optional[TrackingManager] = None


def get_tracking_manager() -> TrackingManager:
    global _tracking_manager
    if _tracking_manager is None:
        _tracking_manager = TrackingManager()
    return _tracking_manager
