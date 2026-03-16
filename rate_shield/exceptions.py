class RateLimitExceeded(Exception):
    """Raised when a rate limit is exceeded."""

    def __init__(self, key: str, retry_after: float, limit: int):
        self.key = key
        self.retry_after = retry_after
        self.limit = limit
        super().__init__(
            f"Rate limit exceeded for '{key}'. "
            f"Limit: {limit}. Retry after {retry_after:.1f}s."
        )


class BackendConnectionError(Exception):
    """Raised when the rate limit backend is unreachable."""
    pass


class ConfigurationError(Exception):
    """Raised for invalid rate-shield configuration."""
    pass
