"""Phase 4 tests: Provider integration and train discovery.

Tests provider abstraction, caching, retry logic, and API endpoints.
"""
import pytest
import pytest_asyncio
from datetime import datetime, timezone
from app.services.providers import (
    MockRailwayProvider, RailRadarProvider, ProviderRegistry,
    ProviderError, ProviderTimeout, RateLimitExceeded, ProviderAuthError,
    TrainInfo, StationInfo, TrainRoute, TrainRunningStatus,
)
from app.services.cache import CacheService, provider_cache
from app.services.provider_service import ProviderService, get_provider_service


# ---- Mock Provider Tests ----
class TestMockProvider:
    """Test the mock provider for deterministic testing."""

    @pytest.mark.asyncio
    async def test_health_check(self):
        provider = MockRailwayProvider()
        health = await provider.health_check()
        assert health.status == "healthy"
        assert health.configured is True
        assert health.name == "mock"

    @pytest.mark.asyncio
    async def test_search_trains_by_number(self):
        provider = MockRailwayProvider()
        results = await provider.search_trains("12301")
        assert len(results) >= 1
        assert results[0].number == "12301"
        assert results[0].name == "Howrah Rajdhani"

    @pytest.mark.asyncio
    async def test_search_trains_by_name(self):
        provider = MockRailwayProvider()
        results = await provider.search_trains("Rajdhani")
        assert len(results) >= 1
        assert all("Rajdhani" in r.name for r in results)

    @pytest.mark.asyncio
    async def test_search_trains_no_match(self):
        provider = MockRailwayProvider()
        results = await provider.search_trains("ZZZZZ")
        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_search_stations_by_code(self):
        provider = MockRailwayProvider()
        results = await provider.search_stations("NDLS")
        assert len(results) >= 1
        assert results[0].code == "NDLS"
        assert results[0].name == "New Delhi"

    @pytest.mark.asyncio
    async def test_search_stations_by_name(self):
        provider = MockRailwayProvider()
        results = await provider.search_stations("Mumbai")
        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_get_train_details(self):
        provider = MockRailwayProvider()
        train = await provider.get_train_details("12301")
        assert train is not None
        assert train.number == "12301"
        assert train.source_station_code == "NDLS"
        assert train.destination_station_code == "HWH"

    @pytest.mark.asyncio
    async def test_get_train_details_not_found(self):
        provider = MockRailwayProvider()
        train = await provider.get_train_details("99999")
        assert train is None

    @pytest.mark.asyncio
    async def test_get_train_route(self):
        provider = MockRailwayProvider()
        route = await provider.get_train_route("12301")
        assert route is not None
        assert len(route.stops) >= 2
        assert route.stops[0].station_code == "NDLS"
        assert route.stops[-1].station_code == "HWH"

    @pytest.mark.asyncio
    async def test_get_train_route_not_found(self):
        provider = MockRailwayProvider()
        route = await provider.get_train_route("99999")
        assert route is None

    @pytest.mark.asyncio
    async def test_get_running_status_has_no_live_feed(self):
        """The demo provider must not invent live positions."""
        provider = MockRailwayProvider()
        status = await provider.get_train_running_status("12301")
        assert status is None

    @pytest.mark.asyncio
    async def test_get_running_status_not_found(self):
        provider = MockRailwayProvider()
        status = await provider.get_train_running_status("99999")
        assert status is None


