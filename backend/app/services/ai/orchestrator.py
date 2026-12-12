"""AI orchestration with intelligent provider selection.

Routing rules:
- A request with an explicit provider goes to that provider only (debugging).
- Otherwise providers are tried in AI_PROVIDER_ORDER (default: Gemini,
  Cloudflare, OpenRouter, then the optional legacy OpenAI).
- Unconfigured providers and open circuits are skipped.
- All failures produce one honest, non-secret error.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Optional

from app.core.config import settings
from app.services.ai.providers import AIProvider, build_providers
from app.services.ai.types import (
    AIProviderError,
    AIResponse,
    AllProvidersFailed,
    AIErrorKind,
    ToolCall,
)

logger = logging.getLogger("railsetu.ai")


class AIOrchestrator:
    def __init__(self, providers: Optional[dict[str, AIProvider]] = None):
        self.providers = providers if providers is not None else build_providers()
        self.requests = 0
        self.fallback_requests = 0
        self.failures = 0
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.last_routing: list[dict[str, Any]] = []

    # ---- routing ----
    def order(self) -> list[AIProvider]:
        names = [
            name.strip().lower()
            for name in (settings.AI_PROVIDER_ORDER or "").split(",")
            if name.strip()
        ]
        if not names:
            names = ["gemini", "cloudflare", "openrouter"]
        if "openai" not in names:
            names.append("openai")
        ordered: list[AIProvider] = []
        for name in names:
            provider = self.providers.get(name)
            if provider is not None and provider not in ordered:
                ordered.append(provider)
        return ordered

    @property
    def configured_providers(self) -> list[AIProvider]:
        return [provider for provider in self.order() if provider.configured]

    @property
    def enabled(self) -> bool:
        return bool(self.configured_providers)

    def primary(self) -> Optional[AIProvider]:
        for provider in self.configured_providers:
            if not provider.circuit_is_open():
                return provider
        return None

    def get(self, name: str) -> Optional[AIProvider]:
        return self.providers.get(name.strip().lower())

    # ---- one turn ----
    async def generate(
        self,
        messages: list[dict[str, Any]],
        tools: Optional[list[dict[str, Any]]] = None,
        max_tokens: int = 900,
        temperature: float = 0.3,
        provider: Optional[str] = None,
    ) -> AIResponse:
        self.requests += 1
        errors: list[AIProviderError] = []
        attempt_order = self._attempt_order(provider)
        if not attempt_order:
            if provider:
                errors.append(
                    AIProviderError(
                        "unknown provider", AIErrorKind.NOT_CONFIGURED, provider
                    )
                )
            else:
                errors.append(
                    AIProviderError(
                        "no AI provider is configured",
                        AIErrorKind.NOT_CONFIGURED,
                        "all",
                    )
                )
            self.failures += 1
            raise AllProvidersFailed(errors)

        for index, candidate in enumerate(attempt_order):
            try:
                response = await candidate.generate(
                    messages, tools=tools, max_tokens=max_tokens, temperature=temperature
                )
                usage = response.usage or {}
                self.total_prompt_tokens += int(usage.get("prompt_tokens") or 0)
                self.total_completion_tokens += int(
                    usage.get("completion_tokens") or 0
                )
                if index > 0 and not provider:
                    self.fallback_requests += 1
                self.last_routing = [
                    {"provider": e.provider, "kind": e.kind.value, "message": e.safe_message()}
                    for e in errors
                ]
                return response
            except AIProviderError as exc:
                errors.append(exc)
                # An explicit provider request must not silently switch.
                if provider:
                    break
                logger.warning(
                    "AI fallback: %s failed (%s), trying next provider",
                    candidate.name,
                    exc.kind.value,
                )

        self.failures += 1
        self.last_routing = [
            {"provider": e.provider, "kind": e.kind.value, "message": e.safe_message()}
            for e in errors
        ]
        raise AllProvidersFailed(errors)

    def _attempt_order(self, provider: Optional[str]) -> list[AIProvider]:
        if provider:
            chosen = self.get(provider)
            return [chosen] if chosen is not None and chosen.configured else []
        usable: list[AIProvider] = []
        skipped: list[AIProvider] = []
        for candidate in self.configured_providers:
            if candidate.circuit_is_open():
                skipped.append(candidate)
            else:
                usable.append(candidate)
        # If every circuit is open, probe in order instead of failing at once.
        return usable or skipped

    # ---- streaming ----
    async def stream(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int = 900,
        temperature: float = 0.3,
        provider: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """Stream text, falling back only before the first chunk is sent."""
        attempt_order = self._attempt_order(provider)
        if not attempt_order:
            raise AllProvidersFailed(
                [
                    AIProviderError(
                        "no AI provider is configured",
                        AIErrorKind.NOT_CONFIGURED,
                        provider or "all",
                    )
                ]
            )

        if provider or settings.AI_HEDGE_DELAY_SECONDS <= 0:
            async for chunk in self._stream_sequential(
                attempt_order, messages, max_tokens, temperature, bool(provider)
            ):
                yield chunk
            return

        async for chunk in self._stream_hedged(
            attempt_order, messages, max_tokens, temperature
        ):
            yield chunk

    async def _stream_sequential(
        self,
        attempt_order: list[AIProvider],
        messages: list[dict[str, Any]],
        max_tokens: int,
        temperature: float,
        pinned: bool,
    ) -> AsyncIterator[str]:
        errors: list[AIProviderError] = []
        for candidate in attempt_order:
            sent_any = False
            try:
                async for chunk in candidate.stream(
                    messages, max_tokens=max_tokens, temperature=temperature
                ):
                    sent_any = True
                    yield chunk
                self.requests += 1
                return
            except AIProviderError as exc:
                errors.append(exc)
                if sent_any or pinned:
                    raise AllProvidersFailed(errors)
                logger.warning(
                    "AI stream fallback: %s failed (%s)", candidate.name, exc.kind.value
                )
        self.failures += 1
        raise AllProvidersFailed(errors)

    async def _stream_hedged(
        self,
        attempt_order: list[AIProvider],
        messages: list[dict[str, Any]],
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[str]:
        """Stream from the first provider that sends a token.

        The first provider starts alone. If it sends nothing for
        AI_HEDGE_DELAY_SECONDS, the next provider starts in parallel, and the
        first real token decides the answer. A slow or stalled provider can
        then not hold the whole answer back. The losing request is cancelled, so
        the extra cost stays small.
        """
        hedge = max(0.5, settings.AI_HEDGE_DELAY_SECONDS)
        queue: "asyncio.Queue[tuple[str, int, Any]]" = asyncio.Queue()
        tasks: dict[int, asyncio.Task] = {}
        streams: dict[int, AsyncIterator[str]] = {}
        errors: list[AIProviderError] = []
        started = 0
        pending = 0
        committed: Optional[int] = None
        answered = False

        async def pump(index: int) -> None:
            candidate = attempt_order[index]
            try:
                stream = candidate.stream(
                    messages, max_tokens=max_tokens, temperature=temperature
                )
                streams[index] = stream
                async for chunk in stream:
                    await queue.put(("chunk", index, chunk))
                await queue.put(("done", index, None))
            except asyncio.CancelledError:
                raise
            except AIProviderError as exc:
                await queue.put(("error", index, exc))
            except Exception as exc:  # noqa: BLE001 - never leak details
                await queue.put(
                    (
                        "error",
                        index,
                        AIProviderError(
                            f"unexpected provider error ({type(exc).__name__})",
                            AIErrorKind.UNKNOWN,
                            candidate.name,
                        ),
                    )
                )

        def start_next() -> None:
            nonlocal started, pending
            if started >= len(attempt_order):
                return
            index = started
            started += 1
            pending += 1
            tasks[index] = asyncio.create_task(pump(index))
            logger.info("AI stream start provider=%s", attempt_order[index].name)

        getter: Optional[asyncio.Task] = None
        try:
            while True:
                if pending == 0:
                    if started >= len(attempt_order):
                        break
                    start_next()
                    timeout: Optional[float] = hedge
                elif committed is None and started < len(attempt_order):
                    timeout = hedge
                else:
                    timeout = None

                if getter is None:
                    getter = asyncio.create_task(queue.get())
                done_set, _ = await asyncio.wait({getter}, timeout=timeout)
                if not done_set:
                    if committed is None:
                        start_next()
                    continue
                kind, index, payload = getter.result()
                getter = None

                if kind == "error":
                    pending -= 1
                    errors.append(payload)
                    logger.warning(
                        "AI stream fail provider=%s kind=%s",
                        attempt_order[index].name,
                        payload.kind.value,
                    )
                    if committed is not None:
                        raise AllProvidersFailed(errors)
                    continue
                if kind == "done":
                    pending -= 1
                    if committed is None:
                        continue
                    self.requests += 1
                    return
                if committed is None:
                    committed = index
                if index != committed:
                    continue
                answered = True
                yield payload
        finally:
            if getter is not None and not getter.done():
                getter.cancel()
            for task in tasks.values():
                if not task.done():
                    task.cancel()
            for stream in streams.values():
                aclose = getattr(stream, "aclose", None)
                if aclose is None:
                    continue
                try:
                    await aclose()
                except Exception:  # noqa: BLE001 - cleanup must never raise
                    pass
            if tasks:
                await asyncio.gather(
                    *tasks.values(), *( [getter] if getter else [] ),
                    return_exceptions=True,
                )

        if not answered:
            self.failures += 1
            if not errors:
                errors.append(
                    AIProviderError(
                        "no AI provider answered", AIErrorKind.UNAVAILABLE, "all"
                    )
                )
            raise AllProvidersFailed(errors)

    # ---- status ----
    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "order": [provider.name for provider in self.order()],
            "configured": [provider.name for provider in self.configured_providers],
            "primary": self.primary().name if self.primary() else None,
            "providers": [provider.status() for provider in self.order()],
            "metrics": {
                "requests": self.requests,
                "failures": self.failures,
                "fallback_requests": self.fallback_requests,
                "prompt_tokens": self.total_prompt_tokens,
                "completion_tokens": self.total_completion_tokens,
                "last_routing": self.last_routing,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def health_check(self, provider: Optional[str] = None) -> list[dict[str, Any]]:
        """Send a one-token request to configured providers and report real state."""
        results: list[dict[str, Any]] = []
        candidates = (
            [self.get(provider)] if provider else self.configured_providers
        )
        for candidate in candidates:
            if candidate is None:
                results.append(
                    {
                        "name": provider,
                        "status": "not_configured",
                        "configured": False,
                    }
                )
                continue
            if not candidate.configured:
                results.append(
                    {
                        "name": candidate.name,
                        "status": "not_configured",
                        "configured": False,
                        "model": candidate.model,
                    }
                )
                continue
            try:
                response = await candidate.generate(
                    [{"role": "user", "content": "Reply with the single word: ok"}],
                    tools=None,
                    max_tokens=8,
                    temperature=0.0,
                )
                results.append(
                    {
                        "name": candidate.name,
                        "status": "working",
                        "configured": True,
                        "model": response.model,
                        "latency_ms": response.latency_ms,
                        "reply": response.text[:40],
                    }
                )
            except AIProviderError as exc:
                results.append(
                    {
                        "name": candidate.name,
                        "status": "failed",
                        "configured": True,
                        "model": candidate.model,
                        "error_kind": exc.kind.value,
                        "error": exc.safe_message(),
                    }
                )
        return results


_orchestrator: Optional[AIOrchestrator] = None


def get_orchestrator() -> AIOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = AIOrchestrator()
    return _orchestrator


def reset_orchestrator() -> None:
    """Rebuild providers. Used by tests and after a configuration change."""
    global _orchestrator
    _orchestrator = None
