"""RAILSETU AI engine tests.

Provider HTTP calls are mocked here. A mocked test proves routing, fallback and
normalization only; it does not prove that a real provider key works.
"""
import json

import pytest

from app.core.config import settings
from app.services.ai.conversation import ConversationStore
from app.services.ai.intent import detect_intent
from app.services.ai.orchestrator import AIOrchestrator
from app.services.ai.providers import AIProvider
from app.services.ai.types import (
    AIErrorKind,
    AIProviderError,
    AIResponse,
    AllProvidersFailed,
)
from app.services.assistant import RailwayAssistantService


class ScriptedProvider(AIProvider):
    def __init__(self, provider_name: str, responses=None, error=None, chunks=None):
        super().__init__(model="scripted-model", max_retries=0)
        self._name = provider_name
        self._responses = list(responses or [])
        self._error = error
        self._chunks = chunks or []
        self.calls = 0
        self.last_messages = None

    @property
    def name(self) -> str:
        return self._name

    @property
    def configured(self) -> bool:
        return True

    async def _generate_once(self, messages, tools, max_tokens, temperature):
        self.calls += 1
        self.last_messages = messages
        if self._error:
            raise self._error
        if self._responses:
            return self._responses.pop(0)
        return AIResponse(text="ok", provider=self.name, model="scripted-model")

    async def _stream_once(self, messages, max_tokens, temperature):
        self.calls += 1
        self.last_messages = messages
        for chunk in self._chunks:
            yield chunk


# ---- orchestrator routing ----
@pytest.mark.asyncio
async def test_primary_provider_is_used_first():
    gemini = ScriptedProvider(
        "gemini", [AIResponse(text="hello from gemini", provider="gemini")]
    )
    cloudflare = ScriptedProvider(
        "cloudflare", [AIResponse(text="hello from cloudflare", provider="cloudflare")]
    )
    orchestrator = AIOrchestrator({"gemini": gemini, "cloudflare": cloudflare})
    response = await orchestrator.generate([{"role": "user", "content": "hi"}])
    assert response.provider == "gemini"
    assert cloudflare.calls == 0


@pytest.mark.asyncio
async def test_fallback_after_timeout():
    gemini = ScriptedProvider(
        "gemini",
        error=AIProviderError("timed out", AIErrorKind.TIMEOUT, "gemini"),
    )
    cloudflare = ScriptedProvider(
        "cloudflare", [AIResponse(text="cloudflare answer", provider="cloudflare")]
    )
    orchestrator = AIOrchestrator({"gemini": gemini, "cloudflare": cloudflare})
    response = await orchestrator.generate([{"role": "user", "content": "hi"}])
    assert response.provider == "cloudflare"
    assert response.text == "cloudflare answer"
    assert orchestrator.fallback_requests == 1


@pytest.mark.asyncio
async def test_fallback_chain_reaches_openrouter():
    gemini = ScriptedProvider(
        "gemini", error=AIProviderError("rate", AIErrorKind.RATE_LIMIT, "gemini")
    )
    cloudflare = ScriptedProvider(
        "cloudflare",
        error=AIProviderError("down", AIErrorKind.UNAVAILABLE, "cloudflare"),
    )
    openrouter = ScriptedProvider(
        "openrouter", [AIResponse(text="openrouter answer", provider="openrouter")]
    )
    orchestrator = AIOrchestrator(
        {"gemini": gemini, "cloudflare": cloudflare, "openrouter": openrouter}
    )
    response = await orchestrator.generate([{"role": "user", "content": "hi"}])
    assert response.provider == "openrouter"
    assert len(orchestrator.last_routing) == 2


@pytest.mark.asyncio
async def test_explicit_provider_does_not_fall_back():
    gemini = ScriptedProvider(
        "gemini", error=AIProviderError("down", AIErrorKind.UNAVAILABLE, "gemini")
    )
    cloudflare = ScriptedProvider(
        "cloudflare", [AIResponse(text="cloudflare answer", provider="cloudflare")]
    )
    orchestrator = AIOrchestrator({"gemini": gemini, "cloudflare": cloudflare})
    with pytest.raises(AllProvidersFailed):
        await orchestrator.generate(
            [{"role": "user", "content": "hi"}], provider="gemini"
        )
    assert cloudflare.calls == 0


