"""In-memory key-value store with per-key expiry.

This is the only stateful component: it owns the data dict and the expiry table,
so it is modelled as a class rather than free functions.
"""

import time
from fnmatch import fnmatchcase

from redis_lite.exceptions import NotAnIntegerError


class KeyValueStore:
    """A single-threaded, in-memory string store with optional TTLs."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}
        self._expiry: dict[str, float] = {}

    def get(self, *, key: str) -> str | None:
        """Return the value for `key`, or None if missing or expired."""
        if self._is_expired(key=key):
            self._evict(key=key)
            return None
        return self._data.get(key)

    def set(self, *, key: str, value: str) -> None:
        """Store `value` under `key`, clearing any prior expiry."""
        self._data[key] = value
        self._expiry.pop(key, None)

    def delete(self, *, key: str) -> bool:
        """Remove `key`; return True if it existed."""
        self._expiry.pop(key, None)
        return self._data.pop(key, None) is not None

    def exists(self, *, key: str) -> bool:
        """Return True if `key` is present and not expired."""
        return self.get(key=key) is not None

    def incr(self, *, key: str) -> int:
        """Increment the integer at `key` by one, treating missing as zero."""
        current = self.get(key=key)
        try:
            value = int(current) if current is not None else 0
        except ValueError as exc:
            raise NotAnIntegerError("value is not an integer or out of range") from exc
        updated = value + 1
        self.set(key=key, value=str(updated))
        return updated

    def set_expiry(self, *, key: str, seconds: int) -> bool:
        """Set a TTL on `key`; return True if `key` exists."""
        if not self.exists(key=key):
            return False
        self._expiry[key] = time.monotonic() + seconds
        return True

    def ttl(self, *, key: str) -> int:
        """Return remaining TTL in whole seconds, -2 if missing, -1 if no TTL."""
        if not self.exists(key=key):
            return -2
        if key not in self._expiry:
            return -1
        return max(0, int(self._expiry[key] - time.monotonic()))

    def keys(self, *, pattern: str | None = None) -> tuple[str, ...]:
        """Return live keys, optionally filtered by a glob-style `pattern`."""
        live = tuple(key for key in tuple(self._data) if not self._is_expired(key=key))
        if pattern is None:
            return live
        return tuple(key for key in live if fnmatchcase(key, pattern))

    def _is_expired(self, *, key: str) -> bool:
        deadline = self._expiry.get(key)
        return deadline is not None and time.monotonic() >= deadline

    def _evict(self, *, key: str) -> None:
        self._data.pop(key, None)
        self._expiry.pop(key, None)
