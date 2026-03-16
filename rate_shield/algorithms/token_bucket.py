from rate_shield.algorithms.base import BaseAlgorithm
from rate_shield.result import RateLimitResult

# Lua script for Token Bucket.
# Stores: {tokens, last_refill_timestamp} as a Redis hash.
_TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local now = tonumber(ARGV[4])
local window = tonumber(ARGV[5])

local bucket = redis.call('HMGET', key, 'tokens', 'last_refill')
local tokens = tonumber(bucket[1]) or capacity
local last_refill = tonumber(bucket[2]) or now

-- Refill tokens based on elapsed time
local elapsed = now - last_refill
local new_tokens = math.min(capacity, tokens + elapsed * refill_rate)

if new_tokens < cost then
    local wait = (cost - new_tokens) / refill_rate
    redis.call('HMSET', key, 'tokens', new_tokens, 'last_refill', now)
    redis.call('EXPIRE', key, window)
    return {0, math.floor(new_tokens), wait}
end

new_tokens = new_tokens - cost
redis.call('HMSET', key, 'tokens', new_tokens, 'last_refill', now)
redis.call('EXPIRE', key, window)

return {1, math.floor(new_tokens), 0}
"""


class TokenBucketAlgorithm(BaseAlgorithm):
    """
    Token Bucket algorithm.

    Tokens are added to the bucket at a constant rate (refill_rate tokens/second).
    Requests consume tokens. Allows bursts up to the bucket capacity.

    Args:
        capacity: Maximum number of tokens (burst capacity).
        refill_rate: Tokens added per second.

    Best for: APIs with variable request costs, streaming endpoints,
              download APIs, Kafka producer throttling.
    """

    def __init__(self, capacity: int = None, refill_rate: float = None):
        self.capacity = capacity  # None = use limit from RateLimiter
        self.refill_rate = refill_rate  # None = limit/window

    def check(self, backend, key, limit, window, cost, now) -> RateLimitResult:
        capacity = self.capacity or limit
        refill_rate = self.refill_rate or (limit / window)

        result = backend.run_script(
            _TOKEN_BUCKET_LUA,
            keys=[key],
            args=[capacity, refill_rate, cost, now, window * 2],
        )

        allowed = bool(result[0])
        remaining = max(0, int(result[1]))
        retry_after = float(result[2]) if not allowed else None

        return RateLimitResult(
            allowed=allowed,
            limit=capacity,
            remaining=remaining,
            reset_at=now + (retry_after or 0),
            retry_after=retry_after,
        )
