"""Phase 6: Unified railway intelligence map service.

Provides geospatial data for the railway map:
- Station markers with coordinates
- Train markers with live positions
- Route lines between stations
- Layer data (delay, crowd, incidents)
"""
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import Train, Station, RouteStop, TrainStatusSnapshot, DataSource
from app.services.provider_service import get_provider_service
from app.services.cache import get_provider_cache


class MapDataService:
    """Service for providing map data."""

    def __init__(self):
        self._cache = get_provider_cache()

    async def get_all_stations(
        self, db: AsyncSession, is_major: Optional[bool] = None
    ) -> List[Dict[str, Any]]:
        """Get all stations with coordinates for map markers."""
        stmt = select(Station)
        if is_major is not None:
            stmt = stmt.where(Station.is_major == is_major)
        stations = (await db.execute(stmt)).scalars().all()

        # Count trains per station
        result = []
        for s in stations:
            if s.latitude is not None and s.longitude is not None:
                train_count = (
                    (await db.execute(
                        select(func.count(RouteStop.id))
                        .where(RouteStop.station_id == s.id)
                    )).scalar_one()
                )
                result.append({
                    "id": s.id,
                    "code": s.code,
                    "name": s.name,
                    "latitude": s.latitude,
                    "longitude": s.longitude,
                    "is_major": s.is_major,
                    "train_count": train_count,
                    "city": s.city,
                    "state": s.state,
                })
        return result

    async def get_all_trains(
        self, db: AsyncSession, include_live: bool = False
    ) -> List[Dict[str, Any]]:
        """Get all trains with their current positions for map markers.

        Live provider lookups are opt-in: they can take many seconds per train
        when the provider is slow, so the map bundle stays on stored snapshots.
        """
        service = get_provider_service()
        trains = (
            (
                await db.execute(
                    select(Train)
                    .options(
                        selectinload(Train.source_station),
                        selectinload(Train.destination_station),
                    )
                )
            )
            .scalars()
            .all()
        )

        result = []
        for t in trains:
            # Get latest snapshot or provider status
            snapshot = (
                (await db.execute(
                    select(TrainStatusSnapshot)
                    .where(TrainStatusSnapshot.train_id == t.id)
                    .order_by(TrainStatusSnapshot.captured_at.desc())
                    .limit(1)
                )).scalars().first()
            )

            lat = snapshot.latitude if snapshot else None
            lon = snapshot.longitude if snapshot else None
            status = snapshot.status.value if snapshot else "unknown"
            delay = snapshot.delay_minutes if snapshot else 0

            # If no snapshot, try provider only when explicitly requested
            if lat is None and include_live:
                try:
                    provider_status = await service.get_train_running_status(t.number, use_cache=True)
                    if provider_status:
                        lat = provider_status.latitude
                        lon = provider_status.longitude
                        status = provider_status.status
                        delay = provider_status.delay_minutes
                except Exception:
                    pass

            if lat is not None and lon is not None:
                result.append({
                    "train_number": t.number,
                    "train_name": t.name,
                    "latitude": lat,
                    "longitude": lon,
                    "status": status,
                    "delay_minutes": delay,
                    "source_station": t.source_station.code if t.source_station else None,
                    "dest_station": t.destination_station.code if t.destination_station else None,
                })

        return result

    async def get_route_lines(
        self, db: AsyncSession, train_number: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get route geometry as coordinate lines for map drawing."""
        query = select(Train)
        if train_number:
            query = query.where(Train.number == train_number)
        trains = (await db.execute(query)).scalars().all()

        result = []
        for t in trains:
            stops = (
                (await db.execute(
                    select(RouteStop, Station)
                    .join(Station, RouteStop.station_id == Station.id)
                    .where(RouteStop.train_id == t.id)
                    .order_by(RouteStop.sequence)
                )).all()
            )

            coords = []
            for stop, station in stops:
                if station.latitude is not None and station.longitude is not None:
                    coords.append([station.latitude, station.longitude])

            if len(coords) >= 2:
                # Determine color based on delay
                snapshot = (
                    (await db.execute(
                        select(TrainStatusSnapshot)
                        .where(TrainStatusSnapshot.train_id == t.id)
                        .order_by(TrainStatusSnapshot.captured_at.desc())
                        .limit(1)
                    )).scalars().first()
                )
                delay = snapshot.delay_minutes if snapshot else 0
                if delay > 30:
                    color = "#ff4444"  # Red for high delay
                elif delay > 10:
                    color = "#ffaa00"  # Orange for moderate delay
                else:
                    color = "#00d4ff"  # Cyan for on-time

                result.append({
                    "train_number": t.number,
                    "coordinates": coords,
                    "color": color,
                    "active": True,
                })

        return result

    async def get_delay_layer(
        self, db: AsyncSession, threshold: int = 15
    ) -> List[Dict[str, Any]]:
        """Get stations/trains with delays above threshold."""
        trains = (await db.execute(select(Train))).scalars().all()
        result = []
        for t in trains:
            snapshot = (
                (await db.execute(
                    select(TrainStatusSnapshot)
                    .where(TrainStatusSnapshot.train_id == t.id)
                    .order_by(TrainStatusSnapshot.captured_at.desc())
                    .limit(1)
                )).scalars().first()
            )
            if snapshot and snapshot.delay_minutes >= threshold:
                result.append({
                    "train_number": t.number,
                    "delay_minutes": snapshot.delay_minutes,
                    "latitude": snapshot.latitude,
                    "longitude": snapshot.longitude,
                    "severity": "high" if snapshot.delay_minutes > 30 else "moderate",
                })
        return result

    async def get_map_data(
        self, db: AsyncSession, train_number: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get complete map data."""
        stations = await self.get_all_stations(db)
        trains = await self.get_all_trains(db) if not train_number else []
        routes = await self.get_route_lines(db, train_number)

        return {
            "stations": stations,
            "trains": trains,
            "routes": routes,
            "timestamp": datetime.now(timezone.utc),
        }


# Global map data service
_map_service: Optional[MapDataService] = None


def get_map_service() -> MapDataService:
    global _map_service
    if _map_service is None:
        _map_service = MapDataService()
    return _map_service
