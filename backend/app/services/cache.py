"""In-memory caching service with TTL support.

Provides a simple thread-safe cache for railway data with
expiration, invalidation, and statistics tracking.
"""
import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Optional
from datetime import datetime, timezone


@dataclass
class CacheEntry:
    """A single cache entry with metadata."""
    value: Any
    created_at: float
    ttl_seconds: int
    hits: int = 0

    @property
    def is_expired(self) -> bool:
        return (time.time() - self.created_at) > self.ttl_seconds

    @property
    def age_seconds(self) -> float:
        return time.time() - self.created_at


@dataclass
class CacheStats:
    """Cache statistics."""
    hits: int = 0
    misses: int = 0
    evictions: int = 0
    entries: int = 0

    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0


class CacheService:
    """Thread-safe in-memory cache with TTL."""

    def __init__(self, default_ttl: int = 300, max_entries: int = 10000):
        self._store: dict[str, CacheEntry] = {}
        self._lock = asyncio.Lock()
        self._default_ttl = default_ttl
        self._max_entries = max_entries
        self._stats = CacheStats()

    async def get(self, key: str) -> Optional[Any]:
        """Get a value from cache. Returns None if not found or expired."""
        async with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._stats.misses += 1
                return None
            if entry.is_expired:
                # Keep the old value: get_stale() may serve it when the provider
                # is slow or down. cleanup_expired() removes it later.
                self._stats.misses += 1
                return None
            entry.hits += 1
            self._stats.hits += 1
            return entry.value

    async def get_stale(self, key: str, max_age_seconds: float) -> Optional[Any]:
        """Return a value even when its TTL passed, if it is younger than max_age."""
        async with self._lock:
            entry = self._store.get(key)
            if entry is None or entry.age_seconds > max_age_seconds:
                return None
            return entry.value

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set a value in cache with optional custom TTL."""
        async with self._lock:
            # Evict oldest if at capacity
            if len(self._store) >= self._max_entries:
                self._evict_oldest()
            self._store[key] = CacheEntry(
                value=value,
                created_at=time.time(),
                ttl_seconds=ttl or self._default_ttl,
            )

    async def delete(self, key: str) -> bool:
        """Delete a specific cache key. Returns True if key existed."""
        async with self._lock:
            if key in self._store:
                del self._store[key]
                return True
            return False

    async def clear(self, prefix: Optional[str] = None) -> int:
        """Clear cache entries. If prefix is given, only clear matching keys."""
        async with self._lock:
            if prefix is None:
                count = len(self._store)
                self._store.clear()
                return count
            to_delete = [k for k in self._store if k.startswith(prefix)]
            for k in to_delete:
                del self._store[k]
            return len(to_delete)

    async def invalidate_pattern(self, pattern: str) -> int:
        """Invalidate all keys matching a prefix pattern."""
        return await self.clear(prefix=pattern)

    def _evict_oldest(self) -> None:
        """Evict the oldest entry."""
        if not self._store:
            return
        oldest_key = min(self._store, key=lambda k: self._store[k].created_at)
        del self._store[oldest_key]
        self._stats.evictions += 1

    def cleanup_expired(self) -> int:
        """Remove all expired entries. Returns count removed."""
        to_delete = [k for k, v in self._store.items() if v.is_expired]
        for k in to_delete:
            del self._store[k]
        self._stats.evictions += len(to_delete)
        return len(to_delete)

    @property
    def stats(self) -> CacheStats:
        return CacheStats(
            hits=self._stats.hits,
            misses=self._stats.misses,
            evictions=self._stats.evictions,
            entries=len(self._store),
        )

    @property
    def size(self) -> int:
        return len(self._store)


# Global cache instances
provider_cache = CacheService(default_ttl=300)  # 5 min for provider data
tracking_cache = CacheService(default_ttl=45)   # 45s for real-time tracking
prediction_cache = CacheService(default_ttl=600)  # 10 min for predictions
crowd_cache = CacheService(default_ttl=120)     # 2 min for crowd data


def get_provider_cache() -> CacheService:
    return provider_cache


def get_tracking_cache() -> CacheService:
    return tracking_cache


def get_prediction_cache() -> CacheService:
    return prediction_cache


def get_crowd_cache() -> CacheService:
    return crowd_cache
