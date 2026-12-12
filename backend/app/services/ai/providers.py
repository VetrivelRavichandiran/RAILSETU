"""Provider adapters for RAILSETU AI.

Three providers are supported:

1. Google Gemini          (GEMINI_API_KEY, GEMINI_MODEL)      primary
2. Cloudflare Workers AI  (CLOUDFLARE_API_TOKEN, ACCOUNT_ID, MODEL)
3. OpenRouter             (OPENROUTER_API_KEY, OPENROUTER_MODEL)

OpenAI is kept as an optional legacy provider so an existing deployment with
OPENAI_API_KEY keeps working. It is never used before the three providers above.

Each adapter converts the normalized message list to its own request format and
returns a normalized AIResponse. No API key is ever logged or returned.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Optional

import httpx

from app.core.config import settings
from app.services.ai.types import (
    AIErrorKind,
    AIProviderError,
    AIResponse,
    ToolCall,
)

logger = logging.getLogger("railsetu.ai")


# --------------------------------------------------------------------------
# Shared HTTP client
# --------------------------------------------------------------------------
_http_client: Optional[httpx.AsyncClient] = None


def get_http_client() -> httpx.AsyncClient:
    """One pooled client for every provider call.

    Creating a client per request repeats DNS, TCP and TLS setup on every
    message, which is most of the delay on a normal connection. A pooled client
    keeps the connections warm and answers faster.
    """
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                settings.AI_REQUEST_TIMEOUT_SECONDS,
                connect=min(5.0, settings.AI_REQUEST_TIMEOUT_SECONDS),
            ),
            limits=httpx.Limits(
                max_connections=32,
                max_keepalive_connections=16,
                keepalive_expiry=120.0,
            ),
        )
    return _http_client


async def close_http_client() -> None:
    """Close the pooled client on application shutdown."""
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
    _http_client = None


# --------------------------------------------------------------------------
# Provider health and circuit breaker
# --------------------------------------------------------------------------
@dataclass
class ProviderStats:
    requests: int = 0
    successes: int = 0
    failures: int = 0
    consecutive_failures: int = 0
    last_error: Optional[str] = None
    last_success_at: Optional[datetime] = None
    last_attempt_at: Optional[datetime] = None
    last_latency_ms: Optional[int] = None
    total_latency_ms: int = 0
    open_until: Optional[datetime] = None

    @property
    def average_latency_ms(self) -> Optional[int]:
        if not self.successes:
            return None
        return int(self.total_latency_ms / self.successes)


class AIProvider(ABC):
    """Base class with timeouts, retries, a circuit breaker and health stats."""

    name: str = "base"

    def __init__(
        self,
        model: str = "",
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        circuit_threshold: Optional[int] = None,
        cooldown_seconds: Optional[int] = None,
    ):
        self.model = model
        self.timeout_seconds = timeout_seconds or settings.AI_REQUEST_TIMEOUT_SECONDS
        self.max_retries = max(
            0, settings.AI_MAX_RETRIES if max_retries is None else max_retries
        )
        self.circuit_threshold = max(
            1,
            settings.AI_CIRCUIT_BREAKER_THRESHOLD
            if circuit_threshold is None
            else circuit_threshold,
        )
        self.cooldown_seconds = (
            settings.AI_CIRCUIT_BREAKER_COOLDOWN_SECONDS
            if cooldown_seconds is None
            else cooldown_seconds
        )
        self.stats = ProviderStats()

    # ---- provider contract ----
    @property
    @abstractmethod
    def configured(self) -> bool:
        ...

    @abstractmethod
    async def _generate_once(
        self,
        messages: list[dict[str, Any]],
        tools: Optional[list[dict[str, Any]]],
        max_tokens: int,
        temperature: float,
    ) -> AIResponse:
        ...

    async def _stream_once(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[str]:
        raise AIProviderError(
            "streaming is not supported", AIErrorKind.BAD_REQUEST, self.name
        )
        yield ""  # pragma: no cover - makes this an async generator

    # ---- guardrails ----
    def circuit_is_open(self) -> bool:
        if self.stats.open_until is None:
            return False
        if datetime.now(timezone.utc) >= self.stats.open_until:
            # Cooldown finished. Allow one probe request.
            self.stats.open_until = None
            self.stats.consecutive_failures = 0
            return False
        return True

    def _record_success(self, latency_ms: int) -> None:
        self.stats.requests += 1
        self.stats.successes += 1
        self.stats.consecutive_failures = 0
        self.stats.last_error = None
        self.stats.last_latency_ms = latency_ms
        self.stats.total_latency_ms += latency_ms
        self.stats.last_success_at = datetime.now(timezone.utc)
        self.stats.last_attempt_at = self.stats.last_success_at

    def _record_failure(self, error: AIProviderError, latency_ms: int) -> None:
        self.stats.requests += 1
        self.stats.failures += 1
        self.stats.consecutive_failures += 1
        self.stats.last_error = error.safe_message()
        self.stats.last_latency_ms = latency_ms
        self.stats.last_attempt_at = datetime.now(timezone.utc)
        # An authentication failure is permanent until the key changes, so open
        # the circuit immediately instead of spending requests.
        if error.kind == AIErrorKind.AUTH:
            self.stats.consecutive_failures = max(
                self.stats.consecutive_failures, self.circuit_threshold
            )
        if self.stats.consecutive_failures >= self.circuit_threshold:
            from datetime import timedelta

            self.stats.open_until = datetime.now(timezone.utc) + timedelta(
                seconds=self.cooldown_seconds
            )
            logger.warning(
                "AI provider %s circuit opened for %ss after %s consecutive failures",
                self.name,
                self.cooldown_seconds,
                self.stats.consecutive_failures,
            )

    async def generate(
        self,
        messages: list[dict[str, Any]],
        tools: Optional[list[dict[str, Any]]] = None,
        max_tokens: int = 900,
        temperature: float = 0.3,
    ) -> AIResponse:
        """Run one turn with retries. Never retries a rejected request."""
        if not self.configured:
            raise AIProviderError(
                "provider is not configured", AIErrorKind.NOT_CONFIGURED, self.name
            )
        if self.circuit_is_open():
            raise AIProviderError(
                "circuit breaker is open", AIErrorKind.UNAVAILABLE, self.name
            )

        attempt = 0
        last_error: Optional[AIProviderError] = None
        while attempt <= self.max_retries:
            started = time.perf_counter()
            try:
                response = await self._generate_once(
                    messages, tools, max_tokens, temperature
                )
                latency_ms = int((time.perf_counter() - started) * 1000)
                response.latency_ms = latency_ms
                response.provider = self.name
                response.model = response.model or self.model
                self._record_success(latency_ms)
                logger.info(
                    "AI ok provider=%s model=%s latency_ms=%s tool_calls=%s",
                    self.name,
                    self.model,
                    latency_ms,
                    len(response.tool_calls),
                )
                return response
            except AIProviderError as exc:
                last_error = exc
                latency_ms = int((time.perf_counter() - started) * 1000)
            except httpx.TimeoutException:
                last_error = AIProviderError(
                    "request timed out", AIErrorKind.TIMEOUT, self.name
                )
                latency_ms = int((time.perf_counter() - started) * 1000)
            except httpx.HTTPError:
                last_error = AIProviderError(
                    "network failure", AIErrorKind.UNAVAILABLE, self.name
                )
                latency_ms = int((time.perf_counter() - started) * 1000)
            except Exception as exc:  # noqa: BLE001 - classify, never leak details
                last_error = AIProviderError(
                    f"unexpected provider error ({type(exc).__name__})",
                    AIErrorKind.UNKNOWN,
                    self.name,
                )
                latency_ms = int((time.perf_counter() - started) * 1000)

            logger.warning(
                "AI fail provider=%s attempt=%s kind=%s latency_ms=%s",
                self.name,
                attempt + 1,
                last_error.kind.value,
                latency_ms,
            )
            if not last_error.retryable or attempt == self.max_retries:
                self._record_failure(last_error, latency_ms)
                raise last_error
            # Exponential backoff with a small jitter.
            await asyncio.sleep(min(0.4 * (2**attempt) + 0.1 * attempt, 3.0))
            attempt += 1

        assert last_error is not None
        self._record_failure(last_error, 0)
        raise last_error

    async def stream(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int = 900,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        """Stream text chunks. Raises before the first chunk when unavailable."""
        if not self.configured:
            raise AIProviderError(
                "provider is not configured", AIErrorKind.NOT_CONFIGURED, self.name
            )
        if self.circuit_is_open():
            raise AIProviderError(
                "circuit breaker is open", AIErrorKind.UNAVAILABLE, self.name
            )
        started = time.perf_counter()
        chunk_count = 0
        try:
            async for chunk in self._stream_once(messages, max_tokens, temperature):
                if chunk:
                    chunk_count += 1
                    yield chunk
            latency_ms = int((time.perf_counter() - started) * 1000)
            self._record_success(latency_ms)
            logger.info(
                "AI stream ok provider=%s latency_ms=%s chunks=%s",
                self.name,
                latency_ms,
                chunk_count,
            )
        except AIProviderError as exc:
            self._record_failure(exc, int((time.perf_counter() - started) * 1000))
            raise
        except httpx.TimeoutException:
            error = AIProviderError("stream timed out", AIErrorKind.TIMEOUT, self.name)
            self._record_failure(error, int((time.perf_counter() - started) * 1000))
            raise error
        except httpx.HTTPError:
            error = AIProviderError(
                "network failure", AIErrorKind.UNAVAILABLE, self.name
            )
            self._record_failure(error, int((time.perf_counter() - started) * 1000))
            raise error

    # ---- status ----
    def status(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "model": self.model,
            "configured": self.configured,
            "circuit_open": self.circuit_is_open(),
            "requests": self.stats.requests,
            "successes": self.stats.successes,
            "failures": self.stats.failures,
            "last_error": self.stats.last_error,
            "last_success_at": (
                self.stats.last_success_at.isoformat()
                if self.stats.last_success_at
                else None
            ),
            "average_latency_ms": self.stats.average_latency_ms,
            "last_latency_ms": self.stats.last_latency_ms,
        }

    @staticmethod
    def _http_error(status_code: int, provider: str) -> AIProviderError:
        if status_code in (401, 403):
            return AIProviderError(
                "authentication failed", AIErrorKind.AUTH, provider, status_code
            )
        if status_code == 429:
            return AIProviderError(
                "rate limit reached", AIErrorKind.RATE_LIMIT, provider, status_code
            )
        if status_code in (400, 404, 422):
            return AIProviderError(
                "request rejected", AIErrorKind.BAD_REQUEST, provider, status_code
            )
        if status_code >= 500:
            return AIProviderError(
                "provider error", AIErrorKind.UNAVAILABLE, provider, status_code
            )
        return AIProviderError(
            "unexpected status", AIErrorKind.UNKNOWN, provider, status_code
        )


# --------------------------------------------------------------------------
# Google Gemini
# --------------------------------------------------------------------------
def _gemini_schema(schema: Any) -> Any:
    """Gemini expects upper-case types and a smaller schema surface."""
    if isinstance(schema, list):
        return [_gemini_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    cleaned: dict[str, Any] = {}
    for key, value in schema.items():
        if key in {"additionalProperties", "$schema", "strict"}:
            continue
        if key == "type" and isinstance(value, str):
            cleaned[key] = value.upper()
        elif key == "properties" and isinstance(value, dict):
            cleaned[key] = {k: _gemini_schema(v) for k, v in value.items()}
        elif key in {"items", "anyOf", "oneOf"}:
            cleaned[key] = _gemini_schema(value)
        else:
            cleaned[key] = value
    return cleaned


def _gemini_contents(
    messages: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    system_parts: list[dict[str, Any]] = []
    contents: list[dict[str, Any]] = []
    # Gemini wants every functionResponse of one model turn inside a single user
    # turn. Consecutive tool messages are collected here and flushed together.
    tool_parts: list[dict[str, Any]] = []

    def flush_tool_parts() -> None:
        if not tool_parts:
            return
        contents.append({"role": "user", "parts": list(tool_parts)})
        tool_parts.clear()

    for message in messages:
        role = message.get("role")
        if role != "tool":
            flush_tool_parts()
        if role == "system":
            text = str(message.get("content") or "")
            if text:
                system_parts.append({"text": text})
        elif role == "user":
            contents.append(
                {"role": "user", "parts": [{"text": str(message.get("content") or "")}]}
            )
        elif role == "assistant":
            parts: list[dict[str, Any]] = []
            if message.get("content"):
                parts.append({"text": str(message["content"])})
            for call in message.get("tool_calls") or []:
                part: dict[str, Any] = {
                    "functionCall": {
                        "name": call.get("name"),
                        "args": call.get("arguments") or {},
                    }
                }
                # Gemini 3 rejects a replayed function call without its
                # signature, so pass it back exactly as it was received.
                signature = call.get("thought_signature") or call.get("thoughtSignature")
                if signature:
                    part["thoughtSignature"] = signature
                parts.append(part)
            if not parts:
                parts.append({"text": ""})
            contents.append({"role": "model", "parts": parts})
        elif role == "tool":
            name = message.get("name") or "tool"
            try:
                payload = json.loads(str(message.get("content") or "{}"))
            except (ValueError, TypeError):
                payload = {"content": str(message.get("content") or "")}
            if not isinstance(payload, dict):
                payload = {"result": payload}
            tool_parts.append(
                {"functionResponse": {"name": name, "response": payload}}
            )
    flush_tool_parts()
    return system_parts, contents


def _gemini_tools(tools: Optional[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    if not tools:
        return []
    declarations = []
    for tool in tools:
        fn = (tool or {}).get("function") or {}
        if not fn.get("name"):
            continue
        declarations.append(
            {
                "name": fn["name"],
                "description": fn.get("description", ""),
                "parameters": _gemini_schema(fn.get("parameters") or {"type": "object"}),
            }
        )
    return [{"functionDeclarations": declarations}] if declarations else []


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        super().__init__(model=model or settings.GEMINI_MODEL)
        self.api_key = settings.GEMINI_API_KEY if api_key is None else api_key
        self.base_url = settings.GEMINI_BASE_URL.rstrip("/")

    @property
    def configured(self) -> bool:
        return bool(self.api_key and len(self.api_key) > 10 and self.model)

    def _url(self, action: str) -> str:
        return f"{self.base_url}/v1beta/models/{self.model}:{action}"

    async def _generate_once(
        self,
        messages: list[dict[str, Any]],
        tools: Optional[list[dict[str, Any]]],
        max_tokens: int,
        temperature: float,
    ) -> AIResponse:
        system_parts, contents = _gemini_contents(messages)
        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": system_parts}
        gemini_tools = _gemini_tools(tools)
        if gemini_tools:
            payload["tools"] = gemini_tools

        client = get_http_client()
        resp = await client.post(
            self._url("generateContent"),
            params={"key": self.api_key},
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=self.timeout_seconds,
        )
        if resp.status_code >= 400:
            raise self._http_error(resp.status_code, self.name)
        try:
            data = resp.json()
        except ValueError:
            raise AIProviderError(
                "invalid JSON", AIErrorKind.BAD_RESPONSE, self.name
            )

        if data.get("promptFeedback", {}).get("blockReason"):
            raise AIProviderError(
                "prompt blocked by safety filters", AIErrorKind.SAFETY, self.name
            )

        candidates = data.get("candidates") or []
        if not candidates:
            raise AIProviderError(
                "empty candidate list", AIErrorKind.BAD_RESPONSE, self.name
            )
        candidate = candidates[0]
        parts = (candidate.get("content") or {}).get("parts") or []
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for index, part in enumerate(parts):
            if part.get("text"):
                text_parts.append(str(part["text"]))
            call = part.get("functionCall")
            if call and call.get("name"):
                args = call.get("args")
                signature = part.get("thoughtSignature") or part.get("thought_signature")
                tool_calls.append(
                    ToolCall(
                        id=f"gemini_{index}_{call['name']}",
                        name=str(call["name"]),
                        arguments=args if isinstance(args, dict) else {},
                        thought_signature=str(signature) if signature else None,
                    )
                )

        if not text_parts and not tool_calls:
            raise AIProviderError(
                "empty answer", AIErrorKind.BAD_RESPONSE, self.name
            )

        usage_meta = data.get("usageMetadata") or {}
        return AIResponse(
            text="".join(text_parts).strip(),
            provider=self.name,
            model=self.model,
            tool_calls=tool_calls,
            usage={
                "prompt_tokens": usage_meta.get("promptTokenCount"),
                "completion_tokens": usage_meta.get("candidatesTokenCount"),
                "total_tokens": usage_meta.get("totalTokenCount"),
            },
            finish_reason=candidate.get("finishReason"),
        )

    async def _stream_once(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[str]:
        system_parts, contents = _gemini_contents(messages)
        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": system_parts}

        client = get_http_client()
        async with client.stream(
            "POST",
            self._url("streamGenerateContent"),
            params={"key": self.api_key, "alt": "sse"},
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=self.timeout_seconds,
        ) as resp:
                if resp.status_code >= 400:
                    raise self._http_error(resp.status_code, self.name)
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw or raw == "[DONE]":
                        continue
                    try:
                        event = json.loads(raw)
                    except ValueError:
                        continue
                    for candidate in event.get("candidates") or []:
                        for part in (candidate.get("content") or {}).get("parts") or []:
                            text = part.get("text")
                            if text:
                                yield str(text)


# --------------------------------------------------------------------------
# OpenAI-compatible providers: Cloudflare Workers AI, OpenRouter, OpenAI
# --------------------------------------------------------------------------
def _openai_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for message in messages:
        role = message.get("role")
        if role == "assistant":
            item: dict[str, Any] = {
                "role": "assistant",
                "content": message.get("content") or "",
            }
            calls = message.get("tool_calls") or []
            if calls:
                item["content"] = message.get("content") or None
                item["tool_calls"] = [
                    {
                        "id": call.get("id") or f"call_{index}",
                        "type": "function",
                        "function": {
                            "name": call.get("name"),
                            "arguments": json.dumps(call.get("arguments") or {}),
                        },
                    }
                    for index, call in enumerate(calls)
                ]
            converted.append(item)
        elif role == "tool":
            converted.append(
                {
                    "role": "tool",
                    "tool_call_id": message.get("tool_call_id") or "call_0",
                    "name": message.get("name"),
                    "content": str(message.get("content") or ""),
                }
            )
        else:
            converted.append({"role": role, "content": str(message.get("content") or "")})
    return converted


class _OpenAICompatibleProvider(AIProvider):
    """Shared request and response handling for OpenAI-style APIs."""

    requires_token = True

    def __init__(self, model: str = ""):
        super().__init__(model=model)

    @property
    @abstractmethod
    def endpoint(self) -> str:
        ...

    @property
    def headers(self) -> dict[str, str]:
        return {"Content-Type": "application/json"}

    def _payload(
        self,
        messages: list[dict[str, Any]],
        tools: Optional[list[dict[str, Any]]],
        max_tokens: int,
        temperature: float,
        stream: bool = False,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": _openai_messages(messages),
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        if stream:
            payload["stream"] = True
        return payload

    async def _generate_once(
        self,
        messages: list[dict[str, Any]],
        tools: Optional[list[dict[str, Any]]],
        max_tokens: int,
        temperature: float,
    ) -> AIResponse:
        client = get_http_client()
        resp = await client.post(
            self.endpoint,
            headers=self.headers,
            json=self._payload(messages, tools, max_tokens, temperature),
            timeout=self.timeout_seconds,
        )
        if resp.status_code >= 400:
            raise self._http_error(resp.status_code, self.name)
        try:
            data = resp.json()
        except ValueError:
            raise AIProviderError(
                "invalid JSON", AIErrorKind.BAD_RESPONSE, self.name
            )

        choices = data.get("choices") or []
        if not choices:
            raise AIProviderError(
                "empty choice list", AIErrorKind.BAD_RESPONSE, self.name
            )
        message = choices[0].get("message") or {}
        tool_calls: list[ToolCall] = []
        for index, call in enumerate(message.get("tool_calls") or []):
            fn = call.get("function") or {}
            if not fn.get("name"):
                continue
            raw_args = fn.get("arguments") or "{}"
            if isinstance(raw_args, str):
                try:
                    args = json.loads(raw_args)
                except ValueError:
                    args = {}
            elif isinstance(raw_args, dict):
                args = raw_args
            else:
                args = {}
            tool_calls.append(
                ToolCall(
                    id=call.get("id") or f"{self.name}_{index}",
                    name=str(fn["name"]),
                    arguments=args if isinstance(args, dict) else {},
                )
            )

        text = str(message.get("content") or "").strip()
        if not text and not tool_calls:
            # Some reasoning models return only hidden reasoning when the token
            # budget is small. Treat that as a failure so the next provider can
            # answer, instead of showing a blank message.
            raise AIProviderError(
                "empty answer", AIErrorKind.BAD_RESPONSE, self.name
            )

        return AIResponse(
            text=text,
            provider=self.name,
            model=str(data.get("model") or self.model),
            tool_calls=tool_calls,
            usage=data.get("usage") or {},
            finish_reason=choices[0].get("finish_reason"),
        )

    async def _stream_once(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[str]:
        client = get_http_client()
        async with client.stream(
            "POST",
            self.endpoint,
            headers=self.headers,
            json=self._payload(messages, None, max_tokens, temperature, stream=True),
            timeout=self.timeout_seconds,
        ) as resp:
                if resp.status_code >= 400:
                    raise self._http_error(resp.status_code, self.name)
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw or raw == "[DONE]":
                        continue
                    try:
                        event = json.loads(raw)
                    except ValueError:
                        continue
                    for choice in event.get("choices") or []:
                        delta = choice.get("delta") or {}
                        text = delta.get("content")
                        if text:
                            yield str(text)


class CloudflareProvider(_OpenAICompatibleProvider):
    """Cloudflare Workers AI, through its OpenAI-compatible endpoint."""

    name = "cloudflare"

    def __init__(self, token: Optional[str] = None, account_id: Optional[str] = None):
        super().__init__(model=settings.CLOUDFLARE_MODEL)
        self.token = settings.CLOUDFLARE_API_TOKEN if token is None else token
        self.account_id = (
            settings.CLOUDFLARE_ACCOUNT_ID if account_id is None else account_id
        )
        self.base_url = settings.CLOUDFLARE_BASE_URL.rstrip("/")

    @property
    def configured(self) -> bool:
        return bool(self.token and self.account_id and self.model)

    @property
    def endpoint(self) -> str:
        return (
            f"{self.base_url}/accounts/{self.account_id}/ai/v1/chat/completions"
        )

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}",
        }


class OpenRouterProvider(_OpenAICompatibleProvider):
    name = "openrouter"

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(model=settings.OPENROUTER_MODEL)
        self.api_key = settings.OPENROUTER_API_KEY if api_key is None else api_key
        self.base_url = settings.OPENROUTER_BASE_URL.rstrip("/")

    @property
    def configured(self) -> bool:
        return bool(self.api_key and len(self.api_key) > 10 and self.model)

    @property
    def endpoint(self) -> str:
        return f"{self.base_url}/chat/completions"

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            # OpenRouter asks for an app identity; these are not secrets.
            "HTTP-Referer": "https://railsetu.local",
            "X-Title": "RAILSETU AI",
        }


class OpenAIProvider(_OpenAICompatibleProvider):
    """Optional legacy provider. Used only after the three primary providers."""

    name = "openai"

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(model=settings.OPENAI_MODEL)
        self.api_key = settings.OPENAI_API_KEY if api_key is None else api_key
        self.base_url = (settings.OPENAI_BASE_URL or "https://api.openai.com/v1").rstrip("/")

    @property
    def configured(self) -> bool:
        return bool(self.api_key and len(self.api_key) > 10 and self.model)

    @property
    def endpoint(self) -> str:
        return f"{self.base_url}/chat/completions"

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }


def build_providers() -> dict[str, AIProvider]:
    """Create one adapter per provider, keyed by name."""
    return {
        "gemini": GeminiProvider(),
        "cloudflare": CloudflareProvider(),
        "openrouter": OpenRouterProvider(),
        "openai": OpenAIProvider(),
    }
