"""
Flask middleware and decorator for rate-shield.

Usage:
    app = Flask(__name__)
    backend = RedisBackend(url="redis://localhost:6379")
    limiter = FlaskRateLimiter(app, backend=backend, limit=100, window=60)

    @app.route("/api/data")
    @limiter.limit("50 per minute")
    def get_data():
        return {"data": "ok"}
"""

import re
from functools import wraps
from typing import Callable, Optional

from rate_shield.limiter import RateLimiter
from rate_shield.algorithms.sliding_window import SlidingWindowAlgorithm


def _default_key_func(request) -> str:
    """Extract rate limit key from request. Falls back to IP."""
    return f"ip:{request.remote_addr}"


def _parse_limit_string(limit_str: str):
    """Parse '50 per minute' or '100 per hour' into (limit, window_seconds)."""
    patterns = {
        "second": 1, "seconds": 1,
        "minute": 60, "minutes": 60,
        "hour": 3600, "hours": 3600,
        "day": 86400, "days": 86400,
    }
    match = re.match(r"(\d+)\s+per\s+(\w+)", limit_str.strip().lower())
    if not match:
        raise ValueError(f"Invalid limit string: '{limit_str}'. Use format: '100 per minute'")
    count = int(match.group(1))
    unit = match.group(2)
    if unit not in patterns:
        raise ValueError(f"Unknown time unit: '{unit}'")
    return count, patterns[unit]


class FlaskRateLimiter:
    """
    Flask integration for rate-shield.

    Provides both global middleware (via init_app) and per-route decorators.
    Headers X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset
    are automatically added to responses.
    """

    def __init__(
        self,
        app=None,
        backend=None,
        limit: int = 100,
        window: int = 60,
        algorithm=None,
        key_func: Optional[Callable] = None,
        on_breach=None,
    ):
        self._backend = backend
        self._limit = limit
        self._window = window
        self._algorithm = algorithm or SlidingWindowAlgorithm()
        self._key_func = key_func or _default_key_func
        self._on_breach = on_breach
        self._limiter = None

        if app and backend:
            self.init_app(app)

    def init_app(self, app):
        """Attach rate limiting to a Flask app instance."""
        self._limiter = RateLimiter(
            backend=self._backend,
            limit=self._limit,
            window=self._window,
            algorithm=self._algorithm,
        )

        @app.before_request
        def _check_rate_limit():
            from flask import request, jsonify
            key = self._key_func(request)
            result = self._limiter.check(key)

            request._rate_limit_result = result

            if not result.allowed:
                if self._on_breach:
                    return self._on_breach(result)
                response = jsonify({
                    "error": "Too Many Requests",
                    "retry_after": result.retry_after,
                })
                response.status_code = 429
                response.headers["Retry-After"] = str(int(result.retry_after or 0))
                return response

        @app.after_request
        def _add_rate_limit_headers(response):
            from flask import request, g
            result = getattr(request, "_rate_limit_result", None)
            if result:
                response.headers["X-RateLimit-Limit"] = str(result.limit)
                response.headers["X-RateLimit-Remaining"] = str(result.remaining)
                response.headers["X-RateLimit-Reset"] = str(int(result.reset_at))
            return response

    def limit(self, limit_str: str, key_func: Optional[Callable] = None):
        """
        Per-route rate limit decorator.

        @limiter.limit("50 per minute")
        def my_view():
            ...
        """
        route_limit, route_window = _parse_limit_string(limit_str)
        route_key_func = key_func or self._key_func

        def decorator(f):
            @wraps(f)
            def wrapped(*args, **kwargs):
                from flask import request, jsonify
                route_limiter = RateLimiter(
                    backend=self._backend,
                    limit=route_limit,
                    window=route_window,
                    algorithm=self._algorithm,
                )
                key = route_key_func(request)
                result = route_limiter.check(f"{request.endpoint}:{key}")

                if not result.allowed:
                    response = jsonify({
                        "error": "Too Many Requests",
                        "retry_after": result.retry_after,
                    })
                    response.status_code = 429
                    response.headers["Retry-After"] = str(int(result.retry_after or 0))
                    return response

                return f(*args, **kwargs)
            return wrapped
        return decorator


# Alias
RateLimitMiddleware = FlaskRateLimiter
