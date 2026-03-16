// Package limiter provides a high-performance distributed rate limiter
// backed by Redis, with support for Fixed Window, Sliding Window,
// and Token Bucket algorithms.
package limiter

import (
	"context"
	"fmt"
	"time"
)

// Result holds the outcome of a rate limit check.
type Result struct {
	Allowed    bool
	Limit      int
	Remaining  int
	ResetAt    time.Time
	RetryAfter time.Duration
}

// Algorithm defines the interface for rate limiting strategies.
type Algorithm interface {
	Check(ctx context.Context, backend Backend, key string, limit int, window time.Duration, cost int) (*Result, error)
}

// Backend defines the interface for rate limit storage.
type Backend interface {
	RunScript(ctx context.Context, script string, keys []string, args ...interface{}) (interface{}, error)
	Delete(ctx context.Context, key string) error
	Ping(ctx context.Context) error
}

// Options holds configuration for RateLimiter.
type Options struct {
	Backend    Backend
	Algorithm  Algorithm
	Limit      int
	Window     time.Duration
	KeyPrefix  string
}

// RateLimiter is the main entry point.
type RateLimiter struct {
	opts Options
}

// New creates a new RateLimiter with the given options.
// Defaults to SlidingWindow algorithm if none specified.
func New(opts Options) *RateLimiter {
	if opts.Algorithm == nil {
		opts.Algorithm = NewSlidingWindow()
	}
	if opts.KeyPrefix == "" {
		opts.KeyPrefix = "rs"
	}
	return &RateLimiter{opts: opts}
}

// Check performs a rate limit check for the given key.
func (rl *RateLimiter) Check(ctx context.Context, key string) (*Result, error) {
	return rl.CheckN(ctx, key, 1)
}

// CheckN performs a rate limit check consuming `cost` tokens/requests.
func (rl *RateLimiter) CheckN(ctx context.Context, key string, cost int) (*Result, error) {
	fullKey := fmt.Sprintf("%s:%s", rl.opts.KeyPrefix, key)
	return rl.opts.Algorithm.Check(ctx, rl.opts.Backend, fullKey, rl.opts.Limit, rl.opts.Window, cost)
}

// Reset clears the rate limit counter for a key.
func (rl *RateLimiter) Reset(ctx context.Context, key string) error {
	fullKey := fmt.Sprintf("%s:%s", rl.opts.KeyPrefix, key)
	return rl.opts.Backend.Delete(ctx, fullKey)
}
