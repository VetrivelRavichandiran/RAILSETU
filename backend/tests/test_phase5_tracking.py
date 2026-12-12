"""Phase 5 tests: Real-time train tracking.

Tests tracking service, WebSocket handling, and timeline generation.
"""
import pytest
import pytest_asyncio
from datetime import datetime, timezone
from app.services.providers import MockRailwayProvider, TrainRunningStatus
from app.services.tracking import TrackingManager, get_tracking_manager


class TestTrackingManager:
    """Test the tracking manager service."""

    @pytest.mark.asyncio
    async def test_get_current_status_without_provider(self):
        """Without a live provider the tracker must report no status, not fake one."""
        manager = TrackingManager()
        status = await manager.get_current_status("12301")
        assert status is None

    @pytest.mark.asyncio
    async def test_get_current_status_not_found(self):
        manager = TrackingManager()
        status = await manager.get_current_status("99999")
        assert status is None

    @pytest.mark.asyncio
    async def test_tracking_timeline(self, db_session):
        """Test timeline generation with seed data."""
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        manager = TrackingManager()
        timeline = await manager.get_tracking_timeline("12301", db_session)
        assert timeline is not None
        assert timeline["train_number"] == "12301"
        assert "train_name" in timeline
        assert "current_status" in timeline
        assert "delay_minutes" in timeline
        assert "route_progress" in timeline
        assert "total_stops" in timeline
        assert timeline["data_status"] == "unavailable"
        assert timeline["notice"]

    @pytest.mark.asyncio
    async def test_tracking_timeline_not_found(self, db_session):
        manager = TrackingManager()
        timeline = await manager.get_tracking_timeline("99999", db_session)
        assert timeline == {}

    @pytest.mark.asyncio
    async def test_stop_all(self):
        manager = TrackingManager()
        # Should not raise even with no active tasks
        await manager.stop_all()


@pytest.mark.asyncio
class TestTrackingAPI:
    """Test tracking API endpoints."""

    @pytest.mark.asyncio
    async def test_get_train_tracking(self, auth_client):
        resp = await auth_client.get("/api/v1/tracking/12301")
        assert resp.status_code == 200
        data = resp.json()
        assert data["train_number"] == "12301"
        assert "train_name" in data
        assert "route_progress" in data

    @pytest.mark.asyncio
    async def test_get_train_tracking_not_found(self, auth_client):
        resp = await auth_client.get("/api/v1/tracking/99999")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_get_train_status_unavailable(self, auth_client):
        """No live feed is configured, so the status endpoint says so."""
        resp = await auth_client.get("/api/v1/tracking/12301/status")
        assert resp.status_code == 404
        assert "not available" in resp.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_get_train_snapshots(self, auth_client):
        resp = await auth_client.get("/api/v1/tracking/12301/snapshots")
        assert resp.status_code == 200
        data = resp.json()
        assert data["train_number"] == "12301"
        assert "snapshots" in data

    @pytest.mark.asyncio
    async def test_get_train_snapshots_not_found(self, auth_client):
        resp = await auth_client.get("/api/v1/tracking/99999/snapshots")
        assert resp.status_code == 404
