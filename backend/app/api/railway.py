"""Train and station discovery endpoints."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import get_db, Train, Station, RouteStop
from app.schemas import TrainResponse, TrainSearchResponse, StationResponse, StationSearchResponse, RouteStopResponse
from app.services.seed_data import ensure_seed_data

router = APIRouter(prefix="/railway", tags=["railway"])


def _serialize_station(s: Station | None) -> StationResponse | None:
    if s is None:
        return None
    return StationResponse(
        id=s.id, code=s.code, name=s.name, city=s.city, state=s.state,
        latitude=s.latitude, longitude=s.longitude, platform_count=s.platform_count,
        is_major=s.is_major, source=s.source, created_at=s.created_at, updated_at=s.updated_at,
    )


def _serialize_stop(stop: RouteStop) -> RouteStopResponse:
    return RouteStopResponse(
        id=stop.id,
        station_code=stop.station_code,
        station_name=stop.station_name,
        sequence=stop.sequence,
        arrival_time=stop.arrival_time,
        departure_time=stop.departure_time,
        halt_duration_min=stop.halt_duration_min,
        distance_km=stop.distance_km,
        platform=stop.platform,
    )


def _serialize_train(t: Train) -> TrainResponse:
    stops = []
    for rs in (t.route_stops or []):
        try:
            stops.append(_serialize_stop(rs))
        except Exception:
            stops.append(RouteStopResponse(
                id=rs.id, station_code=None, station_name=None,
                sequence=rs.sequence, arrival_time=rs.arrival_time,
                departure_time=rs.departure_time, halt_duration_min=rs.halt_duration_min,
                distance_km=rs.distance_km, platform=rs.platform,
            ))
    return TrainResponse(
        id=t.id, number=t.number, name=t.name, train_type=t.train_type,
        source_station=_serialize_station(t.source_station),
        destination_station=_serialize_station(t.destination_station),
        days_of_operation=t.days_of_operation,
        average_speed=t.average_speed,
        source=t.source,
        route_stops=stops,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


# ---- Stations ----
@router.get("/stations", response_model=StationSearchResponse)
async def search_stations(
    q: str = Query(..., min_length=2, description="Station code or name"),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Search stations by code or name."""
    await ensure_seed_data(db)
    q_upper = q.upper()
    stmt = (
        select(Station)
        .where(
            or_(
                Station.code.like(f"{q_upper}%"),
                Station.name.ilike(f"%{q}%"),
                Station.city.ilike(f"%{q}%"),
            )
        )
        .order_by(Station.is_major.desc(), Station.name)
        .limit(limit)
    )
    results = (await db.execute(stmt)).scalars().all()
    total_stmt = select(func.count(Station.id)).where(
        or_(
            Station.code.like(f"{q_upper}%"),
            Station.name.ilike(f"%{q}%"),
            Station.city.ilike(f"%{q}%"),
        )
    )
    total = (await db.execute(total_stmt)).scalar_one()
    return StationSearchResponse(
        results=[StationResponse.model_validate(s) for s in results],
        total=total,
    )


@router.get("/stations/{code}", response_model=StationResponse)
async def get_station(
    code: str,
    db: AsyncSession = Depends(get_db),
):
    """Get station by code."""
    await ensure_seed_data(db)
    station = (
        (await db.execute(select(Station).where(Station.code == code.upper()))).scalar_one_or_none()
    )
    if not station:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Station not found")
    return StationResponse.model_validate(station)


