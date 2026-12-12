"""Conversation memory for RAILSETU AI.

Records live in memory, per conversation id. Each conversation keeps a bounded
message list plus a short summary so long chats still fit in a context window.
When authentication is available the conversation is also tagged with the user
id, and the API only shows it to that user. Anonymous conversations are tagged
with the browser-provided id only.

The store needs Redis to be shared across several workers; with one worker it is
process-local, like the existing railway cache.
"""
from __future__ import annotations

import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from app.core.config import settings

MAX_CONVERSATIONS = 200
MAX_MESSAGES_PER_CONVERSATION = 60
HISTORY_LIMIT = 24


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Conversation:
    id: str
    user_id: Optional[int] = None
    title: str = ""
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    messages: list[dict[str, Any]] = field(default_factory=list)
    summary: str = ""

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "message_count": len(self.messages),
            "summary": self.summary,
        }


class ConversationStore:
    def __init__(
        self,
        max_conversations: int = MAX_CONVERSATIONS,
        max_messages: int = MAX_MESSAGES_PER_CONVERSATION,
    ):
        self.max_conversations = max_conversations
        self.max_messages = max_messages
        self._conversations: "OrderedDict[str, Conversation]" = OrderedDict()
        self._lock = threading.Lock()

    # ---- lifecycle ----
    def create(self, user_id: Optional[int] = None, title: str = "") -> Conversation:
        conversation = Conversation(
            id=str(uuid.uuid4()),
            user_id=user_id,
            title=title[:80] or "New conversation",
        )
        with self._lock:
            self._conversations[conversation.id] = conversation
            while len(self._conversations) > self.max_conversations:
                self._conversations.popitem(last=False)
        return conversation

    def get(self, conversation_id: str) -> Optional[Conversation]:
        with self._lock:
            return self._conversations.get(conversation_id)

    def get_or_create(
        self, conversation_id: Optional[str], user_id: Optional[int] = None
    ) -> Conversation:
        if conversation_id:
            existing = self.get(conversation_id)
            if existing is not None:
                return existing
        return self.create(user_id=user_id)

    def delete(self, conversation_id: str) -> bool:
        with self._lock:
            return self._conversations.pop(conversation_id, None) is not None

    def clear_messages(self, conversation_id: str) -> bool:
        conversation = self.get(conversation_id)
        if conversation is None:
            return False
        with self._lock:
            conversation.messages.clear()
            conversation.summary = ""
            conversation.updated_at = _now()
        return True

    def list_for_user(self, user_id: Optional[int]) -> list[dict[str, Any]]:
        with self._lock:
            items = [
                c
                for c in self._conversations.values()
                if c.user_id == user_id and c.messages
            ]
        items.sort(key=lambda c: c.updated_at, reverse=True)
        return [c.public() for c in items[:40]]

    # ---- messages ----
    def append(
        self,
        conversation_id: str,
        role: str,
        content: str,
        meta: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        conversation = self.get(conversation_id)
        if conversation is None:
            conversation = self.create()
        message = {
            "role": role,
            "content": content,
            "timestamp": _now(),
        }
        if meta:
            message["meta"] = meta
        with self._lock:
            conversation.messages.append(message)
            conversation.updated_at = _now()
            if not conversation.title and role == "user":
                conversation.title = content.strip().replace("\n", " ")[:80]
            if len(conversation.messages) > self.max_messages:
                self._summarise(conversation)
        return message

    def history(self, conversation_id: str) -> list[dict[str, Any]]:
        conversation = self.get(conversation_id)
        return list(conversation.messages) if conversation else []

    def context_messages(
        self, conversation_id: str, limit: int = HISTORY_LIMIT
    ) -> list[dict[str, Any]]:
        """Return the tail of the conversation, plus a summary when long.

        Straight role/content pairs only: tool traffic is not replayed, because
        stale tool output must never be presented as current data.
        """
        conversation = self.get(conversation_id)
        if conversation is None:
            return []
        messages = conversation.messages
        if conversation.summary:
            head = [
                {
                    "role": "system",
                    "content": (
                        "Earlier part of this conversation (summary): "
                        + conversation.summary
                    ),
                }
            ]
        else:
            head = []
        tail = [
            {"role": item["role"], "content": item["content"]}
            for item in messages[-limit:]
            if item.get("role") in ("user", "assistant")
        ]
        return head + tail

    def _summarise(self, conversation: Conversation) -> None:
        """Keep the oldest half as one compact line, not raw history."""
        half = len(conversation.messages) // 2
        old = conversation.messages[:half]
        parts = []
        for item in old:
            content = str(item.get("content") or "").strip().replace("\n", " ")
            if not content:
                continue
            speaker = "User" if item.get("role") == "user" else "Assistant"
            parts.append(f"{speaker}: {content[:160]}")
        summary = " | ".join(parts)
        if len(summary) > 1200:
            summary = summary[-1200:]
        conversation.summary = (
            (conversation.summary + " | " + summary).strip(" |")
            if conversation.summary
            else summary
        )[-1600:]
        del conversation.messages[:half]


_store: Optional[ConversationStore] = None


def get_conversation_store() -> ConversationStore:
    global _store
    if _store is None:
        _store = ConversationStore()
    return _store
