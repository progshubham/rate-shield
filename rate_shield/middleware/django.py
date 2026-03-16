"""
Django middleware for rate-shield.

Settings (settings.py):
    RATE_SHIELD = {
        "BACKEND": "redis",                         # "redis" or "memory"
        "REDIS_URL": "redis://localhost:6379/0",    # required if BACKEND = "redis"
        "DEFAULT_LIMIT": 100,
        "DEFAULT_WINDOW": 60,
        "ALGORITHM": "sliding_window",              # fixed_window | sliding_window | token_bucket
        "KEY_FUNC": "myapp.utils.get_rate_limit_key",  # optional dotted path
        "EXEMPT_PATHS": ["/health/", "/metrics/"],  # paths to skip
        "HEADER_LIMIT": "X-RateLimit-Limit",
        "HEADER_REMAINING": "X-RateLimit-Remaining",
        "HEADER_RESET": "X-RateLimit-Reset",
    }
"""

import importlib
from typing import Optional


def _get_algorithm(name: str):
    algorithms = {
        "fixed_window": "rate_shield.algorithms.fixed_window.FixedWindowAlgorithm",
        "sliding_window": "rate_shield.algorithms.sliding_window.SlidingWindowAlgorithm",
        "token_bucket": "rate_shield.algorithms.token_bucket.TokenBucketAlgorithm",
    }
    dotted = algorithms.get(name)
    if not dotted:
        raise ValueError(f"Unknown algorithm: '{name}'. Choose from: {list(algorithms)}")
    module_path, class_name = dotted.rsplit(".", 1)
    module = importlib.import_module(module_path)
    return getattr(module, class_name)()


def _import_dotted(dotted_path: str):
    module_path, attr = dotted_path.rsplit(".", 1)
    module = importlib.import_module(module_path)
    return getattr(module, attr)


class RateLimitMiddleware:
    """
    Django middleware for distributed rate limiting.

    Add to MIDDLEWARE in settings.py:
        MIDDLEWARE = [
            "rate_shield.middleware.django.RateLimitMiddleware",
            ...
        ]
    """

    def __init__(self, get_response):
        from django.conf import settings

        self.get_response = get_response
        config = getattr(settings, "RATE_SHIELD", {})

        limit = config.get("DEFAULT_LIMIT", 100)
        window = config.get("DEFAULT_WINDOW", 60)
        algo_name = config.get("ALGORITHM", "sliding_window")
        algorithm = _get_algorithm(algo_name)
        self.exempt_paths = set(config.get("EXEMPT_PATHS", []))

        self.header_limit = config.get("HEADER_LIMIT", "X-RateLimit-Limit")
        self.header_remaining = config.get("HEADER_REMAINING", "X-RateLimit-Remaining")
        self.header_reset = config.get("HEADER_RESET", "X-RateLimit-Reset")

        # Build backend
        backend_name = config.get("BACKEND", "redis")
        if backend_name == "redis":
            from rate_shield.backends.redis_backend import RedisBackend
            redis_url = config.get("REDIS_URL", "redis://localhost:6379/0")
            backend = RedisBackend(url=redis_url)
        elif backend_name == "memory":
            from rate_shield.backends.memory_backend import MemoryBackend
            backend = MemoryBackend()
        else:
            raise ValueError(f"Unknown backend: '{backend_name}'")

        from rate_shield.limiter import RateLimiter
        self._limiter = RateLimiter(
            backend=backend,
            limit=limit,
            window=window,
            algorithm=algorithm,
        )

        # Key extraction function
        key_func_path = config.get("KEY_FUNC")
        self._key_func = _import_dotted(key_func_path) if key_func_path else self._default_key_func

    def _default_key_func(self, request) -> str:
        """Extract IP from request, respecting X-Forwarded-For."""
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if x_forwarded_for:
            ip = x_forwarded_for.split(",")[0].strip()
        else:
            ip = request.META.get("REMOTE_ADDR", "unknown")
        return f"ip:{ip}"

    def __call__(self, request):
        if request.path in self.exempt_paths:
            return self.get_response(request)

        key = self._key_func(request)
        result = self._limiter.check(key)

        if not result.allowed:
            from django.http import JsonResponse
            response = JsonResponse(
                {"error": "Too Many Requests", "retry_after": result.retry_after},
                status=429,
            )
            response["Retry-After"] = str(int(result.retry_after or 0))
            return response

        response = self.get_response(request)
        response[self.header_limit] = str(result.limit)
        response[self.header_remaining] = str(result.remaining)
        response[self.header_reset] = str(int(result.reset_at))
        return response
