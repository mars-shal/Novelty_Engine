import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class Cache:
    """A thread-safe, optionally persistent key-value cache."""

    def __init__(self, persist_path: str | None = None):
        """Initialise the cache, optionally loading from a persistent file.

        Args:
            persist_path: Optional path to a JSON file for persistence.
        """
        self._memory: dict[str, Any] = {}
        self._lock = threading.Lock()
        self._persist_path = persist_path
        if persist_path:
            self._load_from_disk()

    def _load_from_disk(self):
        """Load cached data from the persistence file on disk."""
        path = Path(self._persist_path)
        if path.exists():
            try:
                with open(path) as f:
                    self._memory = json.load(f)
                logger.info("Loaded %d cache entries from %s", len(self._memory), self._persist_path)
            except Exception as e:
                logger.warning("Failed to load cache from %s: %s", self._persist_path, e)

    def _save_to_disk(self):
        """Persist the current in-memory cache to the JSON file."""
        if not self._persist_path:
            return
        try:
            os.makedirs(os.path.dirname(self._persist_path) or ".", exist_ok=True)
            with open(self._persist_path, "w") as f:
                json.dump(self._memory, f)
        except Exception as e:
            logger.warning("Failed to persist cache: %s", e)

    def get(self, key: str) -> Any | None:
        """Retrieve a value from the cache.

        Args:
            key: The cache key.

        Returns:
            The cached value, or None if the key is not present.
        """
        with self._lock:
            return self._memory.get(key)

    def set(self, key: str, value: Any):
        """Store a value in the cache, optionally persisting every 10 writes.

        Args:
            key: The cache key.
            value: The value to store.
        """
        with self._lock:
            self._memory[key] = value
            if self._persist_path and len(self._memory) % 10 == 0:
                self._save_to_disk()

    def has(self, key: str) -> bool:
        """Check whether a key exists in the cache.

        Args:
            key: The cache key.

        Returns:
            True if the key is present, False otherwise.
        """
        with self._lock:
            return key in self._memory

    def clear(self):
        """Clear all entries from the cache and persist if configured."""
        with self._lock:
            self._memory.clear()
            if self._persist_path:
                self._save_to_disk()

    def save(self):
        """Force-persist the cache to disk if a persistence path is configured."""
        with self._lock:
            if self._persist_path:
                self._save_to_disk()

    def __len__(self) -> int:
        """Return the number of entries in the cache."""
        with self._lock:
            return len(self._memory)


_global_cache: Cache | None = None


def get_cache(persist_path: str | None = None) -> Cache:
    """Return the global Cache singleton, creating it if necessary.

    Args:
        persist_path: Optional persistence path for the cache.

    Returns:
        The global Cache instance.
    """
    global _global_cache
    if _global_cache is None:
        _global_cache = Cache(persist_path=persist_path)
    return _global_cache
