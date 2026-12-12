"""Shared helpers for the 50-strategy library."""

from typing import Optional, Dict, Any, List
import numpy as np
import pandas as pd

from skills.scanner_skill import (
    calculate_ema, calculate_atr, calculate_rsi,
    calculate_volume_ratio, calculate_closing_range,
)


def s(series, idx=-1, default=np.nan):
    try:
        v = series.iloc[idx]
        if pd.isna(v):
            return default
        return float(v)
    except Exception:
        return default


def last(series, default=np.nan):
    return s(series, -1, default)


def ema(series, period):
    return calculate_ema(series, period)


def atr(high, low, close, period=14):
    return calculate_atr(high, low, close, period)


def rsi(close, period=14):
    return calculate_rsi(close, period)


def vol_ratio(volume, lookback=20):
    return calculate_volume_ratio(volume, lookback)


def cr(high, low, close):
    return calculate_closing_range(high, low, close)


def trend_up(close, fast=20, slow=50):
    if len(close) < slow:
        return False
    efast = ema(close, fast)
    eslow = ema(close, slow)
    return bool(close.iloc[-1] > efast.iloc[-1] > eslow.iloc[-1])


def trend_down(close, fast=20, slow=50):
    if len(close) < slow:
        return False
    efast = ema(close, fast)
    eslow = ema(close, slow)
    return bool(close.iloc[-1] < efast.iloc[-1] < eslow.iloc[-1])


def above_ema(close, period):
    if len(close) < period:
        return False
    e = ema(close, period)
    return bool(close.iloc[-1] > e.iloc[-1])


def below_ema(close, period):
    if len(close) < period:
        return False
    e = ema(close, period)
    return bool(close.iloc[-1] < e.iloc[-1])


def higher_highs(high, n=3):
    if len(high) < n + 1:
        return False
    seg = high.iloc[-n:]
    return bool(all(seg.iloc[i] < seg.iloc[i + 1] for i in range(len(seg) - 1)))


def lower_lows(low, n=3):
    if len(low) < n + 1:
        return False
    seg = low.iloc[-n:]
    return bool(all(seg.iloc[i] > seg.iloc[i + 1] for i in range(len(seg) - 1)))


def make_signal(ctx, setup_name, entry, sl, target, atr_val, rsi_val, vr_val, cr_val,
                regime, confidence, reasons, version="1.0.0", side="long"):
    from strategy.base import Signal
    risk = entry - sl
    if risk <= 0:
        # ensure positive risk; flip if needed
        risk = abs(risk) if risk != 0 else atr_val * 0.5
        sl = entry - risk
        target = entry + 2 * risk
    if target <= entry and sl < entry:
        target = entry + 2 * (entry - sl)
    return Signal(
        symbol=ctx.symbol,
        sector=ctx.sector,
        setup_name=setup_name,
        entry_price=float(entry),
        initial_sl=float(sl),
        target_1=float(target),
        atr=float(atr_val) if atr_val is not None else 0.0,
        rsi=float(rsi_val) if rsi_val is not None else 0.0,
        volume_ratio=float(vr_val) if vr_val is not None else 0.0,
        closing_range=float(cr_val) if cr_val is not None else 0.0,
        regime=regime,
        confidence=int(max(1, min(10, confidence))),
        reasons=list(reasons),
        feature_snapshot={"entry": float(entry), "sl": float(sl), "target": float(target)},
        strategy_version=version,
        side=side,
    )


def min_bars(ohlcv, n=60):
    close = ohlcv["close"]
    return len(close) >= n


def regime_allows(ctx, allowed=("BULLISH", "CAUTIOUS")):
    r = ctx.regime
    return r in allowed
