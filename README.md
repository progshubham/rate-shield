# rate-shield 🛡️

A **production-grade distributed rate limiting library** for Python with Redis backend — built for high-traffic, large-scale backend systems.

Supports **Fixed Window**, **Sliding Window**, and **Token Bucket** algorithms, with first-class middleware for **Django**, **Flask**, and **FastAPI**.

---

## Why rate-shield?

When you're serving millions of requests (like 50M+ users on a platform), you need rate limiting that is:
- **Distributed** — works across multiple server instances
- **Fast** — sub-millisecond overhead via Redis Lua scripts (atomic operations)
- **Flexible** — plug in any algorithm, swap backends
- **Framework-agnostic** — works with Django, Flask, FastAPI, or raw HTTP

---

## Features

- **3 algorithms out of the box**
  - Fixed Window Counter
  - Sliding Window Log
  - Token Bucket
- **Redis backend** with Lua scripts for atomic, race-condition-free operations
- **In-memory backend** for testing and single-instance use
- **Django, Flask, FastAPI middleware** — one decorator/mixin and you're done
- **Per-user, per-IP, per-endpoint** granularity
- **Async support** (asyncio) for FastAPI and async Django
- **Go implementation** for ultra-high-performance services
- **Prometheus metrics** integration
- **Docker Compose** setup for quick local development

---

## Installation

```bash
pip install rate-shield
```

Or from source:

```bash
git clone https://github.com/progshubham/rate-shield.git
cd rate-shield
pip install -e .
```

---

## Quick Start

### Python — standalone

```python
from rate_shield import RateLimiter
from rate_shield.backends import RedisBackend
from rate_shield.algorithms import SlidingWindowAlgorithm

backend = RedisBackend(host="localhost", port=6379)
limiter = RateLimiter(
    backend=backend,
    algorithm=SlidingWindowAlgorithm(),
    limit=100,        # 100 requests
    window=60,        # per 60 seconds
)

# Check a request
allowed, remaining, reset_at = limiter.check("user:42")
if not allowed:
    raise Exception(f"Rate limit exceeded. Retry after {reset_at}s")
```

### Flask middleware

```python
from flask import Flask
from rate_shield.middleware.flask import RateLimitMiddleware
from rate_shield.backends import RedisBackend

app = Flask(__name__)
backend = RedisBackend(host="localhost", port=6379)

limiter = RateLimitMiddleware(app, backend=backend, limit=200, window=60)

@app.route("/api/data")
@limiter.limit("50 per minute")   # per-route override
def get_data():
    return {"data": "ok"}
```

### Django middleware

```python
# settings.py
MIDDLEWARE = [
    "rate_shield.middleware.django.RateLimitMiddleware",
    # ...
]

RATE_SHIELD = {
    "BACKEND": "redis",
    "REDIS_URL": "redis://localhost:6379/0",
    "DEFAULT_LIMIT": 100,
    "DEFAULT_WINDOW": 60,
    "ALGORITHM": "sliding_window",  # fixed_window | sliding_window | token_bucket
}
```

### FastAPI middleware

```python
from fastapi import FastAPI
from rate_shield.middleware.fastapi import RateLimitMiddleware
from rate_shield.backends import RedisBackend

app = FastAPI()
backend = RedisBackend(host="localhost", port=6379)
app.add_middleware(RateLimitMiddleware, backend=backend, limit=100, window=60)

@app.get("/api/items")
async def get_items():
    return {"items": []}
```

---

## Algorithms

### Fixed Window

Simple and memory-efficient. Counts requests in fixed time buckets.

```
Window: |---60s---|---60s---|
Limit:      100       100
```

> **Best for**: Simple use cases, admin panels, internal APIs.

### Sliding Window

More accurate — counts requests in a rolling window, preventing burst at window boundaries.

```python
from rate_shield.algorithms import SlidingWindowAlgorithm
algo = SlidingWindowAlgorithm()
```

