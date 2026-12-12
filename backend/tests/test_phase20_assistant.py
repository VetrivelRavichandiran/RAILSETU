"""Assistant behaviour that needs no provider key."""
import pytest

from app.services.assistant import RailwayAssistantService
from app.services.ai.conversation import ConversationStore


@pytest.mark.asyncio
async def test_chat_unconfigured_returns_notice(client):
    resp = await client.post(
        "/api/v1/assistant/chat",
        json={"message": "Where is train 12951?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["source_info"]["status"] in {"unavailable", "degraded"}
    assert body["source_info"]["provider_configured"] is False
    # The AI notice is always in note. The message is a data-only report when
    # railway data was fetched, or an honest "not available" line.
    note = body["source_info"].get("note") or ""
    assert "GEMINI_API_KEY" in note
    assert body["message"]
    assert body["conversation_id"]
    assert body["intent"]["name"] in {"live_status", "train_info"}


@pytest.mark.asyncio
async def test_chat_rejects_empty_message(client):
    resp = await client.post("/api/v1/assistant/chat", json={"message": ""})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_chat_rejects_very_long_message(client):
    resp = await client.post(
        "/api/v1/assistant/chat", json={"message": "x" * 2001}
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_chat_rejects_unknown_provider_field_key(client):
    resp = await client.post(
        "/api/v1/assistant/chat",
        json={"message": "hello", "provider": "x" * 40},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_tools_are_registered(client):
    resp = await client.get("/api/v1/assistant/tools")
    assert resp.status_code == 200
    names = {t["function"]["name"] for t in resp.json()["tools"]}
    assert {
        "search_trains",
        "get_train_route",
        "simulate_train_delay",
        "check_pnr_status",
        "get_station_details",
    } <= names


@pytest.mark.asyncio
async def test_running_status_tool_is_honest(db_session, monkeypatch):
    """Without a provider the tool must not invent a position."""

    def _no_provider():
        raise RuntimeError("no live provider in this test")

    monkeypatch.setattr(
        "app.services.provider_service.get_provider_service", _no_provider
    )
    service = RailwayAssistantService(openai_api_key=None)
    result = await service._execute_tool(
        db_session, "get_train_running_status", {"train_number": "12951"}
    )
    assert result["data_status"] in {"unavailable", "stored_snapshot", "stale_snapshot"}


@pytest.mark.asyncio
async def test_conversation_history_is_capped():
    store = ConversationStore(max_messages=60)
    conversation = store.create()
    for i in range(80):
        store.append(conversation.id, "user", f"message {i}")
    assert len(store.history(conversation.id)) <= 60
    assert store.get(conversation.id).summary
    context = store.context_messages(conversation.id)
    assert context[0]["role"] == "system"
    assert "summary" in context[0]["content"].lower()


@pytest.mark.asyncio
async def test_status_reports_providers(client):
    resp = await client.get("/api/v1/assistant/status")
    assert resp.status_code == 200
    body = resp.json()
    assert "providers" in body
    assert {p["name"] for p in body["providers"]} >= {
        "gemini",
        "cloudflare",
        "openrouter",
    }
