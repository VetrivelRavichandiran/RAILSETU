"""Phase 8 tests: CrowdSense - Passenger demand and crowd intelligence.

Tests crowd estimation, reports, forecasts, hotspots, and API endpoints.
"""
import pytest
import pytest_asyncio
from datetime import datetime, timezone
from app.services.crowd import CrowdSenseService, get_crowd_service


class TestCrowdSenseService:
    """Test the CrowdSense service."""

    @pytest.mark.asyncio
    async def test_estimate_train_crowd(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = CrowdSenseService()
        estimate = await service.estimate_train_crowd(db_session, "12301")
        assert estimate is not None
        assert estimate["entity_type"] == "train"
        assert estimate["entity_id"] == "12301"
        assert estimate["crowd_level"] in ("low", "moderate", "high", "very_high", "unknown")
        assert 0 <= estimate["crowd_score"] <= 100
        assert estimate["is_estimated"] is True
        assert estimate["is_verified"] is False
        assert "methodology" in estimate

    @pytest.mark.asyncio
    async def test_estimate_train_crowd_not_found(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = CrowdSenseService()
        estimate = await service.estimate_train_crowd(db_session, "99999")
        assert estimate is None

    @pytest.mark.asyncio
    async def test_estimate_station_crowd(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = CrowdSenseService()
        estimate = await service.estimate_station_crowd(db_session, "NDLS")
        assert estimate is not None
        assert estimate["entity_type"] == "station"
        assert estimate["entity_id"] == "NDLS"
        assert estimate["crowd_level"] in ("low", "moderate", "high", "very_high", "unknown")
        assert 0 <= estimate["crowd_score"] <= 100

    @pytest.mark.asyncio
    async def test_estimate_station_crowd_not_found(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = CrowdSenseService()
        estimate = await service.estimate_station_crowd(db_session, "ZZZZZ")
        assert estimate is None

    @pytest.mark.asyncio
    async def test_crowd_reports_empty(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = CrowdSenseService()
        reports = await service.get_crowd_reports(db_session)
        assert isinstance(reports, list)

    @pytest.mark.asyncio
    async def test_crowd_forecast(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = CrowdSenseService()
        forecast = await service.get_crowd_forecast(db_session, "train", "12301")
        assert forecast is not None
        assert len(forecast["forecast_hours"]) == 24
        assert "peak_hours" in forecast
        assert forecast["entity_type"] == "train"

    @pytest.mark.asyncio
    async def test_crowd_hotspots(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = CrowdSenseService()
        hotspots = await service.get_crowd_hotspots(db_session, limit=5)
        assert isinstance(hotspots, list)
        for h in hotspots:
            assert "station_code" in h
            assert "crowd_score" in h
            assert "latitude" in h
            assert "longitude" in h

    @pytest.mark.asyncio
    async def test_crowd_alerts(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = CrowdSenseService()
        alerts = await service.get_crowd_alerts(db_session, limit=5)
        assert isinstance(alerts, list)

    @pytest.mark.asyncio
    async def test_full_crowd_sense(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = CrowdSenseService()
        result = await service.get_full_crowd_sense(db_session)
        assert "estimates" in result
        assert "reports" in result
        assert "hotspots" in result
        assert "alerts" in result
        assert "data_limitations" in result
        assert len(result["data_limitations"]) > 0

    @pytest.mark.asyncio
    async def test_score_to_level(self):
        assert CrowdSenseService._score_to_level(0.1) == "low"
        assert CrowdSenseService._score_to_level(0.35) == "moderate"
        assert CrowdSenseService._score_to_level(0.6) == "high"
        assert CrowdSenseService._score_to_level(0.9) == "very_high"

    @pytest.mark.asyncio
    async def test_crowd_caching(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = CrowdSenseService()
        e1 = await service.estimate_train_crowd(db_session, "12301")
        e2 = await service.estimate_train_crowd(db_session, "12301")
        assert e1["crowd_score"] == e2["crowd_score"]


@pytest.mark.asyncio
class TestCrowdAPI:
    """Test CrowdSense API endpoints."""

    @pytest.mark.asyncio
    async def test_train_crowd(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/train/12301")
        assert resp.status_code == 200
        data = resp.json()
        assert data["entity_type"] == "train"
        assert data["entity_id"] == "12301"
        assert "crowd_level" in data
        assert "crowd_score" in data

    @pytest.mark.asyncio
    async def test_train_crowd_not_found(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/train/99999")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_station_crowd(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/station/NDLS")
        assert resp.status_code == 200
        data = resp.json()
        assert data["entity_type"] == "station"
        assert data["entity_id"] == "NDLS"

    @pytest.mark.asyncio
    async def test_station_crowd_not_found(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/station/ZZZZZ")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_crowd_reports(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/reports")
        assert resp.status_code == 200
        data = resp.json()
        assert "reports" in data
        assert "count" in data

    @pytest.mark.asyncio
    async def test_crowd_forecast(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/forecast/train/12301")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["forecast_hours"]) == 24
        assert "peak_hours" in data

    @pytest.mark.asyncio
    async def test_crowd_forecast_invalid_type(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/forecast/invalid/12301")
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_crowd_hotspots(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/hotspots?limit=5")
        assert resp.status_code == 200
        data = resp.json()
        assert "hotspots" in data
        assert "count" in data

    @pytest.mark.asyncio
    async def test_crowd_alerts(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/alerts?limit=5")
        assert resp.status_code == 200
        data = resp.json()
        assert "alerts" in data
        assert "count" in data

    @pytest.mark.asyncio
    async def test_full_crowd_sense(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/full")
        assert resp.status_code == 200
        data = resp.json()
        assert "estimates" in data
        assert "reports" in data
        assert "hotspots" in data
        assert "alerts" in data
        assert "data_limitations" in data

    @pytest.mark.asyncio
    async def test_full_crowd_sense_with_train(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/full?train_number=12301")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["estimates"]) >= 1
        assert data["estimates"][0]["entity_id"] == "12301"

    @pytest.mark.asyncio
    async def test_full_crowd_sense_with_station(self, auth_client):
        resp = await auth_client.get("/api/v1/crowd/full?station_code=NDLS")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["estimates"]) >= 1
        assert data["estimates"][0]["entity_id"] == "NDLS"
