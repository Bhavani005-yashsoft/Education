"""Startup configuration validation. Fail fast with a clear message."""

import os
from typing import List, Tuple

BROKER_REQUIRED = {
    "megabull": ["MEGABULL_API_KEY", "MEGABULL_BASE_URL"],
    "upstox": ["UPSTOX_ACCESS_TOKEN"],
    "angelone": ["ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_PASSWORD", "ANGEL_TOTP"],
    "yfinance": [],
}


def validate_env() -> Tuple[bool, List[str]]:
    errors: List[str] = []
    broker = os.getenv("BROKER", "megabull").strip().lower()
    for key in BROKER_REQUIRED.get(broker, ["MEGABULL_API_KEY", "MEGABULL_BASE_URL"]):
        val = os.getenv(key, "").strip()
        if not val:
            errors.append(f"Missing required env var: {key}")
    base = os.getenv("MEGABULL_BASE_URL", "").strip()
    if base and "trade.megabull.in" in base:
        errors.append("MEGABULL_BASE_URL must be https://api.megabull.in, not trade.megabull.in")
    if base and not base.startswith("https://"):
        errors.append("MEGABULL_BASE_URL must use https")
    dry_run = os.getenv("DRY_RUN", "True").strip().lower()
    if dry_run not in ("true", "false", "1", "0", "yes", "no"):
        errors.append("DRY_RUN must be true or false")
    return (len(errors) == 0, errors)


def is_live_armed() -> bool:
    return os.getenv("ALLOW_LIVE_ORDERS", "false").strip().lower() in ("1", "true", "yes", "y")


def is_dry_run() -> bool:
    return os.getenv("DRY_RUN", "True").strip().lower() in ("1", "true", "yes", "y")


def fail_if_invalid() -> None:
    ok, errors = validate_env()
    if not ok:
        raise RuntimeError("Configuration invalid:\n" + "\n".join(f"  - {e}" for e in errors))
