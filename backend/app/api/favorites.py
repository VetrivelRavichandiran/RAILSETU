"""Favorites and journeys endpoints."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import (
    get_db, User, Train, Station, RouteStop, FavoriteTrain, FavoriteStation, Journey,
)
from app.schemas import FavoriteTrainResponse, FavoriteStationResponse, JourneyCreate, JourneyResponse
from app.api.dependencies import get_current_user

router = APIRouter(prefix="/favorites", tags=["favorites"])


def _serialize_station(s: Station | None) -> dict | None:
    if s is None:
        return None
    return {
        "id": s.id,
        "code": s.code,
        "name": s.name,
        "city": s.city,
        "state": s.state,
        "latitude": s.latitude,
        "longitude": s.longitude,
        "platform_count": s.platform_count,
        "is_major": s.is_major,
        "source": s.source,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    }


def _serialize_stop(stop: RouteStop) -> dict:
    return {
        "id": stop.id,
        "station_code": stop.station_code,
        "station_name": stop.station_name,
        "sequence": stop.sequence,
        "arrival_time": stop.arrival_time,
        "departure_time": stop.departure_time,
        "halt_duration_min": stop.halt_duration_min,
        "distance_km": stop.distance_km,
        "platform": stop.platform,
    }


def _serialize_train(t: Train) -> dict:
    stops = [_serialize_stop(rs) for rs in (t.route_stops or [])]
    return {
        "id": t.id,
        "number": t.number,
        "name": t.name,
        "train_type": t.train_type,
        "source_station": _serialize_station(t.source_station),
        "destination_station": _serialize_station(t.destination_station),
        "days_of_operation": t.days_of_operation,
        "average_speed": t.average_speed,
        "source": t.source,
        "route_stops": stops,
        "created_at": t.created_at,
        "updated_at": t.updated_at,
    }


def _serialize_favorite_train(ft: FavoriteTrain) -> dict:
    return {
        "id": ft.id,
        "train": _serialize_train(ft.train) if ft.train else None,
        "created_at": ft.created_at,
    }


def _serialize_favorite_station(fs: FavoriteStation) -> dict:
    return {
        "id": fs.id,
        "station": _serialize_station(fs.station) if fs.station else None,
        "created_at": fs.created_at,
    }


def _serialize_journey(j: Journey) -> dict:
    return {
        "id": j.id,
        "train": _serialize_train(j.train) if j.train else None,
        "from_station": _serialize_station(j.from_station) if j.from_station else None,
        "to_station": _serialize_station(j.to_station) if j.to_station else None,
        "travel_date": j.travel_date,
        "is_active": j.is_active,
        "created_at": j.created_at,
    }


# ---- Favorite Trains ----
@router.get("/trains", response_model=list[FavoriteTrainResponse])
async def list_favorite_trains(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    results = (
        (
            await db.execute(
                select(FavoriteTrain)
                .options(
                    selectinload(FavoriteTrain.train)
                    .selectinload(Train.source_station),
                    selectinload(FavoriteTrain.train)
                    .selectinload(Train.destination_station),
                    selectinload(FavoriteTrain.train)
                    .selectinload(Train.route_stops)
                    .selectinload(RouteStop.station),
                )
                .where(FavoriteTrain.user_id == current_user.id)
                .order_by(FavoriteTrain.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [FavoriteTrainResponse.model_validate(_serialize_favorite_train(ft)) for ft in results]


@router.post("/trains/{train_id}", response_model=FavoriteTrainResponse, status_code=status.HTTP_201_CREATED)
async def add_favorite_train(
    train_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    train = (
        (await db.execute(select(Train).where(Train.id == train_id))).scalar_one_or_none()
    )
    if not train:
        raise HTTPException(status_code=404, detail="Train not found")
    existing = (
        (
            await db.execute(
                select(FavoriteTrain)
                .options(
                    selectinload(FavoriteTrain.train)
                    .selectinload(Train.source_station),
                    selectinload(FavoriteTrain.train)
                    .selectinload(Train.destination_station),
                    selectinload(FavoriteTrain.train)
                    .selectinload(Train.route_stops)
                    .selectinload(RouteStop.station),
                )
                .where(
                    FavoriteTrain.user_id == current_user.id,
                    FavoriteTrain.train_id == train_id,
                )
            )
        )
        .scalar_one_or_none()
    )
    if existing:
        return FavoriteTrainResponse.model_validate(_serialize_favorite_train(existing))
    ft = FavoriteTrain(user_id=current_user.id, train_id=train_id)
    db.add(ft)
    await db.commit()
    # Re-query with full eager loading to avoid lazy-load after commit
    ft = (
        (
            await db.execute(
                select(FavoriteTrain)
                .options(
                    selectinload(FavoriteTrain.train)
                    .selectinload(Train.source_station),
                    selectinload(FavoriteTrain.train)
                    .selectinload(Train.destination_station),
                    selectinload(FavoriteTrain.train)
                    .selectinload(Train.route_stops)
                    .selectinload(RouteStop.station),
                )
                .where(FavoriteTrain.id == ft.id)
            )
        )
        .scalar_one()
    )
    return FavoriteTrainResponse.model_validate(_serialize_favorite_train(ft))


@router.delete("/trains/{train_id}")
async def remove_favorite_train(
    train_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ft = (
        (
            await db.execute(
                select(FavoriteTrain).where(
                    FavoriteTrain.user_id == current_user.id,
                    FavoriteTrain.train_id == train_id,
                )
            )
        )
        .scalar_one_or_none()
    )
    if not ft:
        raise HTTPException(status_code=404, detail="Favorite not found")
    await db.delete(ft)
    await db.commit()
    return {"status": "ok", "message": "Removed from favorites"}


# ---- Favorite Stations ----
@router.get("/stations", response_model=list[FavoriteStationResponse])
async def list_favorite_stations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    results = (
        (
            await db.execute(
                select(FavoriteStation)
                .options(selectinload(FavoriteStation.station))
                .where(FavoriteStation.user_id == current_user.id)
                .order_by(FavoriteStation.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [FavoriteStationResponse.model_validate(_serialize_favorite_station(fs)) for fs in results]


@router.post("/stations/{station_id}", response_model=FavoriteStationResponse, status_code=status.HTTP_201_CREATED)
async def add_favorite_station(
    station_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    station = (
        (await db.execute(select(Station).where(Station.id == station_id))).scalar_one_or_none()
    )
    if not station:
        raise HTTPException(status_code=404, detail="Station not found")
    existing = (
        (
            await db.execute(
                select(FavoriteStation).where(
                    FavoriteStation.user_id == current_user.id,
                    FavoriteStation.station_id == station_id,
                )
            )
        )
        .scalar_one_or_none()
    )
    if existing:
        return FavoriteStationResponse.model_validate(_serialize_favorite_station(existing))
    fs = FavoriteStation(user_id=current_user.id, station_id=station_id)
    db.add(fs)
    await db.commit()
    # Re-query with full eager loading to avoid lazy-load after commit
    fs = (
        (
            await db.execute(
                select(FavoriteStation)
                .options(selectinload(FavoriteStation.station))
                .where(FavoriteStation.id == fs.id)
            )
        )
        .scalar_one()
    )
    return FavoriteStationResponse.model_validate(_serialize_favorite_station(fs))


@router.delete("/stations/{station_id}")
async def remove_favorite_station(
    station_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    fs = (
        (
            await db.execute(
                select(FavoriteStation).where(
                    FavoriteStation.user_id == current_user.id,
                    FavoriteStation.station_id == station_id,
                )
            )
        )
        .scalar_one_or_none()
    )
    if not fs:
        raise HTTPException(status_code=404, detail="Favorite not found")
    await db.delete(fs)
    await db.commit()
    return {"status": "ok", "message": "Removed from favorites"}


# ---- Journeys ----
@router.get("/journeys", response_model=list[JourneyResponse])
async def list_journeys(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    results = (
        (
            await db.execute(
                select(Journey)
                .options(
                    selectinload(Journey.train)
                    .selectinload(Train.source_station),
                    selectinload(Journey.train)
                    .selectinload(Train.destination_station),
                    selectinload(Journey.train)
                    .selectinload(Train.route_stops)
                    .selectinload(RouteStop.station),
                    selectinload(Journey.from_station),
                    selectinload(Journey.to_station),
                )
                .where(Journey.user_id == current_user.id)
                .order_by(Journey.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    return [JourneyResponse.model_validate(_serialize_journey(j)) for j in results]


@router.post("/journeys", response_model=JourneyResponse, status_code=status.HTTP_201_CREATED)
async def create_journey(
    payload: JourneyCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    train_id = None
    from_station_id = None
    to_station_id = None

    if payload.train_number:
        train = (
            (await db.execute(
                select(Train).where(Train.number == payload.train_number)
            )).scalar_one_or_none()
        )
        if train:
            train_id = train.id

    if payload.from_station_code:
        st = (
            (await db.execute(
                select(Station).where(Station.code == payload.from_station_code.upper())
            )).scalar_one_or_none()
        )
        if st:
            from_station_id = st.id

    if payload.to_station_code:
        st = (
            (await db.execute(
                select(Station).where(Station.code == payload.to_station_code.upper())
            )).scalar_one_or_none()
        )
        if st:
            to_station_id = st.id

    journey = Journey(
        user_id=current_user.id,
        train_id=train_id,
        from_station_id=from_station_id,
        to_station_id=to_station_id,
        travel_date=payload.travel_date,
    )
    db.add(journey)
    await db.commit()
    # Re-query with full eager loading to avoid lazy-load after commit
    journey = (
        (
            await db.execute(
                select(Journey)
                .options(
                    selectinload(Journey.train)
                    .selectinload(Train.source_station),
                    selectinload(Journey.train)
                    .selectinload(Train.destination_station),
                    selectinload(Journey.train)
                    .selectinload(Train.route_stops)
                    .selectinload(RouteStop.station),
                    selectinload(Journey.from_station),
                    selectinload(Journey.to_station),
                )
                .where(Journey.id == journey.id)
            )
        )
        .scalar_one()
    )
    return JourneyResponse.model_validate(_serialize_journey(journey))


@router.patch("/journeys/{journey_id}")
async def update_journey(
    journey_id: int,
    is_active: bool = True,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    journey = (
        (
            await db.execute(
                select(Journey).where(
                    Journey.id == journey_id,
                    Journey.user_id == current_user.id,
                )
            )
        )
        .scalar_one_or_none()
    )
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found")
    journey.is_active = is_active
    await db.commit()
    # Re-query with full eager loading to avoid lazy-load after commit
    journey = (
        (
            await db.execute(
                select(Journey)
                .options(
                    selectinload(Journey.train)
                    .selectinload(Train.source_station),
                    selectinload(Journey.train)
                    .selectinload(Train.destination_station),
                    selectinload(Journey.train)
                    .selectinload(Train.route_stops)
                    .selectinload(RouteStop.station),
                    selectinload(Journey.from_station),
                    selectinload(Journey.to_station),
                )
                .where(Journey.id == journey.id)
            )
        )
        .scalar_one()
    )
    return JourneyResponse.model_validate(_serialize_journey(journey))
