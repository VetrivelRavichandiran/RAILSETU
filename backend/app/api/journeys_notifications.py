"""Phase 13: Smart Journeys & Notifications API router."""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import (
    get_db, User, Train, Station, RouteStop,
    Journey, JourneyHistory, TrackingSubscription,
    Notification, NotificationPreference,
)
from app.schemas import (
    TrackingSubscriptionCreate, TrackingSubscriptionResponse,
    JourneyHistoryItem, NotificationPreferenceUpdate, NotificationPreferenceResponse,
    NotificationCreate, NotificationResponse, NotificationListResponse,
    NotificationBatchMarkRead, JourneyWithAlertsResponse,
    JourneyResponse, JourneyCreate,
    NotificationCentreResponse,
)
from app.api.dependencies import get_current_user
from app.services import notifications as notif_service
from app.services import journeys as journey_service

router = APIRouter(prefix="/journeys-notifications", tags=["smart journeys & notifications"])


# ---- Serialization helpers ----

def _serialize_station(s: Station | None) -> dict | None:
    if s is None:
        return None
    return {
        "id": s.id, "code": s.code, "name": s.name, "city": s.city,
        "state": s.state, "latitude": s.latitude, "longitude": s.longitude,
        "platform_count": s.platform_count, "is_major": s.is_major,
        "source": s.source.value, "created_at": s.created_at, "updated_at": s.updated_at,
    }


def _serialize_stop(stop: RouteStop) -> dict:
    return {
        "id": stop.id, "station_code": stop.station_code, "station_name": stop.station_name,
        "sequence": stop.sequence, "arrival_time": stop.arrival_time,
        "departure_time": stop.departure_time, "halt_duration_min": stop.halt_duration_min,
        "distance_km": stop.distance_km, "platform": stop.platform,
    }


def _serialize_train(t: Train) -> dict:
    stops = [_serialize_stop(rs) for rs in (t.route_stops or [])]
    return {
        "id": t.id, "number": t.number, "name": t.name, "train_type": t.train_type,
        "source_station": _serialize_station(t.source_station),
        "destination_station": _serialize_station(t.destination_station),
        "days_of_operation": t.days_of_operation, "average_speed": t.average_speed,
        "source": t.source.value, "route_stops": stops,
        "created_at": t.created_at, "updated_at": t.updated_at,
    }


def _serialize_journey(j: Journey) -> dict:
    return {
        "id": j.id,
        "train": _serialize_train(j.train) if j.train else None,
        "from_station": _serialize_station(j.from_station) if j.from_station else None,
        "to_station": _serialize_station(j.to_station) if j.to_station else None,
        "travel_date": j.travel_date, "is_active": j.is_active, "created_at": j.created_at,
    }


def _serialize_subscription(s: TrackingSubscription) -> dict:
    return {
        "id": s.id,
        "train": _serialize_train(s.train) if s.train else None,
        "is_active": s.is_active,
        "last_notified_delay": s.last_notified_delay,
        "created_at": s.created_at, "updated_at": s.updated_at,
    }


def _serialize_history(h: JourneyHistory) -> dict:
    return {
        "id": h.id,
        "train": _serialize_train(h.train) if h.train else None,
        "from_station": _serialize_station(h.from_station) if h.from_station else None,
        "to_station": _serialize_station(h.to_station) if h.to_station else None,
        "travel_date": h.travel_date,
        "actual_arrival": h.actual_arrival,
        "actual_delay_minutes": h.actual_delay_minutes,
        "completed_at": h.completed_at,
    }


def _serialize_notification(n: Notification) -> dict:
    return {
        "id": n.id, "type": n.type, "title": n.title, "message": n.message,
        "is_read": n.is_read,
        "related_train": _serialize_train(n.train) if n.train else None,
        "related_station": _serialize_station(n.related_station) if n.related_station else None,
        "created_at": n.created_at,
    }


