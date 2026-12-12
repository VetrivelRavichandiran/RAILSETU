"""Authentication API tests."""
import pytest

from tests.helpers import register_and_verify


@pytest.mark.asyncio
async def test_register_sends_code_and_issues_no_tokens(client):
    import time
    unique = str(int(time.time() * 1000000))
    resp = await client.post("/api/v1/auth/register", json={
        "email": f"new_{unique}@test.com",
        "username": f"newuser_{unique}",
        "password": "password123",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["verification_required"] is True
    assert "access_token" not in data
    assert data["delivery"] == "console"
    assert len(data["dev_code"]) == 6


@pytest.mark.asyncio
async def test_register_then_verify_issues_tokens(client):
    tokens = await register_and_verify(client, "verified@test.com", "verifieduser", "password123")
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["user"]["role"] == "passenger"
    assert tokens["user"]["email"] == "verified@test.com"


@pytest.mark.asyncio
async def test_login_before_verification_is_refused(client):
    await client.post("/api/v1/auth/register", json={
        "email": "pending@test.com",
        "username": "pendinguser",
        "password": "password123",
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": "pending@test.com",
        "password": "password123",
    })
    assert resp.status_code == 403
    assert "not verified" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_verify_with_wrong_code_counts_attempt(client):
    await client.post("/api/v1/auth/register", json={
        "email": "wrongcode@test.com",
        "username": "wrongcodeuser",
        "password": "password123",
    })
    resp = await client.post("/api/v1/auth/verify-email", json={
        "email": "wrongcode@test.com",
        "code": "000000",
    })
    assert resp.status_code == 400
    assert "not correct" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_resend_verification_has_cooldown(client):
    await client.post("/api/v1/auth/register", json={
        "email": "resend@test.com",
        "username": "resenduser",
        "password": "password123",
    })
    resp = await client.post("/api/v1/auth/resend-verification", json={
        "email": "resend@test.com",
    })
    assert resp.status_code == 429
    assert "wait" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_verify_rejects_bad_code_format(client):
    resp = await client.post("/api/v1/auth/verify-email", json={
        "email": "someone@test.com",
        "code": "12ab",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_duplicate(client):
    await client.post("/api/v1/auth/register", json={
        "email": "dup@test.com",
        "username": "dupuser",
        "password": "password123",
    })
    resp = await client.post("/api/v1/auth/register", json={
        "email": "dup@test.com",
        "username": "otheruser",
        "password": "password123",
    })
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_register_invalid(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "invalid",
        "username": "ab",
        "password": "123",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_login(client):
    await register_and_verify(client, "login@test.com", "loginuser", "password123")
    resp = await client.post("/api/v1/auth/login", json={
        "email": "login@test.com",
        "password": "password123",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_login_invalid(client):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "login@test.com",
        "password": "wrongpassword",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_forgot_password_unknown_email_is_generic(client):
    resp = await client.post("/api/v1/auth/forgot-password", json={"email": "nobody@test.com"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["delivery"] == "none"
    assert body["dev_code"] is None
    assert "if an account exists" in body["message"].lower()


@pytest.mark.asyncio
async def test_reset_password_flow(client):
    await register_and_verify(client, "reset@test.com", "resetuser", "oldpassword1")

    forgot = await client.post("/api/v1/auth/forgot-password", json={"email": "reset@test.com"})
    assert forgot.status_code == 200
    code = forgot.json()["dev_code"]
    assert code and len(code) == 6

    wrong = await client.post("/api/v1/auth/reset-password", json={
        "email": "reset@test.com",
        "code": "000000" if code != "000000" else "111111",
        "new_password": "newpassword1",
    })
    assert wrong.status_code == 400

    reset = await client.post("/api/v1/auth/reset-password", json={
        "email": "reset@test.com",
        "code": code,
        "new_password": "newpassword1",
    })
    assert reset.status_code == 200

    old = await client.post("/api/v1/auth/login", json={
        "email": "reset@test.com", "password": "oldpassword1",
    })
    assert old.status_code == 401

    new = await client.post("/api/v1/auth/login", json={
        "email": "reset@test.com", "password": "newpassword1",
    })
    assert new.status_code == 200

    reused = await client.post("/api/v1/auth/reset-password", json={
        "email": "reset@test.com", "code": code, "new_password": "another123",
    })
    assert reused.status_code == 400


@pytest.mark.asyncio
async def test_reset_password_rejects_short_password(client):
    resp = await client.post("/api/v1/auth/reset-password", json={
        "email": "reset@test.com", "code": "123456", "new_password": "123",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_me(auth_client):
    resp = await auth_client.get("/api/v1/users/me")
    assert resp.status_code == 200
    assert "username" in resp.json()


@pytest.mark.asyncio
async def test_unauthorized(client):
    resp = await client.get("/api/v1/users/me")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_dashboard(auth_client):
    resp = await auth_client.get("/api/v1/users/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert "user" in data
    assert "favorite_trains" in data
    assert "favorite_stations" in data
    assert "recent_journeys" in data
    assert "unread_notifications" in data


@pytest.mark.asyncio
async def test_profile_update(auth_client):
    resp = await auth_client.patch("/api/v1/users/me", json={
        "full_name": "Updated Name",
    })
    assert resp.status_code == 200
    assert resp.json()["full_name"] == "Updated Name"
