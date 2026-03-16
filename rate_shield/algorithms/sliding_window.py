from rate_shield.algorithms.base import BaseAlgorithm
from rate_shield.result import RateLimitResult

# Lua script for atomic sliding window using sorted sets.
# Each request is recorded as a score=timestamp member.
# Old entries outside the window are pruned on each check.
_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local cost = tonumber(ARGV[4])
local unique_id = ARGV[5]

-- Remove entries outside the sliding window
local window_start = now - window
redis.call('ZREMRANGEBYSCORE', key, '-inf', window_start)

-- Count current requests in the window
local count = redis.call('ZCARD', key)

if count + cost > limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_after = 0
    if oldest and #oldest > 0 then
        retry_after = window - (now - tonumber(oldest[2]))
    end
    return {0, 0, retry_after}
end

-- Add new entries (one per cost unit, with unique IDs)
for i = 1, cost do
    redis.call('ZADD', key, now, unique_id .. ':' .. i)
end

-- Set TTL to avoid memory leaks
redis.call('EXPIRE', key, window + 1)

local remaining = limit - count - cost
return {1, remaining, 0}
"""


class SlidingWindowAlgorithm(BaseAlgorithm):
    """
    Sliding Window Log algorithm.

    Tracks individual request timestamps in a sorted set.
    More accurate than Fixed Window — no burst at window boundaries.

    Memory: O(requests_per_window) per key.
    Best for: Public APIs, user-facing endpoints, payment APIs.
    """

    def check(self, backend, key, limit, window, cost, now) -> RateLimitResult:
        import uuid
        unique_id = str(uuid.uuid4()).replace("-", "")

        result = backend.run_script(
            _SLIDING_WINDOW_LUA,
            keys=[key],
            args=[now, window, limit, cost, unique_id],
        )

        allowed = bool(result[0])
        remaining = max(0, int(result[1]))
        retry_after = float(result[2]) if not allowed else None

        return RateLimitResult(
            allowed=allowed,
            limit=limit,
            remaining=remaining,
            reset_at=now + window,
            retry_after=retry_after,
        )
