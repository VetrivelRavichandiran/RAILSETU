"""Shared helpers for API tests."""
from httpx import AsyncClient


async def register_and_verify(
    client: AsyncClient, email: str, username: str, password: str = "test123456"
) -> dict:
    """Create an account and confirm the emailed code.

    Returns the token response. Fails the test if any step is rejected.
    """
    reg = await client.post("/api/v1/auth/register", json={
        "email": email,
        "username": username,
        "password": password,
    })
    assert reg.status_code == 201, reg.text
    body = reg.json()
    assert body["verification_required"] is True
    code = body.get("dev_code")
    assert code, "Tests need the development verification code"

    verified = await client.post("/api/v1/auth/verify-email", json={
        "email": email,
        "code": code,
    })
    assert verified.status_code == 200, verified.text
    return verified.json()
