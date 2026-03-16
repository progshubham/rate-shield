"""
FastAPI example: Async rate limiting with rate-shield.

Run:
    pip install rate-shield[fastapi] uvicorn
    docker-compose up -d redis
    uvicorn examples.python.fastapi_example:app --reload
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from rate_shield.backends import RedisBackend
from rate_shield.middleware.fastapi import RateLimitMiddleware
from rate_shield.algorithms import TokenBucketAlgorithm

app = FastAPI(title="rate-shield FastAPI Example")

backend = RedisBackend(url="redis://localhost:6379/0")

# Global middleware: 100 req/min sliding window per IP
app.add_middleware(
    RateLimitMiddleware,
    backend=backend,
    limit=100,
    window=60,
    exempt_paths=["/health", "/docs", "/openapi.json"],
)


@app.get("/api/items")
async def get_items():
    """General endpoint — 100/min global limit."""
    return {"items": ["item1", "item2", "item3"]}


@app.get("/api/stream")
async def stream_data(request: Request):
    """
    Streaming endpoint with Token Bucket — allows bursts.
    Uses a separate limiter instance for this endpoint.
    """
    from rate_shield.limiter import RateLimiter
    stream_limiter = RateLimiter(
        backend=backend,
        limit=50,
        window=60,
        algorithm=TokenBucketAlgorithm(capacity=20, refill_rate=5.0),
        key_prefix="stream",
    )
    ip = request.client.host
    result = await stream_limiter.async_check(f"ip:{ip}")
    if not result.allowed:
        return JSONResponse(
            status_code=429,
            content={"error": "Too Many Requests", "retry_after": result.retry_after},
        )
    return {"data": "streaming...", "remaining": result.remaining}


@app.get("/health")
async def health():
    return {"status": "ok", "redis": backend.ping()}
