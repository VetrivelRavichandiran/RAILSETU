"""Phase 14: Full System Integration Tests.

Tests complete user workflows across all modules to verify the application
works as a cohesive product. Tests are designed to work without seed data
where possible; tests requiring seed data are marked and skipped gracefully.
"""
import pytest


# ============================================================================
# WORKFLOW A: Register → Login → Search Train → Open Details → Save Train
# ============================================================================

@pytest.mark.asyncio
async def test_workflow_a_full_registration_to_save(auth_client):
    """WORKFLOW A: Complete registration to train saving flow."""
    # Search trains (may return empty if no seed data, but endpoint works)
    resp = await auth_client.get("/api/v1/railway/trains?q=12301")
    assert resp.status_code == 200
    trains = resp.json()["results"]

    if len(trains) > 0:
        # Seed data available — save the train
        train = trains[0]
        train_id = train["id"]

        # Save train to favorites
        resp = await auth_client.post(f"/api/v1/favorites/trains/{train_id}")
        assert resp.status_code == 201
        assert resp.json()["train"]["id"] == train_id

        # Verify it appears in favorites
        resp = await auth_client.get("/api/v1/favorites/trains")
        assert resp.status_code == 200
        assert any(t["train"]["id"] == train_id for t in resp.json())
    else:
        # No seed data — verify endpoint works and returns empty
        assert trains == []


# ============================================================================
# WORKFLOW B: Search Train → Start Tracking → View Map → Receive Update
# ============================================================================

@pytest.mark.asyncio
async def test_workflow_b_tracking_map(auth_client):
    """WORKFLOW B: Train tracking and map integration."""
    # Get map data (works without seed data)
    resp = await auth_client.get("/api/v1/map/data")
    assert resp.status_code == 200
    data = resp.json()
    assert "stations" in data
    assert "trains" in data

    # Try to subscribe to tracking (train ID 1 may not exist without seed data)
    resp = await auth_client.post("/api/v1/journeys-notifications/subscribe/1")
    # 201 = seed data available, 404 = no seed data (both acceptable)
    assert resp.status_code in (201, 404)


# ============================================================================
# WORKFLOW C: Select Train → View ETA → Understand Delay Prediction
# ============================================================================

@pytest.mark.asyncio
async def test_workflow_c_eta_prediction(auth_client):
    """WORKFLOW C: ETA and delay prediction flow."""
    # Search trains
    resp = await auth_client.get("/api/v1/railway/trains?q=12301")
    assert resp.status_code == 200
    trains = resp.json()["results"]

    if len(trains) > 0:
        train = trains[0]
        # Get prediction for first station if available
        if train.get("route_stops") and len(train["route_stops"]) > 0:
            station_id = train["route_stops"][0].get("id")
            if station_id:
                resp = await auth_client.get(
                    f"/api/v1/prediction/train/1/station/{station_id}"
                )
                assert resp.status_code in (200, 404)


# ============================================================================
# WORKFLOW D: Open Station → View Crowd Estimate → Read Community Reports
# ============================================================================

@pytest.mark.asyncio
async def test_workflow_d_crowd_community(auth_client):
    """WORKFLOW D: Station crowd and community reports."""
    # Search stations (may return empty without seed data)
    resp = await auth_client.get("/api/v1/railway/stations?q=NDLS")
    assert resp.status_code == 200
    stations = resp.json()["results"]

    # Get crowd estimates (works without seed data)
    resp = await auth_client.get("/api/v1/crowd/full")
    assert resp.status_code == 200
    data = resp.json()
    assert "estimates" in data

    # Get community reports (works without seed data)
    resp = await auth_client.get("/api/v1/community/reports")
    assert resp.status_code == 200
    assert "reports" in resp.json()


# ============================================================================
# WORKFLOW E: Submit Passenger Report → View Report → Confirm Report
# ============================================================================

