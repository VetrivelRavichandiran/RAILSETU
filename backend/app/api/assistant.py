"""RAILSETU AI assistant endpoints.

All AI traffic is server-side: no provider key or provider error body reaches
the browser. Endpoints:

- GET  /assistant/status              configuration and provider summary
- GET  /assistant/config              non-secret configuration status
- GET  /assistant/providers           provider state and metrics
- GET  /assistant/providers/health    live one-token provider check
- POST /assistant/chat                one chat turn
- POST /assistant/chat/stream         one chat turn as Server-Sent Events
- GET  /assistant/conversations       conversation list for the signed-in user
- POST /assistant/conversations       start a conversation
- GET  /assistant/conversations/{id}  history
- POST /assistant/conversations/{id}/clear  clear messages, keep the id
- DELETE /assistant/conversations/{id}
- GET  /assistant/tools               tool catalogue
"""
from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.security import decode_token
from app.models import User, async_session_factory, get_db
from app.services.assistant import ASSISTANT_TOOLS, get_assistant_service
from app.services.ai.intent import LANGUAGE_NAMES

router = APIRouter(prefix="/assistant", tags=["assistant"])

optional_bearer = HTTPBearer(auto_error=False)


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(optional_bearer),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    """Return the user when a valid token is present; chat also works signed out."""
    if credentials is None:
        return None
    payload = decode_token(credentials.credentials)
    if not payload or payload.get("type") != "access":
        return None
    user_id = payload.get("sub")
    if user_id is None:
        return None
    from sqlalchemy import select

    user = (
        await db.execute(select(User).where(User.id == int(user_id)))
    ).scalar_one_or_none()
    return user if user is not None and user.is_active else None


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = Field(None, max_length=64)
    context: Optional[dict] = None
    provider: Optional[str] = Field(
        None,
        max_length=20,
        description="Route to one provider only, for debugging. Must not fall back.",
    )
    language: Optional[str] = Field(
        None, pattern="^(en|hi|ta|kn|te)$", description="Answer language override"
    )


class ChatResponse(BaseModel):
    conversation_id: str
    message: str
    tools_used: list = []
    source_info: Optional[dict] = None
    intent: Optional[dict] = None
    timestamp: str
    error: Optional[str] = None


def _check_access(conversation, user: Optional[User]) -> None:
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conversation.user_id is not None and (
        user is None or user.id != conversation.user_id
    ):
        raise HTTPException(status_code=403, detail="This conversation belongs to another user")


@router.get("/status")
async def get_assistant_status():
    """Get assistant configuration and provider state."""
    service = get_assistant_service()
    status = service.provider_status()
    return {
        "configured": service.is_configured,
        "providers": status["providers"],
        "configured_providers": status["configured"],
        "primary_provider": status["primary"],
        "provider_order": status["order"],
        "models": {p["name"]: p["model"] for p in status["providers"]},
        "tools_available": len(ASSISTANT_TOOLS),
        "tool_names": [t["function"]["name"] for t in ASSISTANT_TOOLS],
        "languages": LANGUAGE_NAMES,
        "streaming": True,
    }


@router.get("/config")
async def get_assistant_config():
    """Return only boolean configuration state and model names. Never secrets."""
    service = get_assistant_service()
    from app.core.config import settings

    return {
        "gemini": {
            "configured": bool(settings.GEMINI_API_KEY),
            "model": settings.GEMINI_MODEL,
            "env": "GEMINI_API_KEY, GEMINI_MODEL",
        },
        "cloudflare": {
            "configured": bool(
                settings.CLOUDFLARE_API_TOKEN and settings.CLOUDFLARE_ACCOUNT_ID
            ),
            "model": settings.CLOUDFLARE_MODEL,
            "env": "CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_MODEL",
        },
        "openrouter": {
            "configured": bool(settings.OPENROUTER_API_KEY),
            "model": settings.OPENROUTER_MODEL,
            "env": "OPENROUTER_API_KEY, OPENROUTER_MODEL",
        },
        "legacy_openai": {
            "configured": bool(settings.OPENAI_API_KEY),
            "model": settings.OPENAI_MODEL,
            "env": "OPENAI_API_KEY, OPENAI_MODEL",
        },
        "order": service.provider_status()["order"],
        "enabled": service.is_configured,
        "timeout_seconds": settings.AI_REQUEST_TIMEOUT_SECONDS,
        "max_tool_rounds": settings.AI_MAX_TOOL_ROUNDS,
        "web_search": bool(settings.TAVILY_API_KEY),
    }


