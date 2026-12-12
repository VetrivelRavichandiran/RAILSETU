"""Integration tests for the RailRadar HTTP contract and PNR routing.

No network calls: a MockTransport serves captured response envelopes.
"""
import httpx
import pytest

# The PNR endpoint delegates to this service; patch the service HTTP client.
from app.services import pnr_service as pnr_api
from app.core.config import settings
from app.services.providers import (
    ProviderAuthError,
    ProviderError,
    RailRadarProvider,
)


def _provider(handler) -> RailRadarProvider:
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport, base_url="https://api.railradar.in")
    return RailRadarProvider(
        api_key="test-key", base_url="https://api.railradar.in", client=client
    )


def _envelope(data):
    return {"success": True, "data": data, "meta": {"source": "test"}}


TRAIN_SEARCH = _envelope([
    {
        "number": "12952",
        "name": "New Delhi - Mumbai Central Tejas Rajdhani Express",
        "source": "NDLS",
        "dest": "MMCT",
        "destination": "Mumbai Central",
        "type": None,
        "runDays": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
    }
])

STATION_SEARCH = _envelope([
    {"code": "NDLS", "name": "New Delhi", "city": None, "isActive": True,
     "lat": 28.64177, "lng": 77.22027, "haltCount": 387}
])

LIVE = _envelope({
    "trainNumber": "12919",
    "status": "running",
    "isLive": True,
    "delayMinutes": 7,
    "lastUpdatedAt": "2026-11-02T14:01:51+05:30",
    "previousHalt": {"stationCode": "DWX", "stationName": "Dewas"},
    "nextHalt": {"stationCode": "MKC", "stationName": "Maksi Jn"},
    "currentLocation": {"stationCode": "UJN", "status": "at-station", "speedKmh": 0},
    "route": [{"stationCode": "UJN", "lat": 23.17, "lng": 75.79}],
})

SCHEDULE = _envelope({
    "train": {
        "number": "12919",
        "name": "Malwa SF Express",
        "type": "Superfast Express",
        "source": {"code": "DADN", "name": "Dr. Ambedkar Nagar"},
        "destination": {"code": "SVDK", "name": "Shri Mata Vaishno Devi Katra"},
        "runDays": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
        "avgSpeed": 57.2,
    },
    "route": [
        {"sequence": 1, "station": {"code": "DADN", "name": "Dr. Ambedkar Nagar"},
         "departure": "11:50", "departureDay": 1, "platform": "3", "distance": 0},
        {"sequence": 7, "station": {"code": "INDB", "name": "Indore Jn"},
         "arrival": "12:05", "arrivalDay": 1, "departure": "12:15", "departureDay": 1,
         "platform": "4", "distance": 21.1},
    ],
})


@pytest.mark.asyncio
async def test_search_trains_uses_lookup_endpoint():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json=TRAIN_SEARCH)

    provider = _provider(handler)
    results = await provider.search_trains("Rajdhani")
    await provider.close()

    assert seen["path"] == "/v1/lookup/search/trains"
    assert seen["auth"] == "Bearer test-key"
    assert results[0].number == "12952"
    assert results[0].source_station_code == "NDLS"
    assert results[0].destination_station_code == "MMCT"
    assert results[0].days_of_operation == "MTWTFSS"


@pytest.mark.asyncio
async def test_search_stations_parses_coordinates():
    provider = _provider(lambda request: httpx.Response(200, json=STATION_SEARCH))
    results = await provider.search_stations("NDLS")
    await provider.close()

    assert results[0].code == "NDLS"
    assert results[0].latitude == pytest.approx(28.64177)
    assert results[0].longitude == pytest.approx(77.22027)
    assert results[0].is_major is True


@pytest.mark.asyncio
async def test_running_status_maps_live_fields():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["params"] = dict(request.url.params)
        return httpx.Response(200, json=LIVE)

    provider = _provider(handler)
    status = await provider.get_train_running_status("12919")
    await provider.close()

    assert seen["path"] == "/v1/trains/12919/live"
    assert seen["params"]["includeCoordinates"] == "true"
    assert status.current_station_code == "UJN"
    assert status.previous_station_code == "DWX"
    assert status.next_station_code == "MKC"
    assert status.delay_minutes == 7
    assert status.is_live is True
    assert status.latitude == pytest.approx(23.17)
    assert status.source_timestamp is not None


@pytest.mark.asyncio
async def test_running_status_marks_estimated_position_not_live():
    payload = _envelope({
        "trainNumber": "12919",
        "status": "running",
        "isLive": False,
        "delayMinutes": 0,
        "currentLocation": {"stationCode": "UJN", "status": "at-station"},
    })
    provider = _provider(lambda request: httpx.Response(200, json=payload))
    status = await provider.get_train_running_status("12919")
    await provider.close()

    assert status.is_live is False


