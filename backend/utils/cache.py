import time
import threading
from typing import Any, Callable
from loguru import logger


class TTLCache:
    def __init__(self, default_ttl: int = 60, max_size: int = 100):
        self._cache: dict[str, tuple[Any, float]] = {}
        self._default_ttl = default_ttl
        self._max_size = max_size
        self._lock = threading.Lock()

    def get(self, key: str) -> Any | None:
        with self._lock:
            if key in self._cache:
                value, expire_at = self._cache[key]
                if time.time() < expire_at:
                    return value
                del self._cache[key]
        return None

    def set(self, key: str, value: Any, ttl: int | None = None):
        with self._lock:
            if len(self._cache) >= self._max_size:
                oldest_key = min(self._cache, key=lambda k: self._cache[k][1])
                del self._cache[oldest_key]
            self._cache[key] = (value, time.time() + (ttl or self._default_ttl))

    def invalidate(self, key: str):
        with self._lock:
            self._cache.pop(key, None)

    def invalidate_pattern(self, pattern: str):
        with self._lock:
            keys_to_remove = [k for k in self._cache if pattern in k]
            for k in keys_to_remove:
                del self._cache[k]

    def clear(self):
        with self._lock:
            self._cache.clear()

    def cached(self, ttl: int | None = None, key_prefix: str = ""):
        def decorator(func: Callable):
            def wrapper(*args, **kwargs):
                cache_key = f"{key_prefix or func.__name__}:{args}:{sorted(kwargs.items())}"
                result = self.get(cache_key)
                if result is not None:
                    return result
                result = func(*args, **kwargs)
                self.set(cache_key, result, ttl=ttl)
                return result
            wrapper.__wrapped__ = func
            return wrapper
        return decorator


stats_cache = TTLCache(default_ttl=30, max_size=50)
dashboard_cache = TTLCache(default_ttl=60, max_size=20)
