from typing import Any, List, Optional

from rate_shield.backends.base import BaseBackend
from rate_shield.exceptions import BackendConnectionError


class RedisBackend(BaseBackend):
    """
    Redis-backed storage for rate limiting.

    Uses connection pooling and Lua scripts for atomic, race-condition-free operations.
    Designed for distributed systems where multiple app instances share state.

    Args:
        host: Redis host (default: localhost)
        port: Redis port (default: 6379)
        db: Redis database index (default: 0)
        password: Redis password (optional)
        url: Full Redis URL, e.g. redis://localhost:6379/0 (overrides host/port/db)
        connection_pool_size: Max connections in pool (default: 10)
        socket_timeout: Seconds before timeout (default: 0.5)

    Example:
        # By host/port
        backend = RedisBackend(host="redis.internal", port=6379)

        # By URL (recommended for production)
        backend = RedisBackend(url="redis://:password@redis.internal:6379/0")
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        db: int = 0,
        password: Optional[str] = None,
        url: Optional[str] = None,
        connection_pool_size: int = 10,
        socket_timeout: float = 0.5,
    ):
        try:
            import redis
        except ImportError:
            raise ImportError(
                "redis-py is required for RedisBackend. "
                "Install it with: pip install redis"
            )

        pool_kwargs = dict(
            max_connections=connection_pool_size,
            socket_timeout=socket_timeout,
            socket_connect_timeout=socket_timeout,
            decode_responses=False,
        )

        if url:
            pool = redis.ConnectionPool.from_url(url, **pool_kwargs)
        else:
            pool = redis.ConnectionPool(
                host=host, port=port, db=db, password=password, **pool_kwargs
            )

        self._client = redis.Redis(connection_pool=pool)
        self._script_cache: dict = {}

    def run_script(self, script: str, keys: List[str], args: List[Any]) -> Any:
        """Execute a Lua script atomically via Redis EVAL."""
        try:
            script_hash = hash(script)
            if script_hash not in self._script_cache:
                self._script_cache[script_hash] = self._client.register_script(script)
            return self._script_cache[script_hash](keys=keys, args=args)
        except Exception as e:
            raise BackendConnectionError(f"Redis error: {e}") from e

    def delete(self, key: str) -> None:
        try:
            self._client.delete(key)
        except Exception as e:
            raise BackendConnectionError(f"Redis error: {e}") from e

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())
        except Exception:
            return False
