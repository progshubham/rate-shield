from dataclasses import dataclass
from typing import Optional


@dataclass
class RateLimitResult:
    """Result of a rate limit check."""

    allowed: bool
    limit: int
    remaining: int
    reset_at: float       # Unix timestamp when the window resets
    retry_after: Optional[float] = None  # Seconds to wait if blocked

    def __bool__(self) -> bool:
        return self.allowed
