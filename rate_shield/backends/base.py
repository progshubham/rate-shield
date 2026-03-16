from abc import ABC, abstractmethod
from typing import Any, List


class BaseBackend(ABC):
    """Abstract base class for rate limit storage backends."""

    @abstractmethod
    def run_script(self, script: str, keys: List[str], args: List[Any]) -> Any:
        """Execute an atomic Lua script (or equivalent)."""
        ...

    @abstractmethod
    def delete(self, key: str) -> None:
        """Delete a key (used for resetting limits)."""
        ...

    @abstractmethod
    def ping(self) -> bool:
        """Health check. Returns True if backend is reachable."""
        ...
