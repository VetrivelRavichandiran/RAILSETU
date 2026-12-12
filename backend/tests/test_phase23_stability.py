"""Regression tests for the final stabilization pass.

Covers the Tamil ticket-status misroute, follow-up entity reuse and the
no-provider clarification. These use no external service.
"""
import pytest

from app.services.ai.intent import detect_intent
from app.services.assistant import RailwayAssistantService


class _DisabledOrchestrator:
    """A deterministic, offline orchestrator for chat tests."""

    enabled = False
    configured_providers: list = []

    @staticmethod
    def primary():
        return None


def _service_without_ai() -> RailwayAssistantService:
    return RailwayAssistantService(orchestrator=_DisabledOrchestrator())


@pytest.mark.parametrize(
    ("query", "language"),
    [
        ("என் டிக்கெட் நிலை என்ன?", "ta"),
        ("ನನ್ನ ಟಿಕೆಟ್ ಸ್ಥಿತಿ ಏನು?", "kn"),
        ("నా టికెట్ స్థితి ఏమిటి?", "te"),
        ("मेरी टिकट स्थिति क्या है?", "hi"),
        ("Check my ticket status", "en"),
    ],
)
def test_ticket_status_is_a_pnr_question(query, language):
    """A ticket-status phrase must not fall to live_status via the word status."""
    intent = detect_intent(query)
    assert intent.name == "pnr"
    assert intent.language == language
    assert intent.pnr is None


def test_live_status_is_not_changed_by_the_ticket_rule():
    intent = detect_intent("Where is train 12627 now?")
    assert intent.name == "live_status"
    assert intent.train_number == "12627"


@pytest.mark.asyncio
async def test_follow_up_reuses_the_train_number(db_session, monkeypatch):
    service = _service_without_ai()
    calls = []

    async def fake_execute(db, name, arguments):
        calls.append((name, arguments))
        return {"status": "No live data", "data_status": "unavailable"}

    monkeypatch.setattr(service, "_execute_tool", fake_execute)

    first = await service.chat(db_session, "Where is train 12627 now?")
    second = await service.chat(
        db_session, "Is it late?", first["conversation_id"]
    )

    assert calls[0] == ("get_train_running_status", {"train_number": "12627"})
    assert calls[-1] == ("get_train_running_status", {"train_number": "12627"})
    assert second["intent"]["entities"]["train_number"] == "12627"
    assert second["intent"]["name"] == "live_status"


@pytest.mark.asyncio
async def test_follow_up_does_not_leak_a_number_into_a_new_topic(
    db_session, monkeypatch
):
    service = _service_without_ai()

    async def fake_execute(db, name, arguments):
        return {"status": "No live data", "data_status": "unavailable"}

    monkeypatch.setattr(service, "_execute_tool", fake_execute)
    first = await service.chat(db_session, "Where is train 12627 now?")
    result = await service.chat(
        db_session,
        "What is the refund rule for a cancelled ticket?",
        first["conversation_id"],
    )
    assert result["intent"]["name"] == "railway_rules"
    assert result["tools_used"] == []


@pytest.mark.asyncio
async def test_a_new_conversation_does_not_reuse_a_train_number(db_session):
    service = _service_without_ai()
    first = await service.chat(db_session, "Where is train 12627 now?")
    assert first["conversation_id"]

    result = await service.chat(db_session, "Is it late?")
    assert result["intent"]["entities"]["train_number"] is None
    assert "train number" in result["message"].lower()


@pytest.mark.asyncio
async def test_missing_pnr_gets_a_clarification_without_ai(db_session):
    service = _service_without_ai()
    result = await service.chat(db_session, "Check my PNR")
    assert result["intent"]["name"] == "pnr"
    assert "10-digit" in result["message"]
    assert result["tools_used"] == []
