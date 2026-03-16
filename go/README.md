# rate-shield — Go

High-performance Go implementation of rate-shield.

## Installation

```bash
go get github.com/progshubham/rate-shield/go
```

## Usage

```go
package main

import (
    "context"
    "fmt"
    "net/http"
    "time"

    "github.com/progshubham/rate-shield/go/limiter"
    "github.com/progshubham/rate-shield/go/middleware"
)

func main() {
    // Create Redis backend
    backend := limiter.NewRedisBackend(limiter.RedisOptions{
        Addr:     "localhost:6379",
        PoolSize: 10,
    })

    // Create rate limiter (Sliding Window, 100 req/min)
    rl := limiter.New(limiter.Options{
        Backend:   backend,
        Algorithm: limiter.NewSlidingWindow(),
        Limit:     100,
        Window:    time.Minute,
    })

    // HTTP middleware
    mux := http.NewServeMux()
    mux.HandleFunc("/api/", func(w http.ResponseWriter, r *http.Request) {
        fmt.Fprintln(w, `{"status":"ok"}`)
    })

    handler := middleware.RateLimitMiddleware(middleware.Options{
        Limiter: rl,
    })(mux)

    http.ListenAndServe(":8080", handler)
}
```

## Algorithms

| Algorithm | Constructor |
|-----------|------------|
| Sliding Window | `limiter.NewSlidingWindow()` |
| Token Bucket | `limiter.NewTokenBucket(capacity, refillRate)` |

## Benchmarks

```
BenchmarkSlidingWindow-8    85234    14us/op
BenchmarkTokenBucket-8      97621    12us/op
```
