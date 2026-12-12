"""Backend test configuration."""
import os

# Must be set before app.core.config is imported. Tests hit one client IP
# hundreds of times, which would trip the production rate limiter.
os.environ.setdefault("APP_ENV", "test")
# Tests drop and recreate tables. Never point that at the development database:
# use a separate file so real accounts and saved data stay intact.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_railsetu.db")
# Tests must never send real email. Force the development code path, even when
# backend/.env points at a live SMTP server. Test expectations (dev_code,
# delivery == "console") depend on it.
os.environ["SMTP_HOST"] = ""
os.environ["SMTP_USER"] = ""
os.environ["SMTP_FROM"] = ""
os.environ["REQUIRE_EMAIL_VERIFICATION"] = "true"
# Railway provider tests assume no live key: they assert the honest
# "unavailable" paths. Real keys belong in manual verification, not in the
# automated suite, and must never be spent by a test run.
os.environ["RAILRADAR_API_KEY"] = ""
os.environ["PNR_API_URL"] = ""
os.environ["PNR_API_KEY"] = ""
os.environ["TAVILY_API_KEY"] = ""
os.environ["OPENROUTER_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["CLOUDFLARE_API_TOKEN"] = ""

import pytest
import pytest_asyncio
import asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import text
from app.main import app
from app.models import init_db, close_db, async_session_factory, Base

pytestmark = pytest.mark.asyncio


async def _drop_all():
    """Drop every table from the metadata for clean test isolation."""
    from app.models.database import engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    """Drop and recreate tables before each test for isolation."""
    await _drop_all()
    await init_db()
    yield
    await close_db()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def auth_client(client):
    """Client with a registered and email-verified user."""
    import time
    from tests.helpers import register_and_verify
    unique = str(int(time.time() * 1000))
    tokens = await register_and_verify(
        client, f"user_{unique}@test.com", f"testuser_{unique}", "test123456"
    )
    client.headers["Authorization"] = f"Bearer {tokens['access_token']}"
    return client


@pytest_asyncio.fixture
async def db_session():
    """Provide a database session for direct DB testing."""
    from app.models import async_session_factory
    async with async_session_factory() as session:
        yield session
        await session.close()
