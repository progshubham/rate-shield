import math

from rate_shield.algorithms.base import BaseAlgorithm
from rate_shield.result import RateLimitResult

# Lua script for atomic fixed window increment + TTL set
_FIXED_WINDOW_LUA = """
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local cost = tonumber(ARGV[2])
local window = tonumber(ARGV[3])

local current = redis.call('GET', key)
if current == false then
    redis.call('SET', key, cost, 'EX', window)
    return {1, limit - cost, window}
end

current = tonumber(current)
if current + cost > limit then
    local ttl = redis.call('TTL', key)
    return {0, 0, ttl}
end

redis.call('INCRBY', key, cost)
local ttl = redis.call('TTL', key)
return {1, limit - current - cost, ttl}
"""


class FixedWindowAlgorithm(BaseAlgorithm):
    """
    Fixed Window Counter algorithm.

    Counts requests in discrete, non-overlapping time windows.
    Simple and memory-efficient, but allows 2x burst at window boundaries.

    Best for: Admin panels, internal APIs, batch jobs.
    """

    def check(self, backend, key, limit, window, cost, now) -> RateLimitResult:
        window_key = f"{key}:{int(now // window)}"
        reset_at = (math.floor(now / window) + 1) * window

        result = backend.run_script(_FIXED_WINDOW_LUA, keys=[window_key], args=[limit, cost, window])

        allowed = bool(result[0])
        remaining = max(0, int(result[1]))
        ttl = int(result[2])
        actual_reset_at = now + ttl

        return RateLimitResult(
            allowed=allowed,
            limit=limit,
            remaining=remaining,
            reset_at=actual_reset_at,
            retry_after=ttl if not allowed else None,
        )
