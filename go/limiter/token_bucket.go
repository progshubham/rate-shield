package limiter

import (
	"context"
	"fmt"
	"time"
)

const tokenBucketScript = `
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local now = tonumber(ARGV[4])
local ttl = tonumber(ARGV[5])

local bucket = redis.call('HMGET', key, 'tokens', 'last_refill')
local tokens = tonumber(bucket[1]) or capacity
local last_refill = tonumber(bucket[2]) or now

local elapsed = now - last_refill
local new_tokens = math.min(capacity, tokens + elapsed * refill_rate)

if new_tokens < cost then
    local wait = (cost - new_tokens) / refill_rate
    redis.call('HMSET', key, 'tokens', new_tokens, 'last_refill', now)
    redis.call('EXPIRE', key, ttl)
    return {0, math.floor(new_tokens), wait}
end

new_tokens = new_tokens - cost
redis.call('HMSET', key, 'tokens', new_tokens, 'last_refill', now)
redis.call('EXPIRE', key, ttl)
return {1, math.floor(new_tokens), 0}
`

// TokenBucket implements the Token Bucket algorithm.
// Allows short bursts (up to capacity) while maintaining a sustained average.
// Ideal for streaming APIs, download endpoints, Kafka producer throttling.
type TokenBucket struct {
	Capacity   int     // Max tokens (burst capacity)
	RefillRate float64 // Tokens added per second
}

// NewTokenBucket creates a Token Bucket limiter.
// If capacity is 0, it uses the RateLimiter's limit.
// If refillRate is 0, it defaults to limit/window.
func NewTokenBucket(capacity int, refillRate float64) *TokenBucket {
	return &TokenBucket{Capacity: capacity, RefillRate: refillRate}
}

func (t *TokenBucket) Check(ctx context.Context, backend Backend, key string, limit int, window time.Duration, cost int) (*Result, error) {
	capacity := t.Capacity
	if capacity == 0 {
		capacity = limit
	}
	refillRate := t.RefillRate
	if refillRate == 0 {
		refillRate = float64(limit) / window.Seconds()
	}

	now := float64(time.Now().UnixNano()) / 1e9
	ttl := int(window.Seconds() * 2)

	raw, err := backend.RunScript(ctx, tokenBucketScript, []string{key},
		capacity, refillRate, cost, now, ttl,
	)
	if err != nil {
		return nil, fmt.Errorf("token bucket script error: %w", err)
	}

	vals, ok := raw.([]interface{})
	if !ok || len(vals) < 3 {
		return nil, fmt.Errorf("unexpected script result: %v", raw)
	}

	allowed := toInt64(vals[0]) == 1
	remaining := max(0, int(toInt64(vals[1])))
	retryAfterSecs := toFloat64(vals[2])

	now2 := time.Now()
	return &Result{
		Allowed:    allowed,
		Limit:      capacity,
		Remaining:  remaining,
		ResetAt:    now2.Add(time.Duration(retryAfterSecs * float64(time.Second))),
		RetryAfter: time.Duration(retryAfterSecs * float64(time.Second)),
	}, nil
}
