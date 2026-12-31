"""Each worker process keeps its own breaker. The lock only guards state changes."""
import threading
import time

CLOSED = "closed"
OPEN = "open"
HALF_OPEN = "half_open"


class CircuitBreaker:
    def __init__(self, failure_threshold=5, open_seconds=30):
        self.failure_threshold = failure_threshold
        self.open_seconds = open_seconds
        self._lock = threading.Lock()
        self.reset()

    def reset(self):
        with self._lock:
            self._generation = object()
            self.state = CLOSED
            self.failures = 0
            self.opened_at = None

    def acquire(self, config=None):
        """Return None to refuse a call, or a token to check when the call finishes."""
        with self._lock:
            if config is not None:
                self.failure_threshold = config["FAILURE_THRESHOLD"]
                self.open_seconds = config["OPEN_SECONDS"]
            if self.state == HALF_OPEN:
                return None
            if self.state == OPEN:
                if time.monotonic() < self.opened_at + self.open_seconds:
                    return None
                self.state = HALF_OPEN
            return self._generation

    def allow(self):
        return self.acquire() is not None

    def record_success(self, token=None):
        with self._lock:
            if token is not None and token is not self._generation:
                return
            self.state = CLOSED
            self.failures = 0
            self.opened_at = None

    def record_failure(self, token=None):
        with self._lock:
            if token is not None and token is not self._generation:
                return
            self.failures += 1
            if self.state == HALF_OPEN or self.failures >= self.failure_threshold:
                self.state = OPEN
                self.opened_at = time.monotonic()
                self._generation = object()

    def cancel(self, token):
        """A budget refusal leaves the trial available without restarting the cooldown."""
        with self._lock:
            if token is self._generation and self.state == HALF_OPEN:
                self.state = OPEN