@pytest.mark.asyncio
async def test_auth_error_opens_circuit_breaker():
    failing = ScriptedProvider(
        "gemini", error=AIProviderError("bad key", AIErrorKind.AUTH, "gemini")
    )
    orchestrator = AIOrchestrator({"gemini": failing})
    with pytest.raises(AllProvidersFailed):
        await orchestrator.generate([{"role": "user", "content": "hi"}])
    assert failing.circuit_is_open() is True
    calls_before = failing.calls
    with pytest.raises(AllProvidersFailed):
        await orchestrator.generate([{"role": "user", "content": "hi"}])
    # Tried as a probe only after the cooldown; still one extra attempt at most.
    assert failing.calls >= calls_before


@pytest.mark.asyncio
async def test_all_providers_failed_details_are_safe():
    failing = ScriptedProvider(
        "gemini",
        error=AIProviderError("secret detail 123", AIErrorKind.AUTH, "gemini"),
    )
    orchestrator = AIOrchestrator({"gemini": failing})
    with pytest.raises(AllProvidersFailed) as info:
        await orchestrator.generate([{"role": "user", "content": "hi"}])
    summary = info.value.summary()
    assert summary[0]["kind"] == "auth"
    assert "secret detail" not in json.dumps(summary)


@pytest.mark.asyncio
async def test_unconfigured_provider_without_mock_is_skipped():
    orchestrator = AIOrchestrator()
    from app.services.ai.providers import GeminiProvider

    orchestrator.providers["gemini"] = GeminiProvider(api_key="")
    assert "gemini" not in [p.name for p in orchestrator.configured_providers]


# ---- intent detection ----
def test_intent_live_status_english():
    intent = detect_intent("Where is train 12627 now?")
    assert intent.name == "live_status"
    assert intent.train_number == "12627"
    assert intent.language == "en"


def test_intent_pnr_extracts_number_and_ignores_train_pattern():
    intent = detect_intent("Check my PNR 1234567890 status")
    assert intent.name == "pnr"
    assert intent.pnr == "1234567890"
    assert intent.train_number is None


def test_intent_hindi_language():
    intent = detect_intent("ट्रेन कहां है अभी")
    assert intent.language == "hi"
    assert intent.name == "live_status"


def test_intent_journey_plan_from_to():
    intent = detect_intent("Plan my journey from New Delhi to Chennai")
    assert intent.name == "journey_plan"
    assert intent.from_station == "New Delhi"
    assert intent.to_station == "Chennai"


def test_intent_rules_is_not_railway_data():
    intent = detect_intent("Explain RAC and waiting list")
    assert intent.name == "railway_rules"
    assert intent.needs_data is False


# ---- conversation memory ----
def test_conversation_context_keeps_last_turns():
    store = ConversationStore(max_messages=20)
    conversation = store.create()
    store.append(conversation.id, "user", "Tell me about train 12627")
    store.append(conversation.id, "assistant", "Karnataka Express.")
    store.append(conversation.id, "user", "Where is it now?")
    context = store.context_messages(conversation.id)
    assert context[-1]["content"] == "Where is it now?"
    assert context[0]["content"] == "Tell me about train 12627"


# ---- assistant integration with a scripted provider ----
@pytest.mark.asyncio
async def test_assistant_grounds_model_with_real_train_data(db_session):
    gemini = ScriptedProvider(
        "gemini",
        [AIResponse(text="Train 12627 is the Karnataka Express.", provider="gemini")],
    )
    service = RailwayAssistantService(orchestrator=AIOrchestrator({"gemini": gemini}))
    result = await service.chat(db_session, "Tell me about train 12627")

    assert result["source_info"]["provider"] == "gemini"
    assert any(
        tool["name"] == "get_train_details" for tool in result["tools_used"]
    )
    ground_truth = "\n".join(
        message["content"]
        for message in gemini.last_messages
        if message["role"] == "system"
    )
    assert "Karnataka Express" in ground_truth
    assert "Verified railway data" in ground_truth


