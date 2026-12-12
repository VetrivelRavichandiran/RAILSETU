"""Notification service for Phase 13 — Smart Journeys & Notifications.

Handles notification creation, deduplication, preference checking,
and WebSocket delivery coordination.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional
import hashlib
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import (
    Notification, NotificationPreference, NotificationLog,
    TrackingSubscription, Train, Station, User, JourneyHistory,
    TrainStatusSnapshot, DataSource,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _make_dedup_key(user_id: int, ntype: str, train_id: Optional[int],
                    station_id: Optional[int], title: str) -> str:
    """Create a deterministic deduplication key for notifications."""
    raw = f"{user_id}:{ntype}:{train_id or 0}:{station_id or 0}:{title}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


async def check_preference(
    db: AsyncSession,
    user_id: int,
    notification_type: str,
) -> tuple[bool, int]:
    """Check if a notification type is enabled for a user.

    Returns (is_enabled, threshold_minutes). Defaults to enabled with 15min threshold.
    """
    pref = (
        await db.execute(
            select(NotificationPreference)
            .where(
                NotificationPreference.user_id == user_id,
                NotificationPreference.notification_type == notification_type,
            )
        )
    ).scalar_one_or_none()

    if pref is None:
        # Default preference
        return True, 15
    return pref.is_enabled, pref.threshold_minutes


async def should_send_notification(
    db: AsyncSession,
    user_id: int,
    ntype: str,
    train_id: Optional[int],
    station_id: Optional[int],
    title: str,
    window_minutes: int = 30,
) -> bool:
    """Check if a notification should be sent (deduplication + preference)."""
    # Check preference
    is_enabled, _ = await check_preference(db, user_id, ntype)
    if not is_enabled:
        return False

    # Check deduplication window
    dedup_key = _make_dedup_key(user_id, ntype, train_id, station_id, title)
    cutoff = utcnow() - timedelta(minutes=window_minutes)

    recent = (
        await db.execute(
            select(NotificationLog)
            .where(
                NotificationLog.user_id == user_id,
                NotificationLog.dedup_key == dedup_key,
                NotificationLog.sent_at >= cutoff,
            )
        )
    ).scalar_one_or_none()

    if recent:
        return False
    return True


async def create_notification(
    db: AsyncSession,
    user_id: int,
    ntype: str,
    title: str,
    message: Optional[str] = None,
    train_id: Optional[int] = None,
    station_id: Optional[int] = None,
    skip_dedup: bool = False,
) -> Optional[Notification]:
    """Create a notification for a user if it passes deduplication checks."""
    if not skip_dedup:
        should = await should_send_notification(
            db, user_id, ntype, train_id, station_id, title
        )
        if not should:
            return None

    notification = Notification(
        user_id=user_id,
        type=ntype,
        title=title,
        message=message,
        related_train_id=train_id,
        related_station_id=station_id,
        is_read=False,
    )
    db.add(notification)

    # Log for deduplication
    dedup_key = _make_dedup_key(user_id, ntype, train_id, station_id, title)
    log = NotificationLog(
        user_id=user_id,
        type=ntype,
        title=title,
        message=message,
        related_train_id=train_id,
        related_station_id=station_id,
        dedup_key=dedup_key,
        is_sent=True,
    )
    db.add(log)

    await db.flush()
    return notification


async def create_eta_alert(
    db: AsyncSession,
    user_id: int,
    train: Train,
    eta: datetime,
    delay_minutes: int,
    station_code: str,
    station_name: str,
) -> Optional[Notification]:
    """Create an ETA alert for a tracked journey."""
    is_enabled, threshold = await check_preference(db, user_id, "eta")
    if not is_enabled:
        return None

    if delay_minutes < threshold:
        return None

    title = f"Train {train.number} Delayed"
    message = (
        f"Your train {train.number} ({train.name}) is predicted to arrive at "
        f"{station_name} ({station_code}) at {eta.strftime('%H:%M')} — "
        f"approximately {delay_minutes} minutes late."
    )
    return await create_notification(
        db, user_id, "eta", title, message,
        train_id=train.id, station_id=None,
    )


async def create_delay_alert(
    db: AsyncSession,
    user_id: int,
    train: Train,
    delay_minutes: int,
    current_station: Optional[Station] = None,
) -> Optional[Notification]:
    """Create a delay alert when delay crosses threshold."""
    is_enabled, threshold = await check_preference(db, user_id, "delay")
    if not is_enabled:
        return None

    if delay_minutes < threshold:
        return None

    station_text = ""
    if current_station:
        station_text = f" at {current_station.name} ({current_station.code})"

    title = f"Significant Delay: Train {train.number}"
    message = (
        f"Train {train.number} ({train.name}) is now running "
        f"{delay_minutes} minutes late{station_text}."
    )
    return await create_notification(
        db, user_id, "delay", title, message, train_id=train.id,
    )


async def create_crowd_alert(
    db: AsyncSession,
    user_id: int,
    station: Station,
    crowd_level: str,
    crowd_score: float,
) -> Optional[Notification]:
    """Create a crowd alert for a subscribed station."""
    is_enabled, _ = await check_preference(db, user_id, "crowd")
    if not is_enabled:
        return None

    if crowd_level in ("low", "moderate"):
        return None

    title = f"High Crowd at {station.name}"
    message = (
        f"Current crowd level at {station.name} ({station.code}) is {crowd_level.upper()} "
        f"(score: {crowd_score:.0f}/100). Consider alternative timing."
    )
    return await create_notification(
        db, user_id, "crowd", title, message, station_id=station.id,
    )


async def create_community_alert(
    db: AsyncSession,
    user_id: int,
    report_title: str,
    train_number: Optional[str] = None,
    station_code: Optional[str] = None,
) -> Optional[Notification]:
    """Create a community disruption alert."""
    is_enabled, _ = await check_preference(db, user_id, "community")
    if not is_enabled:
        return None

    title = f"Community Alert: {report_title[:80]}"
    message = "A new community report has been confirmed for your tracked route."
    train_id = None
    station_id = None

    if train_number:
        train = (
            await db.execute(select(Train).where(Train.number == train_number))
        ).scalar_one_or_none()
        if train:
            train_id = train.id

    if station_code:
        station = (
            await db.execute(select(Station).where(Station.code == station_code))
        ).scalar_one_or_none()
        if station:
            station_id = station.id

    return await create_notification(
        db, user_id, "community", title, message,
        train_id=train_id, station_id=station_id,
    )


async def get_unread_count(db: AsyncSession, user_id: int) -> int:
    """Get count of unread notifications for a user."""
    result = (
        await db.execute(
            select(func.count(Notification.id))
            .where(
                Notification.user_id == user_id,
                Notification.is_read == False,
            )
        )
    )
    return result.scalar() or 0


async def get_user_preferences(
    db: AsyncSession, user_id: int
) -> list[NotificationPreference]:
    """Get all notification preferences for a user, creating defaults if missing."""
    existing = (
        (
            await db.execute(
                select(NotificationPreference)
                .where(NotificationPreference.user_id == user_id)
            )
        )
        .scalars()
        .all()
    )

    # Create defaults for missing types
    default_types = ["eta", "delay", "crowd", "community", "system"]
    existing_types = {p.notification_type for p in existing}

    for ntype in default_types:
        if ntype not in existing_types:
            pref = NotificationPreference(
                user_id=user_id,
                notification_type=ntype,
                is_enabled=True,
                threshold_minutes=15,
            )
            db.add(pref)
            existing = list(existing) + [pref]

    if existing:
        await db.commit()
        # Re-query
        existing = (
            (
                await db.execute(
                    select(NotificationPreference)
                    .where(NotificationPreference.user_id == user_id)
                )
            )
            .scalars()
            .all()
        )

    return existing


async def update_preference(
    db: AsyncSession,
    user_id: int,
    notification_type: str,
    is_enabled: Optional[bool] = None,
    threshold_minutes: Optional[int] = None,
) -> Optional[NotificationPreference]:
    """Update a notification preference for a user."""
    pref = (
        await db.execute(
            select(NotificationPreference)
            .where(
                NotificationPreference.user_id == user_id,
                NotificationPreference.notification_type == notification_type,
            )
        )
    ).scalar_one_or_none()

    if pref is None:
        pref = NotificationPreference(
            user_id=user_id,
            notification_type=notification_type,
            is_enabled=True if is_enabled is None else is_enabled,
            threshold_minutes=15 if threshold_minutes is None else threshold_minutes,
        )
        db.add(pref)
    else:
        if is_enabled is not None:
            pref.is_enabled = is_enabled
        if threshold_minutes is not None:
            pref.threshold_minutes = threshold_minutes

    await db.commit()
    return pref
