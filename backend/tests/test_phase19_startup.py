"""Startup safety checks: production secrets and hot-path indexes."""
import pytest
from sqlalchemy import text

from app.core.config import DEFAULT_JWT_SECRET, settings, validate_production_settings
from app.models.database import ensure_indexes, engine


@pytest.mark.asyncio
async def test_hot_path_indexes_exist():
    """The API's common queries have an index after startup."""
    await ensure_indexes()
    async with engine.connect() as conn:
        rows = await conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='index'")
        )
        names = {r[0] for r in rows}
    for expected in (
        "ix_community_reports_category",
        "ix_notifications_user_read",
        "ix_snapshots_captured_at",
        "ix_journey_history_user_done",
    ):
        assert expected in names, f"missing index {expected}"


def test_production_rejects_default_secret(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "DEBUG", False)
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", DEFAULT_JWT_SECRET)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        validate_production_settings()


def test_production_rejects_debug(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "DEBUG", True)
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "x" * 40)
    with pytest.raises(RuntimeError, match="DEBUG"):
        validate_production_settings()


def test_production_accepts_strong_settings(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "DEBUG", False)
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "s" * 48)
    monkeypatch.setattr(settings, "SHOW_VERIFICATION_CODE", False)
    validate_production_settings()


def test_production_rejects_demo_code_display(monkeypatch):
    """A live site must never show the verification code on the page."""
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "DEBUG", False)
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "s" * 48)
    monkeypatch.setattr(settings, "SHOW_VERIFICATION_CODE", True)
    with pytest.raises(RuntimeError, match="SHOW_VERIFICATION_CODE"):
        validate_production_settings()


def test_development_is_not_restricted(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", DEFAULT_JWT_SECRET)
    validate_production_settings()