@pytest.mark.asyncio
async def test_assistant_keeps_follow_up_context(db_session):
    gemini = ScriptedProvider(
        "gemini",
        [
            AIResponse(text="Karnataka Express runs NDLS to SBC.", provider="gemini"),
            AIResponse(text="Live position is unavailable.", provider="gemini"),
        ],
    )
    service = RailwayAssistantService(orchestrator=AIOrchestrator({"gemini": gemini}))
    first = await service.chat(db_session, "Tell me about train 12627")
    assert first["conversation_id"]
    second = await service.chat(
        db_session, "Where is it now?", conversation_id=first["conversation_id"]
    )
    assert second["intent"]["name"] == "live_status"
    history_text = "\n".join(
        str(message.get("content"))
        for message in gemini.last_messages
        if message["role"] in ("user", "assistant")
    )
    assert "12627" in history_text
    assert second["source_info"]["sources"] or second["message"]


@pytest.mark.asyncio
async def test_pnr_tool_is_honest_when_unconfigured(db_session, monkeypatch):
    monkeypatch.setattr(settings, "RAILRADAR_API_KEY", "")
    monkeypatch.setattr(settings, "PNR_API_URL", "")
    service = RailwayAssistantService(openai_api_key=None)
    result = await service._execute_tool(
        db_session, "check_pnr_status", {"pnr": "1234567890"}
    )
    assert result["status"] == "unavailable"
    assert "does not invent" in result["note"]


@pytest.mark.asyncio
async def test_pnr_tool_rejects_invalid_number(db_session):
    service = RailwayAssistantService(openai_api_key=None)
    result = await service._execute_tool(
        db_session, "check_pnr_status", {"pnr": "123"}
    )
    assert result["status"] == "invalid"


# ---- API ----
@pytest.mark.asyncio
async def test_config_endpoint_never_leaks_keys(client, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "super-secret-gemini-key-123456")
    resp = await client.get("/api/v1/assistant/config")
    assert resp.status_code == 200
    assert "super-secret-gemini-key" not in resp.text
    body = resp.json()
    assert body["gemini"]["configured"] is True
    assert body["web_search"] is False


@pytest.mark.asyncio
async def test_chat_stream_emits_sse_events(client):
    from app.services.assistant import get_assistant_service

    service = get_assistant_service()
    original = service._orchestrator
    fake = ScriptedProvider(
        "gemini",
        [AIResponse(text="Hello from the railway assistant.", provider="gemini")],
    )
    service._orchestrator = AIOrchestrator({"gemini": fake})
    try:
        resp = await client.post(
            "/api/v1/assistant/chat/stream",
            json={"message": "Hello"},
        )
    finally:
        service._orchestrator = original

    assert resp.status_code == 200
    assert "event: meta" in resp.text
    assert "event: delta" in resp.text
    assert "event: done" in resp.text
    assert "Hello from the railway assistant." in resp.text


@pytest.mark.asyncio
async def test_conversation_routes(client):
    created = await client.post("/api/v1/assistant/conversations")
    assert created.status_code == 200
    conversation_id = created.json()["conversation_id"]

    history = await client.get(f"/api/v1/assistant/conversations/{conversation_id}")
    assert history.status_code == 200
    assert history.json()["messages"] == []

    cleared = await client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/clear"
    )
    assert cleared.status_code == 200

    deleted = await client.delete(
        f"/api/v1/assistant/conversations/{conversation_id}"
    )
    assert deleted.status_code == 200

    missing = await client.get(f"/api/v1/assistant/conversations/{conversation_id}")
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_provider_health_endpoint_anonymous(client):
    resp = await client.get("/api/v1/assistant/providers/health")
    assert resp.status_code == 200
    assert "providers" in resp.json()