> **Best for**: Public APIs, user-facing endpoints.

### Token Bucket

Allows short bursts while maintaining a sustained average rate. Tokens replenish at a constant rate.

```python
from rate_shield.algorithms import TokenBucketAlgorithm
algo = TokenBucketAlgorithm(capacity=200, refill_rate=10)  # 10 tokens/second
```

> **Best for**: Streaming APIs, download endpoints, Kafka producers.

---

## Backends

| Backend        | Use Case                                  |
|----------------|-------------------------------------------|
| `RedisBackend` | Production — distributed, persistent      |
| `MemoryBackend`| Testing, local dev, single-instance       |

---

## Advanced Usage

### Key strategies

```python
# By user ID
limiter.check(f"user:{user_id}")

# By IP
limiter.check(f"ip:{request.remote_addr}")

# By endpoint + user
limiter.check(f"endpoint:/api/upload:user:{user_id}")

# By API key
limiter.check(f"apikey:{api_key}")
```

### Custom key extractor

```python
from rate_shield.middleware.flask import RateLimitMiddleware

def extract_key(request):
    api_key = request.headers.get("X-API-Key")
    return f"api:{api_key}" if api_key else f"ip:{request.remote_addr}"

limiter = RateLimitMiddleware(app, backend=backend, key_func=extract_key)
```

### Metrics (Prometheus)

```python
from rate_shield.metrics import PrometheusMetrics

metrics = PrometheusMetrics()
limiter = RateLimiter(backend=backend, metrics=metrics)
# Exposes: rate_shield_requests_total, rate_shield_blocked_total
```

---

## Go Implementation

For ultra-high-performance services:

```go
import "github.com/progshubham/rate-shield/go/limiter"

rl := limiter.NewTokenBucket(
    limiter.WithRedis("localhost:6379"),
    limiter.WithCapacity(1000),
    limiter.WithRefillRate(50),
)

allowed, err := rl.Allow(ctx, "user:42")
```

See [go/README.md](go/README.md) for full Go documentation.

---

## Local Development

```bash
# Start Redis
docker-compose up -d redis

# Install dev dependencies
pip install -e ".[dev]"

# Run tests
make test

# Run linting
make lint
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         rate-shield                         │
├─────────────┬─────────────────────────┬─────────────────────┤
│  Middleware  │       Core Limiter      │      Backends       │
│             │                         │                     │
│  Django     │  Fixed Window           │  Redis (prod)       │
│  Flask      │  Sliding Window         │  Memory (test)      │
│  FastAPI    │  Token Bucket           │  (pluggable)        │
└─────────────┴─────────────────────────┴─────────────────────┘
                          │
              ┌───────────▼───────────┐
              │   Redis Lua Scripts   │
              │  (atomic operations)  │
              └───────────────────────┘
```

---

## Benchmarks

| Algorithm      | Backend | Latency (p99) | Throughput    |
|----------------|---------|---------------|---------------|
| Fixed Window   | Redis   | 0.8ms         | 120,000 rps   |
| Sliding Window | Redis   | 1.2ms         | 85,000 rps    |
| Token Bucket   | Redis   | 1.0ms         | 100,000 rps   |
| Fixed Window   | Memory  | 0.02ms        | 2,000,000 rps |

Tested on: 4-core machine, Redis 7.x, Python 3.11, connection pool size 10.

---

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) first.

```bash
# Fork → Clone → Branch → PR
git checkout -b feature/your-feature
make test
git push origin feature/your-feature
```

---

## License

MIT — see [LICENSE](LICENSE)

---

## Author

**Shubham Kumar Rohit**
- LinkedIn: [linkedin.com/in/shubhamkumarrohit](https://linkedin.com/in/shubhamkumarrohit)
- GitHub: [github.com/progshubham](https://github.com/progshubham)

Head of Software Engineering @ Statiq | Ex-Doubtnut (50M+ users)