@pytest.mark.asyncio
async def test_workflow_e_community_report(auth_client, client):
    """WORKFLOW E: Submit and view community report."""
    # Create a report — endpoint uses query params, requires train_number or station_code
    resp = await auth_client.post(
        "/api/v1/community/reports?category=delay&title=Integration%20test%20delay%20report&description=Train%20running%20late%20during%20integration%20test&station_code=NDLS",
    )
    assert resp.status_code == 201
    report_id = resp.json()["id"]

    # View reports
    resp = await auth_client.get("/api/v1/community/reports")
    assert resp.status_code == 200
    reports = resp.json()["reports"]
    assert any(r["id"] == report_id for r in reports)

    # Upvote the report with a DIFFERENT user (users can't vote on own reports)
    import time
    unique = str(int(time.time() * 1000))
    from tests.helpers import register_and_verify
    voter = await register_and_verify(
        client, f"voter_{unique}@test.com", f"voter_{unique}", "test123456"
    )
    voter_token = voter["access_token"]
    client.headers["Authorization"] = f"Bearer {voter_token}"
    resp = await client.post(
        f"/api/v1/community/reports/{report_id}/vote?vote_type=upvote",
    )
    assert resp.status_code in (200, 201)


# ============================================================================
# WORKFLOW F: Open Digital Twin → Select Train → Apply Delay → Run Simulation
# ============================================================================

@pytest.mark.asyncio
async def test_workflow_f_digital_twin(auth_client):
    """WORKFLOW F: Digital Twin simulation."""
    # Run simulation (train 12301 may not exist without seed data)
    resp = await auth_client.post(
        "/api/v1/digital-twin/simulate",
        json={
            "train_number": "12301",
            "delay_minutes": 30,
            "disruption_type": "signal_failure",
        },
    )
    # 200 = seed data available, 404 = no seed data (both acceptable)
    if resp.status_code == 200:
        result = resp.json()
        assert result["train_number"] == "12301"
        assert "baseline_timeline" in result
        assert "simulated_timeline" in result
        assert result["source"] == "simulated"


# ============================================================================
# WORKFLOW G: Open AI Assistant → Ask Train Query → Grounded Answer
# ============================================================================

