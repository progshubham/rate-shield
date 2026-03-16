"""
FastAPI / Starlette middleware for rate-shield.

Usage:
    app = FastAPI()
    backend = RedisBackend(url="redis://localhost:6379")
    app.add_middleware(RateLimitMiddleware, backend=backend, limit=100, window=60)

Per-route with dependency injection:
    from rate_shield.middleware.fastapi import rate_limit

    @app.get("/api/items")
    async def get_items(request: Request, _=Depends(rate_limit("50 per minute"))):
        return {"items": []}
"""

import re
from typing import Callable, Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


def _default_key_func(request: Request) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return f"ip:{forwarded_for.split(',')[0].strip()}"
    return f"ip:{request.client.host if request.client else 'unknown'}"


def _parse_limit_string(limit_str: str):
    patterns = {
        "second": 1, "seconds": 1,
        "minute": 60, "minutes": 60,
        "hour": 3600, "hours": 3600,
        "day": 86400, "days": 86400,
    }
    match = re.match(r"(\d+)\s+per\s+(\w+)", limit_str.strip().lower())
    if not match:
        raise ValueError(f"Invalid limit string: '{limit_str}'")
    count = int(match.group(1))
    unit = match.group(2)
    return count, patterns[unit]


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Starlette/FastAPI ASGI middleware for rate-shield.
    Supports async natively.
    """

    def __init__(
        self,
        app,
        backend,
        limit: int = 100,
        window: int = 60,
        algorithm=None,
        key_func: Optional[Callable] = None,
        exempt_paths: Optional[list] = None,
    ):
        super().__init__(app)
        from rate_shield.limiter import RateLimiter
        from rate_shield.algorithms.sliding_window import SlidingWindowAlgorithm

        self._limiter = RateLimiter(
            backend=backend,
            limit=limit,
            window=window,
            algorithm=algorithm or SlidingWindowAlgorithm(),
        )
        self._key_func = key_func or _default_key_func
        self._exempt_paths = set(exempt_paths or [])

    async def dispatch(self, request: Request, call_next):
        if request.url.path in self._exempt_paths:
            return await call_next(request)

        key = self._key_func(request)
        result = await self._limiter.async_check(key)

        if not result.allowed:
            return JSONResponse(
                status_code=429,
                content={"error": "Too Many Requests", "retry_after": result.retry_after},
                headers={"Retry-After": str(int(result.retry_after or 0))},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(result.limit)
        response.headers["X-RateLimit-Remaining"] = str(result.remaining)
        response.headers["X-RateLimit-Reset"] = str(int(result.reset_at))
        return response


def rate_limit(limit_str: str, backend=None, key_func: Optional[Callable] = None):
    """
    FastAPI dependency for per-route rate limiting.

    Usage:
        @app.get("/upload")
        async def upload(request: Request, _=Depends(rate_limit("10 per minute"))):
            ...
    """
    from fastapi import Depends
    from rate_shield.limiter import RateLimiter
    from rate_shield.algorithms.sliding_window import SlidingWindowAlgorithm

    route_limit, route_window = _parse_limit_string(limit_str)

    async def _dependency(request: Request):
        if not backend:
            raise RuntimeError("rate_limit() dependency requires a backend. Pass backend=your_backend.")

        limiter = RateLimiter(
            backend=backend,
            limit=route_limit,
            window=route_window,
            algorithm=SlidingWindowAlgorithm(),
        )
        kf = key_func or _default_key_func
        key = f"{request.url.path}:{kf(request)}"
        result = await limiter.async_check(key)

        if not result.allowed:
            raise JSONResponse(
                status_code=429,
                content={"error": "Too Many Requests", "retry_after": result.retry_after},
            )
        return result

    return Depends(_dependency)
