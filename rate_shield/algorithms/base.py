from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rate_shield.backends.base import BaseBackend
    from rate_shield.result import RateLimitResult


class BaseAlgorithm(ABC):
    """Base class for all rate limiting algorithms."""

    @abstractmethod
    def check(
        self,
        backend: "BaseBackend",
        key: str,
        limit: int,
        window: int,
        cost: int,
        now: float,
    ) -> "RateLimitResult":
        """Synchronous rate limit check."""
        ...

    async def async_check(
        self,
        backend: "BaseBackend",
        key: str,
        limit: int,
        window: int,
        cost: int,
        now: float,
    ) -> "RateLimitResult":
        """Async rate limit check. Override in backends that support async."""
        return self.check(backend, key, limit, window, cost, now)
