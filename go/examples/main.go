package main

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"time"

	"github.com/progshubham/rate-shield/go/limiter"
	"github.com/progshubham/rate-shield/go/middleware"
)

func main() {
	// 1. Create Redis backend
	backend := limiter.NewRedisBackend(limiter.RedisOptions{
		Addr:     "localhost:6379",
		PoolSize: 10,
	})

	// Health check
	ctx := context.Background()
	if err := backend.Ping(ctx); err != nil {
		log.Fatalf("Redis connection failed: %v", err)
	}
	fmt.Println("Connected to Redis")

	// 2. Example 1: Sliding Window (default, most accurate)
	slidingLimiter := limiter.New(limiter.Options{
		Backend:   backend,
		Algorithm: limiter.NewSlidingWindow(),
		Limit:     100,
		Window:    time.Minute,
		KeyPrefix: "myapp",
	})

	result, err := slidingLimiter.Check(ctx, "user:42")
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Sliding Window — Allowed: %v, Remaining: %d\n", result.Allowed, result.Remaining)

	// 3. Example 2: Token Bucket (for burst-tolerant APIs)
	tokenLimiter := limiter.New(limiter.Options{
		Backend: backend,
		Algorithm: limiter.NewTokenBucket(
			200,  // burst capacity
			10.0, // refill: 10 tokens/second
		),
		Limit:     600, // sustained: 600/min
		Window:    time.Minute,
		KeyPrefix: "myapp",
	})

	result2, _ := tokenLimiter.Check(ctx, "user:42")
	fmt.Printf("Token Bucket  — Allowed: %v, Remaining: %d\n", result2.Allowed, result2.Remaining)

	// 4. HTTP server with rate limiting middleware
	mux := http.NewServeMux()

	apiLimiter := limiter.New(limiter.Options{
		Backend: backend,
		Limit:   50,
		Window:  time.Minute,
	})

	apiHandler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		fmt.Fprintln(w, `{"status":"ok","data":"hello world"}`)
	})

	rateLimited := middleware.RateLimitMiddleware(middleware.Options{
		Limiter: apiLimiter,
		KeyFunc: func(r *http.Request) string {
			// Rate limit by API key header, fallback to IP
			if apiKey := r.Header.Get("X-API-Key"); apiKey != "" {
				return "api:" + apiKey
			}
			return middleware.DefaultKeyFunc(r)
		},
	})(apiHandler)

	mux.Handle("/api/", rateLimited)
	mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprintln(w, `{"status":"healthy"}`)
	})

	fmt.Println("Server listening on :8080")
	log.Fatal(http.ListenAndServe(":8080", mux))
}
