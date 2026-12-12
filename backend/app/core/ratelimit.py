"""Simple in-process rate limiting and security headers middleware.

The limiter is a fixed-window counter per client IP. It is adequate for a
single-process deployment and needs Redis to work across several workers.
"""
import time
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.config import settings
from starlette.requests import Request
from starlette.responses import JSONResponse

WINDOW_SECONDS = 60


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limit API requests per client IP in a fixed 60 second window."""

    def __init__(self, app, limit: int = 120):
        super().__init__(app)
        self.limit = max(limit, 1)
        self._hits: dict[str, tuple[int, int]] = defaultdict(lambda: (0, 0))

    def _client_key(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        # Health checks and docs must never be limited. Tests disable the
        # limiter because the suite sends hundreds of requests from one IP.
        if (
            settings.APP_ENV == "test"
            or not path.startswith("/api/")
            or path.startswith("/api/v1/health")
        ):
            return await call_next(request)

        now = int(time.time())
        window = now // WINDOW_SECONDS
        key = self._client_key(request)
        count, stored_window = self._hits[key]
        if stored_window != window:
            count = 0
        count += 1
        self._hits[key] = (count, window)

        if count > self.limit:
            retry_after = WINDOW_SECONDS - (now % WINDOW_SECONDS)
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Try again shortly."},
                headers={"Retry-After": str(retry_after)},
            )
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.limit)
        response.headers["X-RateLimit-Remaining"] = str(max(self.limit - count, 0))
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add conservative security headers to every response."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(self), camera=(), microphone=()"
        )
        return response
