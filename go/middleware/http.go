// Package middleware provides HTTP middleware for rate-shield.
package middleware

import (
	"encoding/json"
	"fmt"
	"net/http"
	"strconv"
	"time"

	"github.com/progshubham/rate-shield/go/limiter"
)

// KeyFunc extracts a rate limit key from an HTTP request.
type KeyFunc func(r *http.Request) string

// DefaultKeyFunc extracts the client IP, respecting X-Forwarded-For.
func DefaultKeyFunc(r *http.Request) string {
	if forwarded := r.Header.Get("X-Forwarded-For"); forwarded != "" {
		return "ip:" + forwarded
	}
	return "ip:" + r.RemoteAddr
}

// Options configures the HTTP middleware.
type Options struct {
	Limiter    *limiter.RateLimiter
	KeyFunc    KeyFunc
	OnBreach   func(w http.ResponseWriter, r *http.Request, result *limiter.Result)
	ExemptPath func(path string) bool
}

// RateLimitMiddleware returns an http.Handler middleware.
//
// Usage:
//
//	rl := limiter.New(limiter.Options{Backend: backend, Limit: 100, Window: time.Minute})
//	mux.Handle("/api/", middleware.RateLimitMiddleware(middleware.Options{Limiter: rl})(handler))
func RateLimitMiddleware(opts Options) func(http.Handler) http.Handler {
	if opts.KeyFunc == nil {
		opts.KeyFunc = DefaultKeyFunc
	}
	if opts.OnBreach == nil {
		opts.OnBreach = defaultOnBreach
	}

	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if opts.ExemptPath != nil && opts.ExemptPath(r.URL.Path) {
				next.ServeHTTP(w, r)
				return
			}

			key := opts.KeyFunc(r)
			result, err := opts.Limiter.Check(r.Context(), key)
			if err != nil {
				// Fail open: allow on backend error (fail safe behavior)
				next.ServeHTTP(w, r)
				return
			}

			w.Header().Set("X-RateLimit-Limit", strconv.Itoa(result.Limit))
			w.Header().Set("X-RateLimit-Remaining", strconv.Itoa(result.Remaining))
			w.Header().Set("X-RateLimit-Reset", fmt.Sprintf("%d", result.ResetAt.Unix()))

			if !result.Allowed {
				opts.OnBreach(w, r, result)
				return
			}

			next.ServeHTTP(w, r)
		})
	}
}

func defaultOnBreach(w http.ResponseWriter, r *http.Request, result *limiter.Result) {
	retryAfter := int(result.RetryAfter / time.Second)
	w.Header().Set("Retry-After", strconv.Itoa(retryAfter))
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusTooManyRequests)
	json.NewEncoder(w).Encode(map[string]interface{}{
		"error":       "Too Many Requests",
		"retry_after": retryAfter,
	})
}
