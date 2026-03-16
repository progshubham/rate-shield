package limiter

import (
	"context"
	"fmt"
	"time"

	"github.com/google/uuid"
)

const slidingWindowScript = `
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local cost = tonumber(ARGV[4])
local unique_id = ARGV[5]

local window_start = now - window
redis.call('ZREMRANGEBYSCORE', key, '-inf', window_start)

local count = redis.call('ZCARD', key)

if count + cost > limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_after = 0
    if oldest and #oldest > 0 then
        retry_after = window - (now - tonumber(oldest[2]))
    end
    return {0, 0, retry_after}
end

for i = 1, cost do
    redis.call('ZADD', key, now, unique_id .. ':' .. i)
end

redis.call('EXPIRE', key, window + 1)
local remaining = limit - count - cost
return {1, remaining, 0}
`

// SlidingWindow implements the Sliding Window Log algorithm.
// Accurate, no burst at boundaries. Memory: O(requests_per_window).
type SlidingWindow struct{}

// NewSlidingWindow returns a new SlidingWindow algorithm.
func NewSlidingWindow() *SlidingWindow {
	return &SlidingWindow{}
}

func (s *SlidingWindow) Check(ctx context.Context, backend Backend, key string, limit int, window time.Duration, cost int) (*Result, error) {
	now := float64(time.Now().UnixNano()) / 1e9
	windowSecs := window.Seconds()
	uid := fmt.Sprintf("%s", uuid.New().String())

	raw, err := backend.RunScript(ctx, slidingWindowScript, []string{key},
		now, windowSecs, limit, cost, uid,
	)
	if err != nil {
		return nil, fmt.Errorf("sliding window script error: %w", err)
	}

	return parseResult(raw, limit, window)
}

func parseResult(raw interface{}, limit int, window time.Duration) (*Result, error) {
	vals, ok := raw.([]interface{})
	if !ok || len(vals) < 3 {
		return nil, fmt.Errorf("unexpected script result: %v", raw)
	}

	allowed := toInt64(vals[0]) == 1
	remaining := int(toInt64(vals[1]))
	retryAfterSecs := toFloat64(vals[2])

	now := time.Now()
	return &Result{
		Allowed:    allowed,
		Limit:      limit,
		Remaining:  max(0, remaining),
		ResetAt:    now.Add(window),
		RetryAfter: time.Duration(retryAfterSecs * float64(time.Second)),
	}, nil
}

func toInt64(v interface{}) int64 {
	switch val := v.(type) {
	case int64:
		return val
	case float64:
		return int64(val)
	}
	return 0
}

func toFloat64(v interface{}) float64 {
	switch val := v.(type) {
	case float64:
		return val
	case int64:
		return float64(val)
	}
	return 0
}

func max(a, b int) int {
	if a > b {
		return a
	}
	return b
}
