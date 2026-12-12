"""Journey management service for Phase 13 — Smart Journeys & Notifications.

Handles saved journeys, tracking subscriptions, journey history,
and alert configuration.
"""
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import (
    Journey, JourneyHistory, TrackingSubscription, Train, Station,
    RouteStop, User,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---- Saved Journeys ----

async def create_saved_journey(
    db: AsyncSession,
    user_id: int,
    train_number: Optional[str] = None,
    from_station_code: Optional[str] = None,
    to_station_code: Optional[str] = None,
    travel_date: Optional[datetime] = None,
) -> Journey:
    """Create a saved journey for a user."""
    train_id = None
    from_station_id = None
    to_station_id = None

    if train_number:
        train = (
            await db.execute(
                select(Train).where(Train.number == train_number.upper())
            )
        ).scalar_one_or_none()
        if train:
            train_id = train.id

    if from_station_code:
        st = (
            await db.execute(
                select(Station).where(Station.code == from_station_code.upper())
            )
        ).scalar_one_or_none()
        if st:
            from_station_id = st.id

    if to_station_code:
        st = (
            await db.execute(
                select(Station).where(Station.code == to_station_code.upper())
            )
        ).scalar_one_or_none()
        if st:
            to_station_id = st.id

    journey = Journey(
        user_id=user_id,
        train_id=train_id,
        from_station_id=from_station_id,
        to_station_id=to_station_id,
        travel_date=travel_date,
        is_active=True,
    )
    db.add(journey)
    await db.commit()

    # Re-query with full loading
    journey = (
        await db.execute(
            select(Journey)
            .options(
                selectinload(Journey.train).selectinload(Train.source_station),
                selectinload(Journey.train).selectinload(Train.destination_station),
                selectinload(Journey.train)
                .selectinload(Train.route_stops)
                .selectinload(RouteStop.station),
                selectinload(Journey.from_station),
                selectinload(Journey.to_station),
            )
            .where(Journey.id == journey.id)
        )
    ).scalar_one()
    return journey


async def get_user_journeys(
    db: AsyncSession,
    user_id: int,
    active_only: bool = True,
    limit: int = 50,
) -> list[Journey]:
    """Get saved journeys for a user."""
    query = (
        select(Journey)
        .options(
            selectinload(Journey.train).selectinload(Train.source_station),
            selectinload(Journey.train).selectinload(Train.destination_station),
            selectinload(Journey.train)
            .selectinload(Train.route_stops)
            .selectinload(RouteStop.station),
            selectinload(Journey.from_station),
            selectinload(Journey.to_station),
        )
        .where(Journey.user_id == user_id)
        .order_by(Journey.created_at.desc())
        .limit(limit)
    )

    if active_only:
        query = query.where(Journey.is_active == True)

    results = (await db.execute(query)).scalars().all()
    return list(results)


async def update_journey_active(
    db: AsyncSession,
    user_id: int,
    journey_id: int,
    is_active: bool,
) -> Optional[Journey]:
    """Update journey active status."""
    journey = (
        await db.execute(
            select(Journey)
            .where(
                Journey.id == journey_id,
                Journey.user_id == user_id,
            )
        )
    ).scalar_one_or_none()

    if journey:
        journey.is_active = is_active
        await db.commit()
        # Re-query
        journey = (
            await db.execute(
                select(Journey)
                .options(
                    selectinload(Journey.train).selectinload(Train.source_station),
                    selectinload(Journey.train).selectinload(Train.destination_station),
                    selectinload(Journey.train)
                    .selectinload(Train.route_stops)
                    .selectinload(RouteStop.station),
                    selectinload(Journey.from_station),
                    selectinload(Journey.to_station),
                )
                .where(Journey.id == journey_id)
            )
        ).scalar_one_or_none()
    return journey


async def complete_journey(
    db: AsyncSession,
    user_id: int,
    journey_id: int,
    actual_delay_minutes: int = 0,
) -> Optional[JourneyHistory]:
    """Mark a journey as complete and add to history."""
    journey = (
        await db.execute(
            select(Journey)
            .where(
                Journey.id == journey_id,
                Journey.user_id == user_id,
            )
        )
    ).scalar_one_or_none()

    if not journey:
        return None

    # Deactivate the journey
    journey.is_active = False

    # Create history entry
    history = JourneyHistory(
        user_id=user_id,
        train_id=journey.train_id,
        from_station_id=journey.from_station_id,
        to_station_id=journey.to_station_id,
        travel_date=journey.travel_date,
        actual_delay_minutes=actual_delay_minutes,
        completed_at=utcnow(),
    )
    db.add(history)
    await db.commit()
    return history


# ---- Tracking Subscriptions ----

async def subscribe_to_tracking(
    db: AsyncSession,
    user_id: int,
    train_id: int,
) -> Optional[TrackingSubscription]:
    """Subscribe a user to real-time tracking for a train."""
    train = (
        await db.execute(select(Train).where(Train.id == train_id))
    ).scalar_one_or_none()
    if not train:
        return None

    existing = (
        await db.execute(
            select(TrackingSubscription)
            .where(
                TrackingSubscription.user_id == user_id,
                TrackingSubscription.train_id == train_id,
            )
        )
    ).scalar_one_or_none()

    if existing:
        existing.is_active = True
        await db.commit()
        return (
            await db.execute(
                select(TrackingSubscription)
                .options(
                    selectinload(TrackingSubscription.train)
                    .selectinload(Train.source_station),
                    selectinload(TrackingSubscription.train)
                    .selectinload(Train.destination_station),
                    selectinload(TrackingSubscription.train)
                    .selectinload(Train.route_stops)
                    .selectinload(RouteStop.station),
                )
                .where(TrackingSubscription.id == existing.id)
            )
        ).scalar_one()

    sub = TrackingSubscription(
        user_id=user_id,
        train_id=train_id,
        is_active=True,
        last_notified_delay=0,
    )
    db.add(sub)
    await db.commit()

    return (
        await db.execute(
            select(TrackingSubscription)
            .options(
                selectinload(TrackingSubscription.train)
                .selectinload(Train.source_station),
                selectinload(TrackingSubscription.train)
                .selectinload(Train.destination_station),
                selectinload(TrackingSubscription.train)
                .selectinload(Train.route_stops)
                .selectinload(RouteStop.station),
            )
            .where(TrackingSubscription.id == sub.id)
        )
    ).scalar_one()


async def unsubscribe_from_tracking(
    db: AsyncSession,
    user_id: int,
    train_id: int,
) -> bool:
    """Unsubscribe a user from tracking a train."""
    sub = (
        await db.execute(
            select(TrackingSubscription)
            .where(
                TrackingSubscription.user_id == user_id,
                TrackingSubscription.train_id == train_id,
            )
        )
    ).scalar_one_or_none()

    if not sub:
        return False

    sub.is_active = False
    await db.commit()
    return True


async def get_user_subscriptions(
    db: AsyncSession,
    user_id: int,
    active_only: bool = True,
) -> list[TrackingSubscription]:
    """Get tracking subscriptions for a user."""
    query = (
        select(TrackingSubscription)
        .options(
            selectinload(TrackingSubscription.train)
            .selectinload(Train.source_station),
            selectinload(TrackingSubscription.train)
            .selectinload(Train.destination_station),
            selectinload(TrackingSubscription.train)
            .selectinload(Train.route_stops)
            .selectinload(RouteStop.station),
        )
        .where(TrackingSubscription.user_id == user_id)
        .order_by(TrackingSubscription.created_at.desc())
    )

    if active_only:
        query = query.where(TrackingSubscription.is_active == True)

    results = (await db.execute(query)).scalars().all()
    return list(results)


async def get_active_subscriptions_for_train(
    db: AsyncSession,
    train_id: int,
) -> list[int]:
    """Get user IDs subscribed to a train's tracking."""
    results = (
        await db.execute(
            select(TrackingSubscription.user_id)
            .where(
                TrackingSubscription.train_id == train_id,
                TrackingSubscription.is_active == True,
            )
        )
    ).scalars().all()
    return list(results)


# ---- Journey History ----

async def get_journey_history(
    db: AsyncSession,
    user_id: int,
    limit: int = 20,
) -> list[JourneyHistory]:
    """Get journey history for a user."""
    results = (
        await db.execute(
            select(JourneyHistory)
            .options(
                selectinload(JourneyHistory.train).selectinload(Train.source_station),
                selectinload(JourneyHistory.train).selectinload(Train.destination_station),
                selectinload(JourneyHistory.train)
                .selectinload(Train.route_stops)
                .selectinload(RouteStop.station),
                selectinload(JourneyHistory.from_station),
                selectinload(JourneyHistory.to_station),
            )
            .where(JourneyHistory.user_id == user_id)
            .order_by(JourneyHistory.completed_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return list(results)


async def get_journey_history_count(
    db: AsyncSession,
    user_id: int,
) -> int:
    """Get total journey history count for a user."""
    result = (
        await db.execute(
            select(func.count(JourneyHistory.id))
            .where(JourneyHistory.user_id == user_id)
        )
    )
    return result.scalar() or 0
