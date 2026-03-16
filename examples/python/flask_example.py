"""
Flask example: Per-route and global rate limiting with rate-shield.

Run:
    pip install rate-shield[flask]
    docker-compose up -d redis
    python examples/python/flask_example.py
"""

from flask import Flask, jsonify, request
from rate_shield.backends import RedisBackend
from rate_shield.middleware.flask import FlaskRateLimiter

app = Flask(__name__)
backend = RedisBackend(url="redis://localhost:6379/0")

# Global limiter: 200 requests/minute per IP
limiter = FlaskRateLimiter(
    app,
    backend=backend,
    limit=200,
    window=60,
)


@app.route("/api/public")
def public_endpoint():
    """Public endpoint — uses global 200/min limit."""
    return jsonify({"data": "public data", "user": request.remote_addr})


@app.route("/api/upload")
@limiter.limit("10 per minute")  # Stricter per-route limit
def upload_endpoint():
    """Upload endpoint — 10/min per IP."""
    return jsonify({"status": "uploaded"})


@app.route("/api/search")
@limiter.limit("30 per minute")
def search_endpoint():
    """Search endpoint — 30/min per IP."""
    query = request.args.get("q", "")
    return jsonify({"results": [], "query": query})


@app.route("/health")
def health():
    return jsonify({"status": "ok", "redis": backend.ping()})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