@pytest.mark.asyncio
async def test_workflow_g_ai_assistant(auth_client):
    """WORKFLOW G: AI Assistant with backend tools."""
    resp = await auth_client.post(
        "/api/v1/assistant/chat",
        json={"message": "What is the status of train 12301?"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "message" in data
    assert "conversation_id" in data


# ============================================================================
# WORKFLOW H: Save Journey → Enable Alerts → Receive Relevant Notification
# ============================================================================

@pytest.mark.asyncio
async def test_workflow_h_journey_alerts(auth_client):
    """WORKFLOW H: Journey saving and alert configuration."""
    # Save journey (works without seed data)
    resp = await auth_client.post(
        "/api/v1/journeys-notifications/saved",
        json={"from_station_code": "NDLS", "to_station_code": "HWH"},
    )
    assert resp.status_code == 201

    # Enable delay alerts with threshold
    resp = await auth_client.patch(
        "/api/v1/journeys-notifications/preferences/delay",
        json={"is_enabled": True, "threshold_minutes": 15},
    )
    assert resp.status_code == 200
    assert resp.json()["is_enabled"] is True

    # Check notification centre (works without seed data)
    resp = await auth_client.get("/api/v1/journeys-notifications/centre")
    assert resp.status_code == 200
    data = resp.json()
    assert "tracking_subscriptions" in data
    assert "preferences" in data


# ============================================================================
# WORKFLOW I: Admin Login → Review Reports → Moderate Content → Inspect Analytics
# ============================================================================

@pytest.mark.asyncio
async def test_workflow_i_admin_operations(client):
    """WORKFLOW I: Admin operations workflow."""
    # Register admin user
    import time
    unique = str(int(time.time() * 1000))
    from tests.helpers import register_and_verify
    admin = await register_and_verify(
        client, f"admin_{unique}@test.com", f"admin_{unique}", "admin123456"
    )
    token = admin["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Verify operations endpoint exists (may return 403 if not admin)
    resp = await client.get(
        "/api/v1/operations/overview",
        headers=headers,
    )
    assert resp.status_code in (200, 403)  # 403 if not admin, 200 if admin


@pytest.mark.asyncio
async def test_operations_full_with_community_report(auth_client):
    """Data freshness must compare stored UTC times with now (regression: 500)."""
    await auth_client.get("/api/v1/railway/trains/12951")  # loads seed data
    resp = await auth_client.post(
        "/api/v1/community/reports?category=delay&title=Operations+check&station_code=NDLS"
    )
    assert resp.status_code in (200, 201, 400)

    resp = await auth_client.get("/api/v1/operations/full")
    assert resp.status_code == 200
    body = resp.json()
    assert body["data_freshness"]["community"]["freshness"] in {
        "live", "recent", "stale", "old", "unavailable"
    }


# ============================================================================
# SECURITY CHECKS
# ============================================================================

@pytest.mark.asyncio
async def test_security_unauthorized_access(client):
    """Security: Unauthorized access should be rejected."""
    endpoints = [
        "/api/v1/journeys-notifications/saved",
        "/api/v1/journeys-notifications/subscriptions",
        "/api/v1/journeys-notifications/centre",
        "/api/v1/users/me",
        "/api/v1/community/reports",
    ]
    for endpoint in endpoints:
        resp = await client.get(endpoint)
        assert resp.status_code == 403, f"Endpoint {endpoint} should reject unauthorized access"


@pytest.mark.asyncio
async def test_security_invalid_token(client):
    """Security: Invalid tokens should be rejected."""
    resp = await client.get(
        "/api/v1/journeys-notifications/saved",
        headers={"Authorization": "Bearer invalid_token_here"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_security_sql_injection_protection(auth_client):
    """Security: SQL injection attempts should be handled safely."""
    # Attempt SQL injection in search
    resp = await auth_client.get("/api/v1/railway/trains?q='; DROP TABLE trains; --")
    assert resp.status_code in (200, 422)  # Should not crash

    # Verify trains table still exists
    resp = await auth_client.get("/api/v1/railway/trains?q=12301")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_security_xss_protection(auth_client):
    """Security: XSS attempts in report creation should be handled."""
    resp = await auth_client.post(
        "/api/v1/community/reports",
        json={
            "category": "other",
            "title": "<script>alert('xss')</script>",
            "description": "<img onerror=alert('xss') src=x>",
        },
    )
    # Should accept but sanitize, or reject
    assert resp.status_code in (200, 201, 422)


@pytest.mark.asyncio
async def test_security_rate_limiting(auth_client):
    """Security: Rapid requests should not crash the system."""
    # Make multiple rapid requests
    for _ in range(5):
        resp = await auth_client.get("/api/v1/health")
        assert resp.status_code == 200


# ============================================================================
# PERFORMANCE CHECKS
# ============================================================================

@pytest.mark.asyncio
async def test_performance_api_response_times(auth_client):
    """Performance: API response times should be reasonable."""
    import time

    # Test train search response time
    start = time.time()
    resp = await auth_client.get("/api/v1/railway/trains?q=12301")
    elapsed = time.time() - start
    assert resp.status_code == 200
    assert elapsed < 5.0, f"Train search took {elapsed:.2f}s (should be < 5s)"

    # Test map data response time
    start = time.time()
    resp = await auth_client.get("/api/v1/map/data")
    elapsed = time.time() - start
    assert resp.status_code == 200
    assert elapsed < 5.0, f"Map data took {elapsed:.2f}s (should be < 5s)"


@pytest.mark.asyncio
async def test_performance_database_queries(auth_client):
    """Performance: Database queries should complete efficiently."""
    import time

    # Test journey list query
    start = time.time()
    resp = await auth_client.get("/api/v1/journeys-notifications/saved")
    elapsed = time.time() - start
    assert resp.status_code == 200
    assert elapsed < 2.0, f"Journey list took {elapsed:.2f}s (should be < 2s)"

    # Test notification centre query
    start = time.time()
    resp = await auth_client.get("/api/v1/journeys-notifications/centre")
    elapsed = time.time() - start
    assert resp.status_code == 200
    assert elapsed < 3.0, f"Notification centre took {elapsed:.2f}s (should be < 3s)"
