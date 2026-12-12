"""Phase 13 tests — Smart Journeys & Notifications.

Tests work without seed data by using manual journeys (no train/station codes).
"""
import pytest


@pytest.mark.asyncio
async def test_save_manual_journey(auth_client):
    """Test saving a manual journey (no train/station codes)."""
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/saved",
        json={"from_station_code": "NDLS", "to_station_code": "HWH"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["is_active"] is True
    # Stations may not exist in test DB, so from/to can be None
    assert data["from_station"] is None or data["from_station"]["code"] == "NDLS"


@pytest.mark.asyncio
async def test_save_journey_with_train(auth_client):
    """Test saving a journey with train number (works if seed data loaded)."""
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/saved",
        json={"train_number": "12301"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_list_saved_journeys(auth_client):
    """Test listing saved journeys."""
    # Save a journey first
    await auth_client.post(
        "/api/v1/journeys-notifications/saved",
        json={"from_station_code": "NDLS"},
    )
    # List journeys
    resp = await auth_client.get("/api/v1/journeys-notifications/saved")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_toggle_journey_active(auth_client):
    """Test toggling journey active status."""
    # Save journey
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/saved",
        json={"from_station_code": "NDLS"},
    )
    journey_id = resp.json()["id"]

    # Toggle to inactive
    resp = await auth_client.patch(
        f"/api/v1/journeys-notifications/saved/{journey_id}?is_active=false",
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False

    # Toggle back to active
    resp = await auth_client.patch(
        f"/api/v1/journeys-notifications/saved/{journey_id}?is_active=true",
    )
    assert resp.json()["is_active"] is True


@pytest.mark.asyncio
async def test_complete_journey(auth_client):
    """Test completing a journey."""
    # Save journey
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/saved",
        json={"from_station_code": "NDLS"},
    )
    journey_id = resp.json()["id"]

    # Complete journey
    resp = await auth_client.post(
        f"/api/v1/journeys-notifications/saved/{journey_id}/complete",
    )
    assert resp.status_code == 200

    # Check history
    resp = await auth_client.get("/api/v1/journeys-notifications/history")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


@pytest.mark.asyncio
async def test_tracking_subscription_nonexistent_train(auth_client):
    """Test tracking subscription with non-existent train returns 404."""
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/subscribe/99999",
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_notification_preferences(auth_client):
    """Test notification preferences."""
    # Get preferences (creates defaults)
    resp = await auth_client.get("/api/v1/journeys-notifications/preferences")
    assert resp.status_code == 200
    prefs = resp.json()
    assert len(prefs) == 5  # eta, delay, crowd, community, system

    # Update a preference
    resp = await auth_client.patch(
        "/api/v1/journeys-notifications/preferences/delay",
        json={"is_enabled": True, "threshold_minutes": 30},
    )
    assert resp.status_code == 200
    assert resp.json()["threshold_minutes"] == 30


@pytest.mark.asyncio
async def test_notifications_list(auth_client):
    """Test notification list operations."""
    # List notifications
    resp = await auth_client.get("/api/v1/journeys-notifications/notifications")
    assert resp.status_code == 200
    data = resp.json()
    assert "notifications" in data
    assert "unread_count" in data

    # Get unread count
    resp = await auth_client.get("/api/v1/journeys-notifications/notifications/unread-count")
    assert resp.status_code == 200
    assert "unread_count" in resp.json()


@pytest.mark.asyncio
async def test_mark_notifications_read(auth_client):
    """Test marking specific notifications as read."""
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/notifications/mark-read",
        json={"ids": []},
    )
    assert resp.status_code == 200
    assert "marked_read" in resp.json()


@pytest.mark.asyncio
async def test_mark_all_read(auth_client):
    """Test marking all notifications as read."""
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/notifications/mark-all-read",
    )
    assert resp.status_code == 200
    assert "marked_read" in resp.json()


@pytest.mark.asyncio
async def test_notification_centre(auth_client):
    """Test notification centre combined view."""
    resp = await auth_client.get("/api/v1/journeys-notifications/centre")
    assert resp.status_code == 200
    data = resp.json()
    assert "notifications" in data
    assert "preferences" in data
    assert "tracking_subscriptions" in data
    assert "recent_journeys" in data


