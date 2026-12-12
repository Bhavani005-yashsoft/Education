"""Data freshness checks (fail closed on stale data)."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict


def is_stale(last_update: datetime, market_hours: bool = True, threshold_min: int = None) -> bool:
    if last_update is None:
        return True
    if threshold_min is None:
        threshold_min = 5 if market_hours else 60 * 24
    now = datetime.now(timezone.utc)
    if last_update.tzinfo is None:
        last_update = last_update.replace(tzinfo=timezone.utc)
    return (now - last_update) > timedelta(minutes=threshold_min)


def check_ohlcv_freshness(df, max_age_days: int = 3) -> bool:
    if df is None or df.empty:
        return False
    try:
        last_idx = df.index[-1]
        if hasattr(last_idx, "to_pydatetime"):
            last_idx = last_idx.to_pydatetime()
        now = datetime.now(timezone.utc)
        if last_idx.tzinfo is None:
            last_idx = last_idx.replace(tzinfo=timezone.utc)
        return (now - last_idx) <= timedelta(days=max_age_days)
    except Exception:
        return False
