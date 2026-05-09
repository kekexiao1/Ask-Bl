import time
from collections import defaultdict


class RateLimiter:
    """简单的内存滑动窗口限流器。"""

    def __init__(self, max_requests: int = 20, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._windows: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> tuple[bool, int]:
        """返回 (是否允许, 还需等待秒数)。"""
        now = time.time()
        cutoff = now - self.window_seconds
        timestamps = self._windows[key]
        timestamps[:] = [t for t in timestamps if t > cutoff]
        if len(timestamps) >= self.max_requests:
            wait = int(timestamps[0] + self.window_seconds - now) + 1
            return False, wait
        timestamps.append(now)
        return True, 0