@router.get("/providers")
async def get_provider_state():
    """Provider state, circuit breakers and usage metrics."""
    return get_assistant_service().provider_status()


@router.get("/providers/health")
async def check_provider_health(
    provider: Optional[str] = Query(None, max_length=20),
    user: Optional[User] = Depends(get_optional_user),
):
    """Send a real one-token request to each configured provider.

    This costs a small number of provider requests, so it is admin-only when a
    signed-in user is present and limited to configured providers otherwise.
    """
    if user is not None and user.role.value != "admin":
        raise HTTPException(
            status_code=403, detail="Provider health checks are admin-only"
        )
    service = get_assistant_service()
    results = await service.orchestrator.health_check(provider)
    return {"providers": results, "checked": len(results)}


@router.get("/tools")
async def get_available_tools():
    """Get the railway tool catalogue."""
    return {"tools": ASSISTANT_TOOLS, "count": len(ASSISTANT_TOOLS)}


@router.get("/conversations")
async def list_conversations(user: Optional[User] = Depends(get_optional_user)):
    service = get_assistant_service()
    if user is None:
        return {"conversations": [], "note": "Sign in to keep a conversation list."}
    return {"conversations": service.list_conversations(user.id)}


@router.post("/conversations")
async def create_conversation(user: Optional[User] = Depends(get_optional_user)):
    from app.services.ai.conversation import get_conversation_store

    conversation = get_conversation_store().create(
        user_id=user.id if user else None
    )
    return {"conversation_id": conversation.id, "conversation": conversation.public()}


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    user: Optional[User] = Depends(get_optional_user),
):
    from app.services.ai.conversation import get_conversation_store

    conversation = get_conversation_store().get(conversation_id)
    _check_access(conversation, user)
    return {
        "conversation_id": conversation_id,
        "messages": conversation.messages,
        "summary": conversation.summary,
    }


@router.post("/conversations/{conversation_id}/clear")
async def clear_conversation(
    conversation_id: str,
    user: Optional[User] = Depends(get_optional_user),
):
    from app.services.ai.conversation import get_conversation_store

    store = get_conversation_store()
    _check_access(store.get(conversation_id), user)
    store.clear_messages(conversation_id)
    return {"conversation_id": conversation_id, "cleared": True}


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    user: Optional[User] = Depends(get_optional_user),
):
    from app.services.ai.conversation import get_conversation_store

    store = get_conversation_store()
    _check_access(store.get(conversation_id), user)
    store.delete(conversation_id)
    return {"conversation_id": conversation_id, "deleted": True}


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    """Send a message to RAILSETU AI.

    Railway facts come from the backend tools, never from model memory. Every
    answer states its source, provider and freshness.
    """
    service = get_assistant_service()
    result = await service.chat(
        db,
        request.message,
        request.conversation_id,
        request.context,
        provider=request.provider,
        user_id=user.id if user else None,
        language=request.language,
    )
    return result


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    http_request: Request,
    user: Optional[User] = Depends(get_optional_user),
):
    """Stream a chat answer as Server-Sent Events."""
    service = get_assistant_service()

    async def event_stream():
        async with async_session_factory() as session:
            try:
                async for event in service.stream_chat(
                    session,
                    request.message,
                    request.conversation_id,
                    request.context,
                    provider=request.provider,
                    user_id=user.id if user else None,
                    language=request.language,
                ):
                    if await http_request.is_disconnected():
                        break
                    yield (
                        f"event: {event['type']}\n"
                        f"data: {json.dumps(event, default=str)}\n\n"
                    )
            except Exception as exc:  # noqa: BLE001 - never leak internals
                payload = {
                    "type": "error",
                    "message": "The assistant could not answer this time. Please try again.",
                    "error_kind": type(exc).__name__,
                }
                yield f"event: error\ndata: {json.dumps(payload)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
