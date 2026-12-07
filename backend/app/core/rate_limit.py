"""Lightweight in-memory sliding-window rate limiter for login attempts."""

from collections import defaultdict, deque
from threading import Lock
import time


class LoginRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client IP and email."""

    def __init__(self, max_attempts: int = 10, window_seconds: int = 60) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        bucket = self._attempts[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        return bucket

    def is_limited(self, key: str, max_attempts: int | None = None) -> bool:
        """Return True if the key has exceeded the allowed attempt count."""
        limit = max_attempts if max_attempts is not None else self.max_attempts
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(key, now)
            return len(bucket) >= limit

    def record_failure(self, key: str) -> None:
        """Record a failed login attempt for the key."""
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(key, now)
            bucket.append(now)

    def clear(self, key: str) -> None:
        """Clear recorded failures on successful login."""
        with self._lock:
            self._attempts.pop(key, None)

    def reset_all(self) -> None:
        """Reset all tracked rate-limit buckets (used in automated tests)."""
        with self._lock:
            self._attempts.clear()


login_rate_limiter = LoginRateLimiter()