def _serialize_pref(p: NotificationPreference) -> dict:
    return {
        "id": p.id, "notification_type": p.notification_type,
        "is_enabled": p.is_enabled, "threshold_minutes": p.threshold_minutes,
        "created_at": p.created_at, "updated_at": p.updated_at,
    }


# ---- Saved Journeys ----

@router.get("/saved", response_model=list[JourneyResponse])
async def list_saved_journeys(
    active_only: bool = True,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List saved journeys for the current user."""
    journeys = await journey_service.get_user_journeys(
        db, current_user.id, active_only=active_only
    )
    return [_serialize_journey(j) for j in journeys]


@router.post("/saved", response_model=JourneyResponse, status_code=status.HTTP_201_CREATED)
async def save_journey(
    payload: JourneyCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Save a new journey."""
    journey = await journey_service.create_saved_journey(
        db,
        current_user.id,
        train_number=payload.train_number,
        from_station_code=payload.from_station_code,
        to_station_code=payload.to_station_code,
        travel_date=payload.travel_date,
    )
    return _serialize_journey(journey)


@router.patch("/saved/{journey_id}")
async def toggle_journey_active(
    journey_id: int,
    is_active: bool = True,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Toggle journey active status."""
    journey = await journey_service.update_journey_active(
        db, current_user.id, journey_id, is_active
    )
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found")
    return _serialize_journey(journey)


@router.post("/saved/{journey_id}/complete")
async def complete_journey(
    journey_id: int,
    delay_minutes: int = 0,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark a journey as complete and add to history."""
    history = await journey_service.complete_journey(
        db, current_user.id, journey_id, delay_minutes
    )
    if not history:
        raise HTTPException(status_code=404, detail="Journey not found")
    return {"status": "ok", "message": "Journey completed and added to history"}


@router.delete("/saved/{journey_id}", status_code=status.HTTP_200_OK)
async def delete_saved_journey(
    journey_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove a saved journey that belongs to the current user."""
    journey = (
        await db.execute(
            select(Journey).where(
                Journey.id == journey_id,
                Journey.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if journey is None:
        raise HTTPException(status_code=404, detail="Journey not found")
    await db.delete(journey)
    await db.commit()
    return {"status": "ok", "message": "Journey removed"}


# ---- Journey History ----

@router.get("/history", response_model=list[JourneyHistoryItem])
async def list_journey_history(
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get journey history for the current user."""
    history = await journey_service.get_journey_history(db, current_user.id, limit)
    return [_serialize_history(h) for h in history]


# ---- Tracking Subscriptions ----

@router.get("/subscriptions", response_model=list[TrackingSubscriptionResponse])
async def list_tracking_subscriptions(
    active_only: bool = True,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List tracking subscriptions for the current user."""
    subs = await journey_service.get_user_subscriptions(db, current_user.id, active_only)
    return [_serialize_subscription(s) for s in subs]


@router.post("/subscribe/{train_id}", response_model=TrackingSubscriptionResponse,
             status_code=status.HTTP_201_CREATED)
async def subscribe_tracking(
    train_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Subscribe to real-time tracking for a train."""
    sub = await journey_service.subscribe_to_tracking(db, current_user.id, train_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Train not found")
    return _serialize_subscription(sub)


@router.delete("/unsubscribe/{train_id}")
async def unsubscribe_tracking(
    train_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Unsubscribe from tracking a train."""
    success = await journey_service.unsubscribe_from_tracking(
        db, current_user.id, train_id
    )
    if not success:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return {"status": "ok", "message": "Unsubscribed from tracking"}


# ---- Notifications ----

@router.get("/notifications", response_model=NotificationListResponse)
async def list_notifications(
    unread_only: bool = False,
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List notifications for the current user."""
    from sqlalchemy import func as sql_func

    query = (
        select(Notification)
        .options(
            selectinload(Notification.train).selectinload(Train.source_station),
            selectinload(Notification.train).selectinload(Train.destination_station),
            selectinload(Notification.train)
            .selectinload(Train.route_stops)
            .selectinload(RouteStop.station),
            selectinload(Notification.related_station),
        )
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    )

    if unread_only:
        query = query.where(Notification.is_read == False)

    results = (await db.execute(query)).scalars().all()
    total = (
        (
            await db.execute(
                select(sql_func.count(Notification.id))
                .where(Notification.user_id == current_user.id)
            )
        )
        .scalar()
        or 0
    )
    unread = await notif_service.get_unread_count(db, current_user.id)

    return {
        "notifications": [_serialize_notification(n) for n in results],
        "total": total,
        "unread_count": unread,
    }


@router.post("/notifications/mark-read")
async def mark_notifications_read(
    payload: NotificationBatchMarkRead,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark specific notifications as read."""
    updated = 0
    for nid in payload.ids:
        notif = (
            await db.execute(
                select(Notification).where(
                    Notification.id == nid,
                    Notification.user_id == current_user.id,
                )
            )
        ).scalar_one_or_none()
        if notif and not notif.is_read:
            notif.is_read = True
            updated += 1
    await db.commit()
    return {"status": "ok", "marked_read": updated}


@router.post("/notifications/mark-all-read")
async def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark all notifications as read."""
    from sqlalchemy import update

    stmt = (
        update(Notification)
        .where(
            Notification.user_id == current_user.id,
            Notification.is_read == False,
        )
        .values(is_read=True)
    )
    result = await db.execute(stmt)
    await db.commit()
    return {"status": "ok", "marked_read": result.rowcount}


@router.get("/notifications/unread-count")
async def get_unread_count(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get unread notification count."""
    count = await notif_service.get_unread_count(db, current_user.id)
    return {"unread_count": count}


# ---- Notification Preferences ----

@router.get("/preferences", response_model=list[NotificationPreferenceResponse])
async def get_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get notification preferences (creates defaults if missing)."""
    prefs = await notif_service.get_user_preferences(db, current_user.id)
    return [_serialize_pref(p) for p in prefs]


@router.patch("/preferences/{notification_type}", response_model=NotificationPreferenceResponse)
async def update_preference(
    notification_type: str,
    payload: NotificationPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update a notification preference."""
    valid_types = {"eta", "delay", "crowd", "community", "system"}
    if notification_type not in valid_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid notification type. Must be one of: {', '.join(valid_types)}",
        )
    pref = await notif_service.update_preference(
        db,
        current_user.id,
        notification_type,
        is_enabled=payload.is_enabled,
        threshold_minutes=payload.threshold_minutes,
    )
    return _serialize_pref(pref)


# ---- Notification Centre (combined view) ----

@router.get("/centre", response_model=NotificationCentreResponse)
async def notification_centre(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a comprehensive notification centre view."""
    # Notifications
    from sqlalchemy import func as sql_func
    notif_results = (
        (
            await db.execute(
                select(Notification)
                .options(
                    selectinload(Notification.train).selectinload(Train.source_station),
                    selectinload(Notification.train).selectinload(Train.destination_station),
                    selectinload(Notification.train)
                    .selectinload(Train.route_stops)
                    .selectinload(RouteStop.station),
                    selectinload(Notification.related_station),
                )
                .where(Notification.user_id == current_user.id)
                .order_by(Notification.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    total_notifs = (
        (
            await db.execute(
                select(sql_func.count(Notification.id))
                .where(Notification.user_id == current_user.id)
            )
        )
        .scalar()
        or 0
    )
    unread = await notif_service.get_unread_count(db, current_user.id)

    # Preferences
    prefs = await notif_service.get_user_preferences(db, current_user.id)

    # Subscriptions
    subs = await journey_service.get_user_subscriptions(db, current_user.id, active_only=True)

    # Recent journeys history
    history = await journey_service.get_journey_history(db, current_user.id, limit=10)

    return {
        "notifications": [_serialize_notification(n) for n in notif_results],
        "total": total_notifs,
        "unread_count": unread,
        "preferences": [_serialize_pref(p) for p in prefs],
        "tracking_subscriptions": [_serialize_subscription(s) for s in subs],
        "recent_journeys": [_serialize_history(h) for h in history],
    }