@pytest.mark.asyncio
async def test_route_times_and_halt_are_parsed():
    provider = _provider(lambda request: httpx.Response(200, json=SCHEDULE))
    route = await provider.get_train_route("12919")
    await provider.close()

    assert route.train_name == "Malwa SF Express"
    first, second = route.stops
    assert first.departure_time.hour == 11
    assert second.arrival_time.hour == 12
    assert second.halt_duration_min == 10
    assert second.platform == "4"


@pytest.mark.asyncio
async def test_missing_train_returns_none():
    provider = _provider(lambda request: httpx.Response(404, json={"success": False}))
    assert await provider.get_train_details("99999") is None
    assert await provider.get_train_route("99999") is None
    assert await provider.get_train_running_status("99999") is None
    await provider.close()


@pytest.mark.asyncio
async def test_bad_key_raises_auth_error():
    provider = _provider(
        lambda request: httpx.Response(401, json={"success": False, "error": {"message": "Invalid key"}})
    )
    with pytest.raises(ProviderAuthError):
        await provider.search_stations("NDLS")
    await provider.close()


@pytest.mark.asyncio
async def test_server_error_raises_provider_error():
    provider = _provider(lambda request: httpx.Response(500, json={"success": False}))
    with pytest.raises(ProviderError):
        await provider.search_trains("Rajdhani")
    await provider.close()


# ---- PNR routing ----
def _pnr_client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), timeout=5.0)


@pytest.mark.asyncio
async def test_pnr_uses_railradar_when_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "PNR_API_URL", "")
    monkeypatch.setattr(settings, "PNR_API_KEY", "")
    monkeypatch.setattr(settings, "RAILRADAR_API_KEY", "test-key")
    monkeypatch.setattr(settings, "RAILRADAR_BASE_URL", "https://api.railradar.in")

    body = _envelope({
        "pnrNumber": "1234567890",
        "train": {"number": "12951", "name": "Rajdhani Express"},
        "journey": {"date": "2026-12-08", "class": "3A", "quota": "GN"},
        "passengers": [{"passengerNumber": 1, "currentStatus": "CNF", "coach": "B4"}],
    })

    def fake_client():
        return _pnr_client(lambda request: httpx.Response(200, json=body))

    monkeypatch.setattr(pnr_api, "_client", fake_client)

    resp = await client.get("/api/v1/pnr/1234567890")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["source"] == "railradar"
    assert payload["data"]["train"]["number"] == "12951"
    assert payload["data"]["passengers"][0]["coach"] == "B4"


@pytest.mark.asyncio
async def test_pnr_provider_auth_error_is_reported(client, monkeypatch):
    monkeypatch.setattr(settings, "PNR_API_URL", "")
    monkeypatch.setattr(settings, "PNR_API_KEY", "")
    monkeypatch.setattr(settings, "RAILRADAR_API_KEY", "bad-key")

    def fake_client():
        return _pnr_client(lambda request: httpx.Response(401, json={"success": False}))

    monkeypatch.setattr(pnr_api, "_client", fake_client)

    resp = await client.get("/api/v1/pnr/1234567890")
    assert resp.status_code == 502
    assert "key" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_tracking_survives_provider_failure(client, monkeypatch):
    """A provider outage must not turn the tracking page into a 500."""
    from app.services import tracking as tracking_module

    class BrokenProvider:
        async def get_train_running_status(self, train_number):
            raise ProviderError("RailRadar rejected the API key")

    manager = tracking_module.get_tracking_manager()
    monkeypatch.setattr(manager, "_last_status", {})
    monkeypatch.setattr(tracking_module, "get_provider_service", lambda: BrokenProvider())

    resp = await client.get("/api/v1/tracking/12301")
    assert resp.status_code == 200
    data = resp.json()
    assert data["data_status"] == "unavailable"
    assert data["current_status"] == "unknown"


@pytest.mark.asyncio
async def test_tracking_reports_estimate_not_live_when_provider_says_so(client, monkeypatch):
    """An estimated provider position must not be labelled live."""
    from app.services.tracking import get_tracking_manager
    from app.services.providers import TrainRunningStatus

    async def fake_status(train_number):
        return TrainRunningStatus(
            train_number=train_number, status="moving", current_station_code="NDLS",
            delay_minutes=3, provider="railradar", is_live=False,
        )

    manager = get_tracking_manager()
    monkeypatch.setattr(manager, "get_current_status", fake_status)

    resp = await client.get("/api/v1/tracking/12301")
    assert resp.status_code == 200
    data = resp.json()
    assert data["data_status"] == "unavailable"
    assert "estimated" in data["notice"].lower()