# ---- Trains ----
@router.get("/trains", response_model=TrainSearchResponse)
async def search_trains(
    q: str = Query("", description="Train number or name. Empty lists all trains."),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Search trains by number or name. An empty query lists all trains."""
    await ensure_seed_data(db)
    query = q.strip()
    filters = []
    if query:
        filters.append(or_(Train.number.like(f"{query}%"), Train.name.ilike(f"%{query}%")))
    stmt = (
        select(Train)
        .options(
            selectinload(Train.source_station),
            selectinload(Train.destination_station),
            selectinload(Train.route_stops).selectinload(RouteStop.station),
        )
        .where(*filters)
        .order_by(Train.number)
        .limit(limit)
    )
    results = (await db.execute(stmt)).scalars().all()
    total_stmt = select(func.count(Train.id)).where(*filters)
    total = (await db.execute(total_stmt)).scalar_one()
    return TrainSearchResponse(
        results=[_serialize_train(t) for t in results],
        total=total,
    )


@router.get("/trains/{train_number}", response_model=TrainResponse)
async def get_train(
    train_number: str,
    db: AsyncSession = Depends(get_db),
):
    """Get train by number with full route."""
    await ensure_seed_data(db)
    train = (
        (await db.execute(
            select(Train)
            .options(
                selectinload(Train.source_station),
                selectinload(Train.destination_station),
                selectinload(Train.route_stops).selectinload(RouteStop.station),
            )
            .where(Train.number == train_number)
        )).scalar_one_or_none()
    )
    if not train:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Train not found")
    return _serialize_train(train)


@router.get("/trains/{train_number}/route", response_model=TrainResponse)
async def get_train_route(
    train_number: str,
    db: AsyncSession = Depends(get_db),
):
    """Get train route with stops."""
    return await get_train(train_number, db)


@router.get("/trains-between")
async def trains_between(
    from_code: str = Query(..., min_length=2, max_length=10, description="Origin station code"),
    to_code: str = Query(..., min_length=2, max_length=10, description="Destination station code"),
    limit: int = Query(20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    """List trains that stop at both stations in the correct order.

    Times come from the stored timetable. They are not live times.
    """
    from fastapi import HTTPException

    await ensure_seed_data(db)
    origin = (
        (await db.execute(select(Station).where(Station.code == from_code.upper()))).scalar_one_or_none()
    )
    destination = (
        (await db.execute(select(Station).where(Station.code == to_code.upper()))).scalar_one_or_none()
    )
    if origin is None:
        raise HTTPException(status_code=404, detail=f"Station {from_code.upper()} not found")
    if destination is None:
        raise HTTPException(status_code=404, detail=f"Station {to_code.upper()} not found")
    if origin.id == destination.id:
        raise HTTPException(status_code=400, detail="Origin and destination must differ")

    trains = (
        (await db.execute(
            select(Train)
            .options(
                selectinload(Train.source_station),
                selectinload(Train.destination_station),
                selectinload(Train.route_stops).selectinload(RouteStop.station),
            )
        )).scalars().all()
    )

    results = []
    for train in trains:
        stops = sorted(train.route_stops or [], key=lambda s: s.sequence)
        origin_stop = next((s for s in stops if s.station_id == origin.id), None)
        destination_stop = next((s for s in stops if s.station_id == destination.id), None)
        if origin_stop is None or destination_stop is None:
            continue
        if origin_stop.sequence >= destination_stop.sequence:
            continue

        stop_count = destination_stop.sequence - origin_stop.sequence
        duration_min = None
        if origin_stop.departure_time and destination_stop.arrival_time:
            delta = destination_stop.arrival_time - origin_stop.departure_time
            duration_min = int(delta.total_seconds() // 60)
            # Timetable times have no date, so a zero or negative gap means
            # the arrival is on a later day (e.g. 17:00 on day 1 to 17:00 on day 2).
            if duration_min <= 0:
                duration_min += 24 * 60
        distance_km = None
        if origin_stop.distance_km is not None and destination_stop.distance_km is not None:
            distance_km = round(destination_stop.distance_km - origin_stop.distance_km, 1)

        results.append({
            "id": train.id,
            "number": train.number,
            "name": train.name,
            "train_type": train.train_type,
            "days_of_operation": train.days_of_operation,
            "departure": origin_stop.departure_time,
            "arrival": destination_stop.arrival_time,
            "duration_minutes": duration_min,
            "distance_km": distance_km,
            "stops_between": max(stop_count - 1, 0),
            "source": train.source.value,
            "time_source": "timetable",
        })

    results.sort(key=lambda r: r["duration_minutes"] if r["duration_minutes"] is not None else 10**9)
    return {
        "from": {"code": origin.code, "name": origin.name},
        "to": {"code": destination.code, "name": destination.name},
        "results": results[:limit],
        "total": len(results),
        "data_note": "Scheduled timetable data only. Live running times are not included.",
    }
