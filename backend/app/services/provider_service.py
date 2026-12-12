"""Provider service with caching, retry, and circuit breaker.

This service wraps railway data providers with:
- Response caching with configurable TTL
- Retry with exponential backoff
- Circuit breaker pattern for resilience
- Data freshness tracking
"""
import asyncio
import random
from datetime import datetime, timezone
from typing import Optional, Callable, Any
from app.services.providers import (
    RailwayProvider, ProviderRegistry, get_provider_registry,
    ProviderError, ProviderTimeout, RateLimitExceeded, ProviderAuthError,
    TrainInfo, StationInfo, TrainRoute, TrainRunningStatus, ProviderHealth,
)
from app.services.cache import get_provider_cache, get_tracking_cache
from app.core.config import settings


class ProviderService:
    """Service that wraps railway providers with caching and resilience."""

    def __init__(
        self,
        provider: Optional[RailwayProvider] = None,
        max_retries: int = 3,
        base_delay: float = 0.5,
        max_delay: float = 10.0,
    ):
        self._provider = provider
        self._max_retries = max_retries
        self._base_delay = base_delay
        self._max_delay = max_delay
        self._provider_cache = get_provider_cache()
        self._tracking_cache = get_tracking_cache()
        # One provider call per train at a time. The map polls many trains, and
        # duplicate calls only add load and waits.
        self._inflight: dict[str, asyncio.Task] = {}

    @property
    def provider(self) -> RailwayProvider:
        if self._provider is None:
            self._provider = get_provider_registry().primary
        if self._provider is None:
            from app.services.providers import MockRailwayProvider
            self._provider = MockRailwayProvider()
        return self._provider

    async def search_trains(self, query: str, limit: int = 20, use_cache: bool = True) -> list[TrainInfo]:
        cache_key = f"trains:{query}:{limit}"
        if use_cache:
            cached = await self._provider_cache.get(cache_key)
            if cached is not None:
                return cached

        result = await self._with_retry(
            lambda: self.provider.search_trains(query, limit)
        )

        if use_cache and result:
            await self._provider_cache.set(cache_key, result, ttl=300)
        return result

    async def search_stations(self, query: str, limit: int = 20, use_cache: bool = True) -> list[StationInfo]:
        cache_key = f"stations:{query}:{limit}"
        if use_cache:
            cached = await self._provider_cache.get(cache_key)
            if cached is not None:
                return cached

        result = await self._with_retry(
            lambda: self.provider.search_stations(query, limit)
        )

        if use_cache and result:
            await self._provider_cache.set(cache_key, result, ttl=300)
        return result

    async def get_train_details(self, train_number: str, use_cache: bool = True) -> Optional[TrainInfo]:
        cache_key = f"train:{train_number}"
        if use_cache:
            cached = await self._provider_cache.get(cache_key)
            if cached is not None:
                return cached

        result = await self._with_retry(
            lambda: self.provider.get_train_details(train_number)
        )

        if use_cache and result:
            await self._provider_cache.set(cache_key, result, ttl=600)
        return result

    async def get_train_route(self, train_number: str, use_cache: bool = True) -> Optional[TrainRoute]:
        cache_key = f"route:{train_number}"
        if use_cache:
            cached = await self._provider_cache.get(cache_key)
            if cached is not None:
                return cached

        result = await self._with_retry(
            lambda: self.provider.get_train_route(train_number)
        )

        if use_cache and result:
            await self._provider_cache.set(cache_key, result, ttl=600)
        return result

    async def get_train_running_status(
        self, train_number: str, use_cache: bool = True
    ) -> Optional[TrainRunningStatus]:
        cache_key = f"running:{train_number}"
        if use_cache:
            cached = await self._tracking_cache.get(cache_key)
            if cached is not None:
                return cached

        # Callers that skip the cache still share a call already in progress.
        task = self._inflight.get(cache_key)
        if task is None:
            task = asyncio.ensure_future(
                self._load_running_status(
                    train_number, cache_key if use_cache else None
                )
            )
            self._inflight[cache_key] = task
            task.add_done_callback(
                lambda _t, key=cache_key: self._inflight.pop(key, None)
            )
        return await asyncio.shield(task)

    async def _load_running_status(
        self, train_number: str, cache_key: Optional[str]
    ) -> Optional[TrainRunningStatus]:
        """Fetch live status, cache it, and serve the last good answer on failure."""
        stale = None
        if cache_key:
            stale = await self._tracking_cache.get_stale(
                cache_key, settings.TRACKING_CACHE_STALE_SECONDS
            )
        try:
            # The provider retries its own timeouts, so do not retry again here.
            result = await self.provider.get_train_running_status(train_number)
        except (ProviderTimeout, RateLimitExceeded, ProviderError):
            if stale is not None:
                return stale
            raise

        if cache_key and result:
            await self._tracking_cache.set(
                cache_key, result, ttl=settings.TRACKING_CACHE_TTL_SECONDS
            )
        return result

    async def health_check(self) -> ProviderHealth:
        return await self.provider.health_check()

    async def health_check_all(self) -> list[ProviderHealth]:
        return await get_provider_registry().health_check_all()

    async def invalidate_train_cache(self, train_number: str) -> None:
        """Invalidate all cache entries for a train."""
        await self._provider_cache.delete(f"train:{train_number}")
        await self._provider_cache.delete(f"route:{train_number}")
        await self._tracking_cache.delete(f"running:{train_number}")

    async def _with_retry(
        self, func: Callable, retries: Optional[int] = None
    ) -> Any:
        """Execute a function with retry and exponential backoff.

        Only retries on transient errors (timeouts, rate limits).
        Auth errors and validation errors are not retried.
        """
        retries = retries or self._max_retries
        last_error = None

        for attempt in range(retries + 1):
            try:
                return await func()
            except (ProviderAuthError, ValueError) as e:
                # Don't retry auth/validation errors
                raise
            except (ProviderTimeout, RateLimitExceeded, ProviderError) as e:
                last_error = e
                if attempt < retries:
                    delay = min(
                        self._base_delay * (2 ** attempt) + random.random(),
                        self._max_delay,
                    )
                    await asyncio.sleep(delay)
                continue

        raise last_error or ProviderError("Unknown error after retries")


# Global provider service instance
_provider_service: Optional[ProviderService] = None


def get_provider_service() -> ProviderService:
    global _provider_service
    if _provider_service is None:
        _provider_service = ProviderService()
    return _provider_service
