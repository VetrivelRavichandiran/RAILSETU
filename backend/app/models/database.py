"""Async database engine and session management."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings


# asyncpg does not accept every libpq URL parameter. A hosted Postgres
# (Neon, Supabase, Render) hands out a string with `sslmode` and often
# `channel_binding`; asyncpg only knows `ssl`. Clean the string up so a copied
# URL works without hand editing.
_LIBPQ_TO_ASYNCPG = {"sslmode": "ssl"}
_DROP_PARAMS = {"channel_binding"}


def normalize_database_url(url: str) -> str:
    """Return a URL the asyncpg driver can use."""
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://"):]

    if not url.startswith("postgresql+asyncpg://"):
        return url

    parts = urlsplit(url)
    if not parts.query:
        return url

    cleaned: list[tuple[str, str]] = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        lowered = key.lower()
        if lowered in _DROP_PARAMS:
            continue
        cleaned.append((_LIBPQ_TO_ASYNCPG.get(lowered, key), value))

    return urlunsplit(parts._replace(query=urlencode(cleaned)))


engine = create_async_engine(
    normalize_database_url(settings.DATABASE_URL),
    echo=settings.DEBUG,
    future=True,
    pool_pre_ping=True,
    pool_recycle=300,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# Indexes for the queries the API runs most often. They are created with
# IF NOT EXISTS so an existing database is never rebuilt or lost.
HOT_PATH_INDEXES = (
    "CREATE INDEX IF NOT EXISTS ix_community_reports_category ON community_reports (category)",
    "CREATE INDEX IF NOT EXISTS ix_community_reports_created_at ON community_reports (created_at)",
    "CREATE INDEX IF NOT EXISTS ix_reports_expiry ON community_reports (is_expired, expires_at)",
    "CREATE INDEX IF NOT EXISTS ix_notifications_user_read ON notifications (user_id, is_read, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_snapshots_captured_at ON train_status_snapshots (captured_at)",
    "CREATE INDEX IF NOT EXISTS ix_predictions_train_created ON predictions (train_id, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_journey_history_user_done ON journey_history (user_id, completed_at)",
    "CREATE INDEX IF NOT EXISTS ix_refresh_tokens_user ON refresh_tokens (user_id)",
    "CREATE INDEX IF NOT EXISTS ix_route_stops_train_sequence ON route_stops (train_id, sequence)",
)


async def ensure_indexes() -> None:
    """Add missing hot-path indexes. Safe to run on every start."""
    async with engine.begin() as conn:
        for statement in HOT_PATH_INDEXES:
            await conn.execute(text(statement))


async def init_db() -> None:
    """Create all tables and add missing indexes. For production use Alembic migrations."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await ensure_indexes()


async def close_db() -> None:
    await engine.dispose()
