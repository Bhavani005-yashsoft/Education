"""Data quality validation."""

from typing import Tuple, List
import pandas as pd
import numpy as np


def validate_ohlcv(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    errors: List[str] = []
    if df is None or df.empty:
        return False, ["empty dataframe"]
    required = ["open", "high", "low", "close", "volume"]
    for c in required:
        if c not in df.columns:
            errors.append(f"missing column {c}")
    if errors:
        return False, errors
    # no duplicate timestamps
    if df.index.duplicated().any():
        errors.append("duplicate timestamps")
    # no zero/negative prices
    for c in ("open", "high", "low", "close"):
        if (df[c] <= 0).any():
            errors.append(f"non-positive {c}")
    # high >= max(open,close,low)
    if not ((df["high"] >= df["open"]) & (df["high"] >= df["close"]) & (df["high"] >= df["low"])).all():
        errors.append("high < max(open,close,low)")
    # low <= min(open,close,high)
    if not ((df["low"] <= df["open"]) & (df["low"] <= df["close"]) & (df["low"] <= df["high"])).all():
        errors.append("low > min(open,close,high)")
    if (df["volume"] < 0).any():
        errors.append("negative volume")
    # enough history
    if len(df) < 210:
        errors.append("insufficient history (<210)")
    # NaN check
    if df[required].isna().any().any():
        errors.append("NaN values present")
    return (len(errors) == 0, errors)


def check_freshness(last_ts: pd.Timestamp, max_minutes: int = 15, now=None) -> bool:
    import pandas as pd
    if now is None:
        now = pd.Timestamp.now()
    if last_ts.tzinfo is not None:
        last_ts = last_ts.tz_localize(None)
    delta = (now - last_ts).total_seconds() / 60.0
    return delta <= max_minutes
