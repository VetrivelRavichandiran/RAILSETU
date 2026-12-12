"""Regression tests for data honesty, PNR handling and token uniqueness."""
import pytest


@pytest.mark.asyncio
async def test_login_twice_same_second_unique_refresh(client):
    """Two logins in one second must not collide on the refresh token row."""
    from tests.helpers import register_and_verify
    payload = {"email": "collide@test.com", "username": "collideuser", "password": "password123"}
    await register_and_verify(client, payload["email"], payload["username"], payload["password"])
    first = await client.post("/api/v1/auth/login", json={
        "email": payload["email"], "password": payload["password"],
    })
    second = await client.post("/api/v1/auth/login", json={
        "email": payload["email"], "password": payload["password"],
    })
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["refresh_token"] != second.json()["refresh_token"]


@pytest.mark.asyncio
async def test_pnr_rejects_bad_format(client):
    resp = await client.get("/api/v1/pnr/12345")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_pnr_without_provider_is_honest(client):
    resp = await client.get("/api/v1/pnr/1234567890")
    assert resp.status_code == 503
    assert "not configured" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_trains_between_stations(client):
    resp = await client.get("/api/v1/railway/trains-between?from_code=NDLS&to_code=HWH")
    assert resp.status_code == 200
    data = resp.json()
    assert data["from"]["code"] == "NDLS"
    assert data["to"]["code"] == "HWH"
    assert data["total"] >= 1
    first = data["results"][0]
    assert first["time_source"] == "timetable"
    assert first["duration_minutes"] is None or first["duration_minutes"] > 0


@pytest.mark.asyncio
async def test_trains_between_unknown_station(client):
    resp = await client.get("/api/v1/railway/trains-between?from_code=ZZZZ&to_code=HWH")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_trains_between_same_station(client):
    resp = await client.get("/api/v1/railway/trains-between?from_code=NDLS&to_code=NDLS")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_tracking_reports_unavailable_without_provider(auth_client):
    resp = await auth_client.get("/api/v1/tracking/12301")
    assert resp.status_code == 200
    data = resp.json()
    assert data["data_status"] == "unavailable"
    assert data["current_status"] == "unknown"
    assert data["notice"]


@pytest.mark.asyncio
async def test_security_headers_present(client):
    resp = await client.get("/api/v1/health")
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
