"""Normalized types shared by every AI provider.

Every provider returns the same AIResponse shape, so callers never depend on a
provider-specific payload.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class AIErrorKind(str, Enum):
    """Error classes used for routing decisions and honest user messages."""

    NOT_CONFIGURED = "not_configured"
    TIMEOUT = "timeout"
    RATE_LIMIT = "rate_limit"
    AUTH = "auth"
    UNAVAILABLE = "unavailable"
    BAD_REQUEST = "bad_request"
    BAD_RESPONSE = "bad_response"
    SAFETY = "safety"
    UNKNOWN = "unknown"


# Errors worth another attempt against the same provider.
RETRYABLE_KINDS = {
    AIErrorKind.TIMEOUT,
    AIErrorKind.RATE_LIMIT,
    AIErrorKind.UNAVAILABLE,
}


@dataclass
class ToolCall:
    """A tool call requested by a model, in a provider-neutral form."""

    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    # Gemini 3 models sign every function call. The signature must travel back
    # with the call in the next turn, or the request is rejected.
    thought_signature: Optional[str] = None


@dataclass
class AIResponse:
    """One completed model turn, normalized across providers."""

    text: str
    provider: str
    model: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    latency_ms: int = 0
    usage: dict[str, Any] = field(default_factory=dict)
    finish_reason: Optional[str] = None

    def to_message(self) -> dict[str, Any]:
        """Convert to the normalized assistant message used in history."""
        return {
            "role": "assistant",
            "content": self.text or None,
            "tool_calls": [
                {
                    "id": tc.id,
                    "name": tc.name,
                    "arguments": tc.arguments,
                    "thought_signature": tc.thought_signature,
                }
                for tc in self.tool_calls
            ],
        }


class AIProviderError(Exception):
    """A provider failure with a class, so the orchestrator can route."""

    def __init__(
        self,
        message: str,
        kind: AIErrorKind = AIErrorKind.UNKNOWN,
        provider: str = "unknown",
        status_code: Optional[int] = None,
    ):
        super().__init__(message)
        self.kind = kind
        self.provider = provider
        self.status_code = status_code

    @property
    def retryable(self) -> bool:
        return self.kind in RETRYABLE_KINDS

    def safe_message(self) -> str:
        """A short message that never contains a key or a full request body."""
        if self.kind == AIErrorKind.NOT_CONFIGURED:
            return f"{self.provider} is not configured"
        if self.kind == AIErrorKind.TIMEOUT:
            return f"{self.provider} timed out"
        if self.kind == AIErrorKind.RATE_LIMIT:
            return f"{self.provider} rate limit reached"
        if self.kind == AIErrorKind.AUTH:
            return f"{self.provider} rejected its API key"
        if self.kind == AIErrorKind.UNAVAILABLE:
            return f"{self.provider} is unavailable"
        if self.kind == AIErrorKind.BAD_REQUEST:
            return f"{self.provider} rejected the request"
        return f"{self.provider} returned an error"


class AllProvidersFailed(Exception):
    """Every configured provider failed for one request."""

    def __init__(self, errors: list[AIProviderError]):
        self.errors = errors
        super().__init__("All AI providers failed")

    def summary(self) -> list[dict[str, str]]:
        return [
            {"provider": e.provider, "kind": e.kind.value, "message": e.safe_message()}
            for e in self.errors
        ]
