import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    """Per-key limit over a rolling window. In-process: with several backend replicas each
    replica enforces its own window (acceptable for a single-server deployment)."""

    def __init__(self, max_events: int, window_seconds: float) -> None:
        self._max_events = max_events
        self._window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        events = self._events[key]
        while events and now - events[0] > self._window_seconds:
            events.popleft()
        if len(events) >= self._max_events:
            return False
        events.append(now)
        return True
