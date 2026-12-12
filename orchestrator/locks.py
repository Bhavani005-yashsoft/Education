"""Simple in-process job lock."""

import threading

_lock = threading.Lock()


class JobLock:
    def __init__(self):
        self._lock = threading.Lock()

    def acquire(self, blocking: bool = False) -> bool:
        return self._lock.acquire(blocking=blocking)

    def release(self) -> None:
        try:
            self._lock.release()
        except RuntimeError:
            pass

    def __enter__(self):
        self.acquire(blocking=True)
        return self

    def __exit__(self, *a):
        self.release()
