"""Railway data API tests."""
import pytest


@pytest.mark.asyncio
async def test_search_stations(client):
    resp = await client.get("/api/v1/railway/stations?q=delhi")
    assert resp.status_code == 200
    data = resp.json()
    assert "results" in data
    assert data["total"] >= 1
    assert data["results"][0]["code"] == "NDLS"


@pytest.mark.asyncio
async def test_search_stations_short_code(client):
    """Two letter codes such as SC are real and must not fail validation."""
    resp = await client.get("/api/v1/railway/stations?q=SC")
    assert resp.status_code == 200
    codes = [s["code"] for s in resp.json()["results"]]
    assert "SC" in codes


@pytest.mark.asyncio
async def test_search_stations_no_result(client):
    resp = await client.get("/api/v1/railway/stations?q=zzzzz")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


@pytest.mark.asyncio
async def test_get_station(client):
    resp = await client.get("/api/v1/railway/stations/NDLS")
    assert resp.status_code == 200
    assert resp.json()["code"] == "NDLS"


@pytest.mark.asyncio
async def test_search_trains(client):
    resp = await client.get("/api/v1/railway/trains?q=12301")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    assert data["results"][0]["number"] == "12301"


@pytest.mark.asyncio
async def test_get_train(client):
    resp = await client.get("/api/v1/railway/trains/12301")
    assert resp.status_code == 200
    data = resp.json()
    assert data["number"] == "12301"
    assert len(data["route_stops"]) > 0


@pytest.mark.asyncio
async def test_get_train_not_found(client):
    resp = await client.get("/api/v1/railway/trains/99999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_favorites(auth_client, client):
    # First get a train id from search
    train_resp = await client.get("/api/v1/railway/trains?q=12301")
    train_id = train_resp.json()["results"][0]["id"]
    # Add favorite train
    resp = await auth_client.post(f"/api/v1/favorites/trains/{train_id}")
    assert resp.status_code == 201
    # List favorites
    resp = await auth_client.get("/api/v1/favorites/trains")
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    # Remove favorite
    resp = await auth_client.delete(f"/api/v1/favorites/trains/{train_id}")
    assert resp.status_code == 200
    resp = await auth_client.get("/api/v1/favorites/trains")
    assert len(resp.json()) == 0


@pytest.mark.asyncio
async def test_journeys(auth_client):
    resp = await auth_client.post("/api/v1/favorites/journeys", json={
        "train_number": "12301",
        "from_station_code": "NDLS",
        "to_station_code": "HWH",
    })
    assert resp.status_code == 201
    resp = await auth_client.get("/api/v1/favorites/journeys")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1
