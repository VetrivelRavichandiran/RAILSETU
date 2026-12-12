"""User profile and account management endpoints."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import (
    get_db, User, FavoriteTrain, FavoriteStation, Journey, Notification, Train, RouteStop, Station,
)
from app.core.security import verify_password, hash_password
from app.schemas import UserResponse, UserProfileUpdate, PasswordChange, DashboardResponse, FavoriteTrainResponse, FavoriteStationResponse, JourneyResponse
from app.api.dependencies import get_current_user

router = APIRouter(prefix="/users", tags=["users"])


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


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Get current user profile."""
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update user profile."""
    if payload.full_name is not None:
        current_user.full_name = payload.full_name
    if payload.email is not None and payload.email != current_user.email:
        existing = (
            (await db.execute(select(User).where(User.email == payload.email, User.id != current_user.id)))
            .scalar_one_or_none()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already in use",
            )
        current_user.email = payload.email
    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.post("/change-password")
async def change_password(
    payload: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Change password."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    current_user.hashed_password = hash_password(payload.new_password)
    await db.commit()
    return {"status": "ok", "message": "Password updated"}


@router.get("/dashboard", response_model=DashboardResponse)
async def get_dashboard(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get user dashboard with favorites, recent journeys, notifications."""
    fav_trains = (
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
                .limit(10)
            )
        )
        .scalars()
        .all()
    )
    fav_stations = (
        (
            await db.execute(
                select(FavoriteStation)
                .options(selectinload(FavoriteStation.station))
                .where(FavoriteStation.user_id == current_user.id)
                .order_by(FavoriteStation.created_at.desc())
                .limit(10)
            )
        )
        .scalars()
        .all()
    )
    recent_journeys = (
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
                .limit(10)
            )
        )
        .scalars()
        .all()
    )
    unread = (
        (
            await db.execute(
                select(func.count(Notification.id)).where(
                    Notification.user_id == current_user.id,
                    Notification.is_read == False,
                )
            )
        )
        .scalar_one()
    )
    return DashboardResponse(
        user=UserResponse.model_validate(current_user),
        favorite_trains=[FavoriteTrainResponse.model_validate(_serialize_favorite_train(ft)) for ft in fav_trains],
        favorite_stations=[FavoriteStationResponse.model_validate(_serialize_favorite_station(fs)) for fs in fav_stations],
        recent_journeys=[JourneyResponse.model_validate(_serialize_journey(j)) for j in recent_journeys],
        unread_notifications=unread,
    )
