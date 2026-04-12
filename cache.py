"""
cache.py
────────
TTL-based in-memory query cache.

Avoids redundant LLM calls for repeated identical questions.
Thread-safe via a simple threading.Lock (suitable for a single-process uvicorn).

Usage:
    cache = QueryCache(ttl_seconds=300)
    result = cache.get("how many patients?")  # None on miss
    cache.set("how many patients?", response_dict)
"""

from __future__ import annotations

import os
import time
import threading
import logging
from typing import Any

logger = logging.getLogger(__name__)

# ── Default TTL (can be overridden by env var) ────────────────────────────────
DEFAULT_TTL = int(os.getenv("CACHE_TTL_SECONDS", "300"))


class QueryCache:
    """
    A simple, thread-safe, TTL-based in-memory cache keyed by normalised
    question strings.

    Attributes:
        ttl_seconds: How long (in seconds) a cached entry is considered fresh.
    """

    def __init__(self, ttl_seconds: int = DEFAULT_TTL) -> None:
        self.ttl_seconds = ttl_seconds
        # _store: { normalised_key: (payload, inserted_at_timestamp) }
        self._store: dict[str, tuple[Any, float]] = {}
        self._lock = threading.Lock()
        logger.info("QueryCache initialised (TTL=%ds).", ttl_seconds)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _normalize(self, question: str) -> str:
        """Normalise question for cache key: lowercase + collapse whitespace."""
        return " ".join(question.lower().split())

    def _is_fresh(self, inserted_at: float) -> bool:
        return (time.time() - inserted_at) < self.ttl_seconds

    # ── Public API ────────────────────────────────────────────────────────────

    def get(self, question: str) -> Any | None:
        """
        Return cached result for *question* or None on a cache miss / expiry.
        """
        key = self._normalize(question)
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            payload, inserted_at = entry
            if not self._is_fresh(inserted_at):
                # Expired — evict lazily
                del self._store[key]
                logger.debug("Cache expired for key: %r", key)
                return None
            logger.debug("Cache hit for key: %r", key)
            return payload

    def set(self, question: str, result: Any) -> None:
        """Store *result* in the cache under the normalised *question* key."""
        key = self._normalize(question)
        with self._lock:
            self._store[key] = (result, time.time())
        logger.debug("Cache set for key: %r", key)

    def clear(self) -> None:
        """Remove all cached entries."""
        with self._lock:
            self._store.clear()
        logger.info("QueryCache cleared.")

    def size(self) -> int:
        """Return the number of currently cached entries (including expired ones)."""
        with self._lock:
            return len(self._store)

    def purge_expired(self) -> int:
        """Remove all expired entries. Returns count of purged items."""
        now = time.time()
        with self._lock:
            expired_keys = [
                k for k, (_, ts) in self._store.items()
                if (now - ts) >= self.ttl_seconds
            ]
            for k in expired_keys:
                del self._store[k]
        if expired_keys:
            logger.debug("Purged %d expired cache entries.", len(expired_keys))
        return len(expired_keys)


# ── Module-level singleton (imported by main.py) ──────────────────────────────
query_cache = QueryCache()
