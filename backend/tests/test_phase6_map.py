"""Phase 6 tests: Unified railway intelligence map.

Tests map data service and API endpoints.
"""
import pytest
import pytest_asyncio
from datetime import datetime, timezone
from app.services.map_service import MapDataService, get_map_service


class TestMapDataService:
    """Test map data service."""

    @pytest.mark.asyncio
    async def test_get_all_stations(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = MapDataService()
        stations = await service.get_all_stations(db_session)
        assert len(stations) > 0
        # Check station structure
        s = stations[0]
        assert "id" in s
        assert "code" in s
        assert "name" in s
        assert "latitude" in s
        assert "longitude" in s
        assert "is_major" in s
        assert "train_count" in s

    @pytest.mark.asyncio
    async def test_get_all_stations_major_only(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = MapDataService()
        stations = await service.get_all_stations(db_session, is_major=True)
        assert all(s["is_major"] for s in stations)

    @pytest.mark.asyncio
    async def test_get_all_trains(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = MapDataService()
        trains = await service.get_all_trains(db_session)
        # Trains may or may not have positions depending on mock provider
        assert isinstance(trains, list)

    @pytest.mark.asyncio
    async def test_get_route_lines(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = MapDataService()
        routes = await service.get_route_lines(db_session)
        assert len(routes) > 0
        r = routes[0]
        assert "train_number" in r
        assert "coordinates" in r
        assert len(r["coordinates"]) >= 2
        assert "color" in r

    @pytest.mark.asyncio
    async def test_get_route_lines_specific_train(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = MapDataService()
        routes = await service.get_route_lines(db_session, "12301")
        assert len(routes) == 1
        assert routes[0]["train_number"] == "12301"

    @pytest.mark.asyncio
    async def test_get_delay_layer(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = MapDataService()
        delays = await service.get_delay_layer(db_session, threshold=15)
        assert isinstance(delays, list)

    @pytest.mark.asyncio
    async def test_get_map_data(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        service = MapDataService()
        data = await service.get_map_data(db_session)
        assert "stations" in data
        assert "trains" in data
        assert "routes" in data
        assert "timestamp" in data


@pytest.mark.asyncio
class TestMapAPI:
    """Test map API endpoints."""

    @pytest.mark.asyncio
    async def test_get_map_data(self, auth_client):
        resp = await auth_client.get("/api/v1/map/data")
        assert resp.status_code == 200
        data = resp.json()
        assert "stations" in data
        assert "trains" in data
        assert "routes" in data

    @pytest.mark.asyncio
    async def test_get_map_stations(self, auth_client):
        resp = await auth_client.get("/api/v1/map/stations")
        assert resp.status_code == 200
        data = resp.json()
        assert "stations" in data

    @pytest.mark.asyncio
    async def test_get_map_trains(self, auth_client):
        resp = await auth_client.get("/api/v1/map/trains")
        assert resp.status_code == 200
        data = resp.json()
        assert "trains" in data

    @pytest.mark.asyncio
    async def test_get_map_routes(self, auth_client):
        resp = await auth_client.get("/api/v1/map/routes")
        assert resp.status_code == 200
        data = resp.json()
        assert "routes" in data

    @pytest.mark.asyncio
    async def test_get_map_routes_specific_train(self, auth_client):
        resp = await auth_client.get("/api/v1/map/routes?train_number=12301")
        assert resp.status_code == 200
        data = resp.json()
        assert "routes" in data

    @pytest.mark.asyncio
    async def test_get_delay_layer(self, auth_client):
        resp = await auth_client.get("/api/v1/map/delay-layer?threshold=15")
        assert resp.status_code == 200
        data = resp.json()
        assert "trains" in data
        assert "threshold" in data

    @pytest.mark.asyncio
    async def test_get_map_data_train_not_found(self, auth_client):
        resp = await auth_client.get("/api/v1/map/data?train_number=99999")
        assert resp.status_code == 404