# ---- Cache Tests ----
class TestCacheService:
    """Test caching functionality."""

    @pytest.mark.asyncio
    async def test_set_and_get(self):
        cache = CacheService(default_ttl=60)
        await cache.set("test_key", {"value": 42})
        result = await cache.get("test_key")
        assert result == {"value": 42}

    @pytest.mark.asyncio
    async def test_get_missing_key(self):
        cache = CacheService()
        result = await cache.get("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_expired_entry(self):
        cache = CacheService(default_ttl=1)
        await cache.set("key", "value")
        import asyncio
        await asyncio.sleep(1.1)
        result = await cache.get("key")
        assert result is None

    @pytest.mark.asyncio
    async def test_delete(self):
        cache = CacheService()
        await cache.set("key", "value")
        assert await cache.delete("key") is True
        assert await cache.get("key") is None

    @pytest.mark.asyncio
    async def test_clear(self):
        cache = CacheService()
        await cache.set("a", 1)
        await cache.set("b", 2)
        count = await cache.clear()
        assert count == 2
        assert cache.size == 0

    @pytest.mark.asyncio
    async def test_cache_stats(self):
        cache = CacheService()
        await cache.set("key", "value")
        await cache.get("key")  # hit
        await cache.get("missing")  # miss
        stats = cache.stats
        assert stats.hits == 1
        assert stats.misses == 1
        assert stats.entries == 1


# ---- Provider Service Tests ----
class TestProviderService:
    """Test provider service with caching and retry."""

    @pytest.mark.asyncio
    async def test_search_trains_with_cache(self):
        service = ProviderService(provider=MockRailwayProvider())
        # First call - cache miss
        results1 = await service.search_trains("12301", use_cache=True)
        # Second call - cache hit
        results2 = await service.search_trains("12301", use_cache=True)
        assert len(results1) == len(results2)
        assert results1[0].number == "12301"

    @pytest.mark.asyncio
    async def test_search_trains_no_cache(self):
        service = ProviderService(provider=MockRailwayProvider())
        results = await service.search_trains("12301", use_cache=False)
        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_get_train_details_cached(self):
        service = ProviderService(provider=MockRailwayProvider())
        train1 = await service.get_train_details("12301")
        train2 = await service.get_train_details("12301")
        assert train1.number == train2.number == "12301"

    @pytest.mark.asyncio
    async def test_get_running_status_cached(self):
        """Without a live feed, both calls report no status."""
        service = ProviderService(provider=MockRailwayProvider())
        status1 = await service.get_train_running_status("12301")
        status2 = await service.get_train_running_status("12301")
        assert status1 is None
        assert status2 is None

    @pytest.mark.asyncio
    async def test_health_check(self):
        service = ProviderService(provider=MockRailwayProvider())
        health = await service.health_check()
        assert health.status == "healthy"

    @pytest.mark.asyncio
    async def test_invalidate_cache(self):
        service = ProviderService(provider=MockRailwayProvider())
        await service.get_train_details("12301")
        await service.invalidate_train_cache("12301")
        # Should fetch fresh after invalidation
        train = await service.get_train_details("12301")
        assert train is not None


# ---- API Endpoint Tests ----
@pytest.mark.asyncio
class TestProviderAPI:
    """Test provider API endpoints."""

    @pytest.mark.asyncio
    async def test_provider_health(self, client):
        resp = await client.get("/api/v1/provider/health")
        assert resp.status_code == 200
        data = resp.json()
        assert "providers" in data
        assert "primary" in data
        assert len(data["providers"]) >= 1

    @pytest.mark.asyncio
    async def test_provider_train_search(self, client):
        resp = await client.get("/api/v1/provider/trains/search?q=12301")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        assert data[0]["number"] == "12301"

    @pytest.mark.asyncio
    async def test_provider_train_search_fallback(self, client):
        """Test fallback to local DB when provider returns empty."""
        resp = await client.get("/api/v1/provider/trains/search?q=Rajdhani")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1

    @pytest.mark.asyncio
    async def test_provider_station_search(self, client):
        resp = await client.get("/api/v1/provider/stations/search?q=NDLS")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        assert data[0]["code"] == "NDLS"

    @pytest.mark.asyncio
    async def test_provider_train_details(self, client):
        resp = await client.get("/api/v1/provider/trains/12301")
        assert resp.status_code == 200
        data = resp.json()
        assert data["number"] == "12301"

    @pytest.mark.asyncio
    async def test_provider_train_details_not_found(self, client):
        resp = await client.get("/api/v1/provider/trains/99999")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_provider_train_route(self, client):
        resp = await client.get("/api/v1/provider/trains/12301/route")
        assert resp.status_code == 200
        data = resp.json()
        assert data["train_number"] == "12301"
        assert len(data["stops"]) >= 2

    @pytest.mark.asyncio
    async def test_provider_running_status_unavailable(self, client):
        """The endpoint must say the live status is unavailable, not invent one."""
        resp = await client.get("/api/v1/provider/trains/12301/running-status")
        assert resp.status_code == 404
