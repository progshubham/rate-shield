"""Unit tests for rate limiting algorithms using MemoryBackend."""

import time
import pytest

from rate_shield.backends.memory_backend import MemoryBackend
from rate_shield.algorithms.fixed_window import FixedWindowAlgorithm
from rate_shield.algorithms.sliding_window import SlidingWindowAlgorithm
from rate_shield.algorithms.token_bucket import TokenBucketAlgorithm
from rate_shield.limiter import RateLimiter


@pytest.fixture
def backend():
    b = MemoryBackend()
    yield b
    b.clear()


class TestFixedWindow:
    def test_allows_requests_within_limit(self, backend):
        limiter = RateLimiter(backend=backend, limit=5, window=60,
                              algorithm=FixedWindowAlgorithm())
        for _ in range(5):
            result = limiter.check("user:1")
            assert result.allowed

    def test_blocks_requests_over_limit(self, backend):
        limiter = RateLimiter(backend=backend, limit=3, window=60,
                              algorithm=FixedWindowAlgorithm())
        for _ in range(3):
            limiter.check("user:2")
        result = limiter.check("user:2")
        assert not result.allowed
        assert result.remaining == 0
        assert result.retry_after is not None and result.retry_after > 0

    def test_remaining_decrements(self, backend):
        limiter = RateLimiter(backend=backend, limit=10, window=60,
                              algorithm=FixedWindowAlgorithm())
        r1 = limiter.check("user:3")
        assert r1.remaining == 9
        r2 = limiter.check("user:3")
        assert r2.remaining == 8

    def test_different_keys_isolated(self, backend):
        limiter = RateLimiter(backend=backend, limit=2, window=60,
                              algorithm=FixedWindowAlgorithm())
        limiter.check("user:a")
        limiter.check("user:a")
        result_a = limiter.check("user:a")
        assert not result_a.allowed

        result_b = limiter.check("user:b")
        assert result_b.allowed  # Different key, unaffected

    def test_reset_clears_counter(self, backend):
        limiter = RateLimiter(backend=backend, limit=2, window=60,
                              algorithm=FixedWindowAlgorithm())
        limiter.check("user:reset")
        limiter.check("user:reset")
        assert not limiter.check("user:reset").allowed

        limiter.reset("user:reset")
        assert limiter.check("user:reset").allowed


class TestSlidingWindow:
    def test_allows_within_limit(self, backend):
        limiter = RateLimiter(backend=backend, limit=5, window=60,
                              algorithm=SlidingWindowAlgorithm())
        for _ in range(5):
            assert limiter.check("sw:1").allowed

    def test_blocks_over_limit(self, backend):
        limiter = RateLimiter(backend=backend, limit=3, window=60,
                              algorithm=SlidingWindowAlgorithm())
        for _ in range(3):
            limiter.check("sw:2")
        assert not limiter.check("sw:2").allowed

    def test_result_has_correct_fields(self, backend):
        limiter = RateLimiter(backend=backend, limit=10, window=60,
                              algorithm=SlidingWindowAlgorithm())
        result = limiter.check("sw:3")
        assert result.allowed
        assert result.limit == 10
        assert result.remaining == 9
        assert result.reset_at > time.time()

    def test_cost_greater_than_one(self, backend):
        limiter = RateLimiter(backend=backend, limit=10, window=60,
                              algorithm=SlidingWindowAlgorithm())
        result = limiter.check("sw:cost", cost=5)
        assert result.allowed
        assert result.remaining == 5

        result2 = limiter.check("sw:cost", cost=6)
        assert not result2.allowed  # Only 5 remaining, need 6


class TestTokenBucket:
    def test_allows_initial_requests(self, backend):
        algo = TokenBucketAlgorithm(capacity=10, refill_rate=1.0)
        limiter = RateLimiter(backend=backend, limit=10, window=60, algorithm=algo)
        for _ in range(10):
            assert limiter.check("tb:1").allowed

    def test_blocks_when_bucket_empty(self, backend):
        algo = TokenBucketAlgorithm(capacity=3, refill_rate=0.1)
        limiter = RateLimiter(backend=backend, limit=3, window=60, algorithm=algo)
        for _ in range(3):
            limiter.check("tb:2")
        result = limiter.check("tb:2")
        assert not result.allowed
        assert result.retry_after is not None and result.retry_after > 0


class TestRateLimiter:
    def test_raises_on_limit_exceeded(self, backend):
        from rate_shield.exceptions import RateLimitExceeded
        limiter = RateLimiter(backend=backend, limit=1, window=60,
                              raise_on_limit=True)
        limiter.check("raise:1")
        with pytest.raises(RateLimitExceeded) as exc_info:
            limiter.check("raise:1")
        assert "raise:1" in str(exc_info.value)

    def test_key_prefix_isolation(self, backend):
        limiter_a = RateLimiter(backend=backend, limit=2, window=60, key_prefix="app_a")
        limiter_b = RateLimiter(backend=backend, limit=2, window=60, key_prefix="app_b")

        limiter_a.check("user:1")
        limiter_a.check("user:1")
        assert not limiter_a.check("user:1").allowed

        assert limiter_b.check("user:1").allowed  # Different prefix, unaffected
