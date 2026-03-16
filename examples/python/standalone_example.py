"""
Standalone example: Use rate-shield without any web framework.
Shows all three algorithms with a Redis backend.

Run:
    pip install rate-shield
    docker-compose up -d redis
    python examples/python/standalone_example.py
"""

from rate_shield import RateLimiter
from rate_shield.backends import RedisBackend, MemoryBackend
from rate_shield.algorithms import (
    FixedWindowAlgorithm,
    SlidingWindowAlgorithm,
    TokenBucketAlgorithm,
)


def demo_fixed_window():
    print("\n=== Fixed Window ===")
    backend = MemoryBackend()
    limiter = RateLimiter(backend=backend, limit=5, window=60,
                          algorithm=FixedWindowAlgorithm())

    for i in range(7):
        result = limiter.check("user:demo")
        status = "✓ ALLOWED" if result.allowed else "✗ BLOCKED"
        print(f"  Request {i+1}: {status} | remaining={result.remaining}")


def demo_sliding_window():
    print("\n=== Sliding Window ===")
    backend = MemoryBackend()
    limiter = RateLimiter(backend=backend, limit=5, window=60,
                          algorithm=SlidingWindowAlgorithm())

    for i in range(7):
        result = limiter.check("user:demo")
        status = "✓ ALLOWED" if result.allowed else f"✗ BLOCKED (retry in {result.retry_after:.1f}s)"
        print(f"  Request {i+1}: {status} | remaining={result.remaining}")


def demo_token_bucket():
    print("\n=== Token Bucket (capacity=5, refill=2/s) ===")
    import time
    backend = MemoryBackend()
    limiter = RateLimiter(
        backend=backend,
        limit=5,
        window=60,
        algorithm=TokenBucketAlgorithm(capacity=5, refill_rate=2.0),
    )

    print("  Consuming 5 tokens:")
    for i in range(5):
        result = limiter.check("user:tb")
        print(f"    Request {i+1}: {'✓ ALLOWED' if result.allowed else '✗ BLOCKED'} | tokens_left={result.remaining}")

    print("  Attempting 6th (should block):")
    result = limiter.check("user:tb")
    print(f"    Request 6: {'✓ ALLOWED' if result.allowed else f'✗ BLOCKED (retry in {result.retry_after:.2f}s)'}")

    print("  Waiting 1 second for refill (2 tokens)...")
    time.sleep(1)
    print("  Now requesting 2:")
    for i in range(2):
        result = limiter.check("user:tb")
        print(f"    Request {i+7}: {'✓ ALLOWED' if result.allowed else '✗ BLOCKED'} | tokens_left={result.remaining}")


def demo_redis():
    print("\n=== Redis Backend ===")
    try:
        backend = RedisBackend(host="localhost", port=6379)
        if not backend.ping():
            print("  Redis not available, skipping.")
            return

        limiter = RateLimiter(backend=backend, limit=10, window=60)
        result = limiter.check("user:redis_demo")
        print(f"  Redis check: {'✓ ALLOWED' if result.allowed else '✗ BLOCKED'} | remaining={result.remaining}")
    except Exception as e:
        print(f"  Redis error: {e}")


if __name__ == "__main__":
    demo_fixed_window()
    demo_sliding_window()
    demo_token_bucket()
    demo_redis()
    print("\nDone!")
