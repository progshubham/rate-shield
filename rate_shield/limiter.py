import time
from typing import Optional, TYPE_CHECKING

from rate_shield.result import RateLimitResult
from rate_shield.exceptions import RateLimitExceeded

if TYPE_CHECKING:
    from rate_shield.backends.base import BaseBackend
    from rate_shield.algorithms.base import BaseAlgorithm


class RateLimiter:
    """
    Core rate limiter. Combines a backend (Redis, memory) with an algorithm
    (fixed window, sliding window, token bucket).

    Usage:
        backend = RedisBackend(host="localhost", port=6379)
        limiter = RateLimiter(backend=backend, limit=100, window=60)
        result = limiter.check("user:42")
    """

    def __init__(
        self,
        backend: "BaseBackend",
        limit: int,
        window: int,
        algorithm: Optional["BaseAlgorithm"] = None,
        raise_on_limit: bool = False,
        key_prefix: str = "rs",
    ):
        """
        Args:
            backend: Storage backend (Redis or in-memory).
            limit: Max number of requests allowed per window.
            window: Time window in seconds.
            algorithm: Rate limiting algorithm. Defaults to SlidingWindowAlgorithm.
            raise_on_limit: If True, raises RateLimitExceeded instead of returning result.
            key_prefix: Prefix for all Redis keys.
        """
        from rate_shield.algorithms.sliding_window import SlidingWindowAlgorithm

        self.backend = backend
        self.limit = limit
        self.window = window
        self.algorithm = algorithm or SlidingWindowAlgorithm()
        self.raise_on_limit = raise_on_limit
        self.key_prefix = key_prefix

    def check(self, key: str, cost: int = 1) -> RateLimitResult:
        """
        Check if a request is allowed.

        Args:
            key: Unique identifier (e.g., "user:42", "ip:1.2.3.4").
            cost: Number of tokens/requests this call consumes (default 1).

        Returns:
            RateLimitResult with allowed, remaining, reset_at, retry_after.

        Raises:
            RateLimitExceeded: if raise_on_limit=True and limit is exceeded.
        """
        full_key = f"{self.key_prefix}:{key}"
        result = self.algorithm.check(
            backend=self.backend,
            key=full_key,
            limit=self.limit,
            window=self.window,
            cost=cost,
            now=time.time(),
        )

        if not result.allowed and self.raise_on_limit:
            raise RateLimitExceeded(
                key=key,
                retry_after=result.retry_after or 0,
                limit=self.limit,
            )

        return result

    async def async_check(self, key: str, cost: int = 1) -> RateLimitResult:
        """Async version of check() for use with asyncio frameworks."""
        full_key = f"{self.key_prefix}:{key}"
        result = await self.algorithm.async_check(
            backend=self.backend,
            key=full_key,
            limit=self.limit,
            window=self.window,
            cost=cost,
            now=time.time(),
        )

        if not result.allowed and self.raise_on_limit:
            raise RateLimitExceeded(
                key=key,
                retry_after=result.retry_after or 0,
                limit=self.limit,
            )

        return result

    def reset(self, key: str) -> None:
        """Clear the rate limit counter for a specific key."""
        full_key = f"{self.key_prefix}:{key}"
        self.backend.delete(full_key)
