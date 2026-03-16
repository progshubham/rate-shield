"""
Integration tests for RedisBackend.
Requires a running Redis instance (set REDIS_URL env var or use default localhost:6379).
"""

import os
import pytest

from rate_shield.backends.redis_backend import RedisBackend
from rate_shield.algorithms.sliding_window import SlidingWindowAlgorithm
from rate_shield.algorithms.fixed_window import FixedWindowAlgorithm
from rate_shield.algorithms.token_bucket import TokenBucketAlgorithm
from rate_shield.limiter import RateLimiter

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/15")  # DB 15 for tests


@pytest.fixture(scope="module")
def redis_backend():
    backend = RedisBackend(url=REDIS_URL)
    if not backend.ping():
        pytest.skip("Redis not available")
    yield backend


@pytest.fixture(autouse=True)
def cleanup(redis_backend):
    yield
    # Nothing to clean — keys expire naturally; use short windows in tests


class TestRedisSlidingWindow:
    def test_basic_rate_limit(self, redis_backend):
        limiter = RateLimiter(
            backend=redis_backend,
            limit=5, window=10,
            algorithm=SlidingWindowAlgorithm(),
            key_prefix="integration_test",
        )
        key = "test_basic_sw"
        results = [limiter.check(key) for _ in range(6)]

        assert all(r.allowed for r in results[:5])
        assert not results[5].allowed

    def test_concurrent_safety(self, redis_backend):
        """Lua script ensures atomicity even under concurrent access."""
        import threading

        limiter = RateLimiter(
            backend=redis_backend,
            limit=10, window=30,
            algorithm=SlidingWindowAlgorithm(),
            key_prefix="concurrent_test",
        )
        key = "concurrent_key"
        allowed_count = [0]
        lock = threading.Lock()

        def make_request():
            result = limiter.check(key)
            if result.allowed:
                with lock:
                    allowed_count[0] += 1

        threads = [threading.Thread(target=make_request) for _ in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert allowed_count[0] == 10, f"Expected 10 allowed, got {allowed_count[0]}"


class TestRedisFixedWindow:
    def test_fixed_window_basics(self, redis_backend):
        limiter = RateLimiter(
            backend=redis_backend,
            limit=3, window=10,
            algorithm=FixedWindowAlgorithm(),
            key_prefix="fw_test",
        )
        key = "fw_basic"
        for _ in range(3):
            assert limiter.check(key).allowed
        assert not limiter.check(key).allowed


class TestRedisTokenBucket:
    def test_token_bucket_basics(self, redis_backend):
        algo = TokenBucketAlgorithm(capacity=5, refill_rate=0.5)
        limiter = RateLimiter(
            backend=redis_backend,
            limit=5, window=10,
            algorithm=algo,
            key_prefix="tb_test",
        )
        key = "tb_basic"
        for _ in range(5):
            assert limiter.check(key).allowed
        assert not limiter.check(key).allowed

    def test_token_bucket_refills(self, redis_backend):
        import time
        algo = TokenBucketAlgorithm(capacity=2, refill_rate=10.0)  # Fast refill
        limiter = RateLimiter(
            backend=redis_backend,
            limit=2, window=10,
            algorithm=algo,
            key_prefix="tb_refill",
        )
        key = "tb_refill_key"
        limiter.check(key)
        limiter.check(key)
        assert not limiter.check(key).allowed

        time.sleep(0.15)  # Wait for refill (10 tokens/sec → 0.1s per token)
        assert limiter.check(key).allowed
