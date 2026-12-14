import time


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float):
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = {}

    def allow(self, client_id: str) -> bool:
        if self.limit <= 0:
            return False
        now = time.monotonic()
        kept = [t for t in self._hits.get(client_id, ()) if now - t < self.window_seconds]
        if len(kept) >= self.limit:
            self._hits[client_id] = kept
            return False
        kept.append(now)
        self._hits[client_id] = kept
        return True