@pytest.mark.asyncio
async def test_unauthorized_access(client):
    """Test that unauthorized access is rejected."""
    resp = await client.get(
        "/api/v1/journeys-notifications/saved",
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_invalid_notification_type(auth_client):
    """Test that invalid notification type is rejected."""
    resp = await auth_client.patch(
        "/api/v1/journeys-notifications/preferences/invalid_type",
        json={"is_enabled": True},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_delete_saved_journey(auth_client):
    """A saved journey can be removed, and a second removal answers 404."""
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/saved",
        json={"from_station_code": "NDLS"},
    )
    assert resp.status_code == 201
    journey_id = resp.json()["id"]

    resp = await auth_client.delete(
        f"/api/v1/journeys-notifications/saved/{journey_id}"
    )
    assert resp.status_code == 200

    resp = await auth_client.get("/api/v1/journeys-notifications/saved")
    assert all(j["id"] != journey_id for j in resp.json())

    resp = await auth_client.delete(
        f"/api/v1/journeys-notifications/saved/{journey_id}"
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_journey_requires_sign_in(client):
    resp = await client.delete("/api/v1/journeys-notifications/saved/1")
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_journey_history(auth_client):
    """Test journey history retrieval."""
    # Complete a journey first
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/saved",
        json={"from_station_code": "NDLS"},
    )
    journey_id = resp.json()["id"]
    await auth_client.post(
        f"/api/v1/journeys-notifications/saved/{journey_id}/complete",
    )

    # Get history
    resp = await auth_client.get("/api/v1/journeys-notifications/history")
    assert resp.status_code == 200
    history = resp.json()
    assert len(history) >= 1
    assert history[0]["actual_delay_minutes"] == 0


@pytest.mark.asyncio
async def test_journey_history_with_train_route(auth_client):
    """History must serialize the train and its stops (regression: 500 error)."""
    await auth_client.get("/api/v1/railway/trains/12951")  # loads seed data
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/saved",
        json={"train_number": "12951"},
    )
    assert resp.status_code == 201
    journey_id = resp.json()["id"]
    assert resp.json()["train"]["number"] == "12951"

    await auth_client.post(
        f"/api/v1/journeys-notifications/saved/{journey_id}/complete"
    )
    resp = await auth_client.get("/api/v1/journeys-notifications/history")
    assert resp.status_code == 200
    history = resp.json()
    assert history[0]["train"]["number"] == "12951"
    assert len(history[0]["train"]["route_stops"]) > 0


@pytest.mark.asyncio
async def test_notifications_with_train(auth_client, db_session):
    """A notification with a train must serialize without a lazy load error."""
    from sqlalchemy import select
    from app.models import Notification, Train

    await auth_client.get("/api/v1/railway/trains/12951")  # loads seed data
    me = (await auth_client.get("/api/v1/users/me")).json()
    train = (
        await db_session.execute(select(Train).where(Train.number == "12951"))
    ).scalar_one()
    db_session.add(
        Notification(
            user_id=me["id"],
            type="delay",
            title="Train 12951 is late",
            message="45 minutes late",
            related_train_id=train.id,
        )
    )
    await db_session.commit()

    resp = await auth_client.get("/api/v1/journeys-notifications/notifications")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 1
    assert body["notifications"][0]["related_train"]["route_stops"]

    resp = await auth_client.get("/api/v1/journeys-notifications/centre")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_update_preference_threshold(auth_client):
    """Test updating preference threshold."""
    for threshold in [5, 10, 15, 30, 60]:
        resp = await auth_client.patch(
            f"/api/v1/journeys-notifications/preferences/eta",
            json={"threshold_minutes": threshold},
        )
        assert resp.status_code == 200
        assert resp.json()["threshold_minutes"] == threshold


@pytest.mark.asyncio
async def test_disable_enable_preference(auth_client):
    """Test disabling and re-enabling a preference."""
    # Disable
    resp = await auth_client.patch(
        "/api/v1/journeys-notifications/preferences/crowd",
        json={"is_enabled": False},
    )
    assert resp.status_code == 200
    assert resp.json()["is_enabled"] is False

    # Re-enable
    resp = await auth_client.patch(
        "/api/v1/journeys-notifications/preferences/crowd",
        json={"is_enabled": True},
    )
    assert resp.status_code == 200
    assert resp.json()["is_enabled"] is True
