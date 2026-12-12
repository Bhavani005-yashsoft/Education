"""Simple in-memory + file cache for market data."""

import json
import os
import time
from typing import Any, Optional

_CACHE: dict = {}


def get(key: str, ttl: int = 300) -> Optional[Any]:
    if key in _CACHE:
        val, ts = _CACHE[key]
        if time.time() - ts < ttl:
            return val
    return None


def set(key: str, val: Any) -> None:
    _CACHE[key] = (val, time.time())


def clear() -> None:
    _CACHE.clear()
