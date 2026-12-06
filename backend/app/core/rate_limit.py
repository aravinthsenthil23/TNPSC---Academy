"""Redis-backed login rate limiter with in-memory fallback for isolated tests."""

from collections import defaultdict
import time

from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.exceptions import AppException


class LoginRateLimiter:
    """Sliding-window rate limiter protecting login and password reset endpoints."""

    _memory_attempts: dict[str, list[float]] = defaultdict(list)
    _memory_locks: dict[str, float] = {}

    def __init__(self) -> None:
        self.settings = get_settings()

    async def check_allowed(self, key: str) -> None:
        """Raise 429 if identifier/IP is currently rate-limited or locked out."""
        try:
            client = Redis.from_url(self.settings.effective_redis_url, socket_connect_timeout=1)
            try:
                lock_ttl = await client.ttl(f"auth:lock:{key}")
                if lock_ttl and lock_ttl > 0:
                    raise AppException(
                        "Too many authentication attempts. Please try again later.",
                        status_code=429,
                        error_code="RATE_LIMITED",
                    )
                return
            finally:
                await client.aclose()
        except AppException:
            raise
        except Exception:
            now = time.monotonic()
            locked_until = self._memory_locks.get(key, 0.0)
            if locked_until > now:
                raise AppException(
                    "Too many authentication attempts. Please try again later.",
                    status_code=429,
                    error_code="RATE_LIMITED",
                )

    async def record_failure(self, key: str) -> None:
        """Increment failed attempt counter and set temporary lock on threshold breach."""
        max_attempts = self.settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS
        window = self.settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS
        lockout = self.settings.LOGIN_LOCKOUT_SECONDS

        try:
            client = Redis.from_url(self.settings.effective_redis_url, socket_connect_timeout=1)
            try:
                attempts_key = f"auth:attempts:{key}"
                count = await client.incr(attempts_key)
                if count == 1:
                    await client.expire(attempts_key, window)
                if count >= max_attempts:
                    await client.setex(f"auth:lock:{key}", lockout, "1")
                    await client.delete(attempts_key)
                return
            finally:
                await client.aclose()
        except Exception:
            now = time.monotonic()
            recent = [t for t in self._memory_attempts[key] if now - t < window]
            recent.append(now)
            self._memory_attempts[key] = recent
            if len(recent) >= max_attempts:
                self._memory_locks[key] = now + lockout
                self._memory_attempts[key].clear()

    async def reset(self, key: str) -> None:
        """Clear rate-limit counters upon successful authentication."""
        try:
            client = Redis.from_url(self.settings.effective_redis_url, socket_connect_timeout=1)
            try:
                await client.delete(f"auth:attempts:{key}", f"auth:lock:{key}")
                return
            finally:
                await client.aclose()
        except Exception:
            self._memory_attempts.pop(key, None)
            self._memory_locks.pop(key, None)
