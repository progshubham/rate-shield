"""
In-memory backend for testing and single-instance use.
NOT suitable for distributed deployments — use RedisBackend in production.
"""

import time
import threading
from typing import Any, Dict, List, Optional

from rate_shield.backends.base import BaseBackend


class MemoryBackend(BaseBackend):
    """
    Thread-safe in-memory backend.

    Implements the same Lua script semantics as RedisBackend using
    Python dicts + threading locks, making it drop-in compatible for tests.

    Usage:
        backend = MemoryBackend()
        limiter = RateLimiter(backend=backend, limit=100, window=60)
    """

    def __init__(self):
        self._store: Dict[str, Any] = {}
        self._lock = threading.Lock()

    def run_script(self, script: str, keys: List[str], args: List[Any]) -> Any:
        """Simulate Redis Lua execution using Python logic."""
        with self._lock:
            # Detect which script to run based on content signature
            if "ZREMRANGEBYSCORE" in script:
                return self._sliding_window(keys, args)
            elif "HMGET" in script:
                return self._token_bucket(keys, args)
            else:
                return self._fixed_window(keys, args)

    def _fixed_window(self, keys: List[str], args: List[Any]) -> List:
        key = keys[0]
        limit = int(args[0])
        cost = int(args[1])
        window = int(args[2])
        now = time.time()

        entry = self._store.get(key)
        if entry is None or entry["expires_at"] <= now:
            self._store[key] = {"count": cost, "expires_at": now + window}
            return [1, limit - cost, window]

        current = entry["count"]
        if current + cost > limit:
            ttl = entry["expires_at"] - now
            return [0, 0, ttl]

        entry["count"] += cost
        ttl = entry["expires_at"] - now
        return [1, limit - entry["count"], ttl]

    def _sliding_window(self, keys: List[str], args: List[Any]) -> List:
        key = keys[0]
        now = float(args[0])
        window = float(args[1])
        limit = int(args[2])
        cost = int(args[3])
        unique_id = args[4]

        window_start = now - window
        entry = self._store.get(key, [])
        # Prune old entries
        entry = [e for e in entry if e[1] > window_start]

        count = len(entry)
        if count + cost > limit:
            retry_after = 0.0
            if entry:
                retry_after = window - (now - entry[0][1])
            self._store[key] = entry
            return [0, 0, retry_after]

        for i in range(cost):
            entry.append((f"{unique_id}:{i}", now))
        self._store[key] = entry
        return [1, limit - count - cost, 0]

    def _token_bucket(self, keys: List[str], args: List[Any]) -> List:
        key = keys[0]
        capacity = float(args[0])
        refill_rate = float(args[1])
        cost = float(args[2])
        now = float(args[3])

        entry = self._store.get(key, {"tokens": capacity, "last_refill": now})
        elapsed = now - entry["last_refill"]
        tokens = min(capacity, entry["tokens"] + elapsed * refill_rate)

        if tokens < cost:
            wait = (cost - tokens) / refill_rate
            self._store[key] = {"tokens": tokens, "last_refill": now}
            return [0, int(tokens), wait]

        tokens -= cost
        self._store[key] = {"tokens": tokens, "last_refill": now}
        return [1, int(tokens), 0]

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def ping(self) -> bool:
        return True

    def clear(self) -> None:
        """Clear all stored rate limit data (useful in tests)."""
        with self._lock:
            self._store.clear()
