"""Stock Selection & Screening Engine.

Filters a candidate universe by safety + regime-based rules and ranks
the top 5 stocks with: Ticker | Regime Fit | Relative Strength Score |
Volume Spike (RVOL) | Best Matching Strategy.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


@dataclass
class ScreenResult:
    symbol: str
    sector: str
    passed: bool
    regime_fit: str = ""
    rs_score: float = 0.0          # 0-100 relative strength vs Nifty
    rvol: float = 0.0             # relative volume
    gap_pct: float = 0.0
    price: float = 0.0
    avg_volume: float = 0.0
    reasons: List[str] = field(default_factory=list)
    strategy: str = ""            # filled later by caller
    score: float = 0.0            # composite ranking score


def _ema(series: pd.Series, period: int) -> pd.Series:
    if len(series) < period:
        return pd.Series([np.nan] * len(series), index=series.index)
    return series.ewm(span=period, adjust=False).mean()


def safety_filter(price: float, avg_volume: float,
                 is_asm: bool = False, is_gsm: bool = False,
                 min_price: float = 100.0, min_volume: float = 500000.0) -> Tuple[bool, str]:
    if is_asm or is_gsm:
        return False, "ASM/GSM restricted"
    if price is None or price < min_price:
        return False, f"price {price} < {min_price}"
    if avg_volume is None or avg_volume < min_volume:
        return False, f"avg volume {avg_volume} < {min_volume}"
    # circuit-locked heuristic: zero range day
    return True, "ok"


def _rs_score(stock_ret: float, nifty_ret: float) -> float:
    diff = (stock_ret - nifty_ret) * 100.0
    score = 50.0 + diff * 2.0
    return float(max(0.0, min(100.0, score)))


def screen_symbol(symbol: str, sector: str, df: pd.DataFrame,
                 regime: str, nifty_close_series: Optional[pd.Series] = None,
                 nifty_ret_20: float = 0.0,
                 is_asm: bool = False, is_gsm: bool = False) -> ScreenResult:
    res = ScreenResult(symbol=symbol, sector=sector, passed=False)
    try:
        close = df["close"].astype(float)
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        open_ = df["open"].astype(float)
        volume = df["volume"].astype(float)
    except Exception as e:
        res.reasons.append(f"bad data: {e}")
        return res

    if len(close) < 60:
        res.reasons.append("insufficient history")
        return res

    price = float(close.iloc[-1])
    ema20 = _ema(close, 20)
    ema50 = _ema(close, 50)
    ema200 = _ema(close, 200)
    e20 = float(ema20.iloc[-1]) if not np.isnan(ema20.iloc[-1]) else 0.0
    e50 = float(ema50.iloc[-1]) if not np.isnan(ema50.iloc[-1]) else 0.0
    e200 = float(ema200.iloc[-1]) if not np.isnan(ema200.iloc[-1]) and len(close) >= 200 else 0.0

    avg_volume = float(volume.tail(20).mean())
    rvol = float(volume.iloc[-1] / avg_volume) if avg_volume > 0 else 0.0

    ok, reason = safety_filter(price, avg_volume, is_asm, is_gsm)
    if not ok:
        res.reasons.append(reason)
        res.price = price
        res.avg_volume = avg_volume
        res.rvol = rvol
        return res

    res.price = price
    res.avg_volume = avg_volume
    res.rvol = rvol

    # returns
    stock_ret_20 = float((close.iloc[-1] / close.iloc[-21]) - 1.0) if len(close) >= 21 else 0.0
    res.rs_score = _rs_score(stock_ret_20, nifty_ret_20)

    # 52-week high
    lookback = min(252, len(close))
    high_52w = float(close.tail(lookback).max())
    pct_from_high = (price / high_52w - 1.0) * 100.0 if high_52w > 0 else 0.0

    # gap
    prev_close = float(close.iloc[-2]) if len(close) >= 2 else price
    gap_pct = (float(open_.iloc[-1]) - prev_close) / prev_close * 100.0 if prev_close > 0 else 0.0
    res.gap_pct = gap_pct

    # lower lows detection (last 10)
    last10_low = low.tail(10)
    lower_lows = bool(last10_low.iloc[-1] < last10_low.iloc[0] and last10_low.is_monotonic_decreasing is False)
    # simpler: min of last 5 < min of prior 5
    if len(low) >= 10:
        lower_lows = bool(low.tail(5).min() < low.iloc[-10:-5].min())

    # BB squeeze / NR7
    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    bb_width = (bb_std * 2 * 2) / bb_mid  # approx 4 sigma / mid
    squeeze = bool(bb_width.iloc[-1] < bb_width.tail(20).quantile(0.2)) if len(bb_width.dropna()) >= 20 else False
    ranges = (high - low)
    nr7 = bool(ranges.iloc[-1] == ranges.tail(7).min()) if len(ranges) >= 7 else False

    # holding above 50 EMA despite market fall (reversal watchlist)
    holding_above_50 = bool(price > e50 > 0)

    regime_u = (regime or "").upper()
    fit_parts = []
    passed = False

    if regime_u == "BULLISH":
        if price > e50 and (e200 == 0 or price > e200):
            if pct_from_high >= -20.0:  # within 20% of 52w high
                if res.rs_score >= 50.0:  # positive relative strength
                    passed = True
                    fit_parts.append("above 50/200 EMA")
                    fit_parts.append("within 20% of 52w high")
                    fit_parts.append("positive RS")
        res.regime_fit = "BULL: " + ", ".join(fit_parts) if fit_parts else "BULL: no fit"

    elif regime_u == "BEARISH":
        # short candidates: below EMAs, lower lows, high selling volume
        short_ok = (e50 > 0 and price < e50 and (e200 == 0 or price < e200)
                    and lower_lows and rvol >= 1.5)
        reversal = holding_above_50  # holding above 50 EMA despite market fall
        if short_ok or reversal:
            passed = True
            if short_ok:
                fit_parts.append("below 50/200 EMA")
                fit_parts.append("lower lows")
                fit_parts.append("high selling volume")
            if reversal:
                fit_parts.append("holding above 50 EMA (reversal watch)")
        res.regime_fit = "BEAR: " + ", ".join(fit_parts) if fit_parts else "BEAR: no fit"

    elif regime_u in ("SIDEWAYS", "CAUTIOUS", "NEUTRAL"):
        channel_ok = squeeze or nr7
        if channel_ok:
            passed = True
            if squeeze:
                fit_parts.append("BB squeeze")
            if nr7:
                fit_parts.append("NR7")
        # catalysts handled by current affairs gate later
        res.regime_fit = "SIDEWAYS: " + ", ".join(fit_parts) if fit_parts else "SIDEWAYS: no fit"

    else:
        # gap handling for any regime if gap present
        gap_ok = (2.0 <= abs(gap_pct) <= 6.0) and rvol > 2.0
        open_is_low = bool(abs(float(open_.iloc[-1]) - float(low.iloc[-1])) / price < 0.005) if price > 0 else False
        open_is_high = bool(abs(float(open_.iloc[-1]) - float(high.iloc[-1])) / price < 0.005) if price > 0 else False
        if gap_ok and (open_is_low or open_is_high):
            passed = True
            fit_parts.append(f"gap {gap_pct:.1f}%")
            fit_parts.append(f"RVOL {rvol:.1f}x")
            if open_is_low:
                fit_parts.append("Open=Low (bullish)")
            if open_is_high:
                fit_parts.append("Open=High (bearish)")
        res.regime_fit = "GAP: " + ", ".join(fit_parts) if fit_parts else f"{regime}: no fit"

    # gap override: if a qualifying gap exists, allow regardless of regime
    gap_ok = (2.0 <= abs(gap_pct) <= 6.0) and rvol > 2.0
    open_is_low = bool(abs(float(open_.iloc[-1]) - float(low.iloc[-1])) / price < 0.005) if price > 0 else False
    open_is_high = bool(abs(float(open_.iloc[-1]) - float(high.iloc[-1])) / price < 0.005) if price > 0 else False
    if gap_ok and (open_is_low or open_is_high) and not passed:
        passed = True
        fit_parts = [f"gap {gap_pct:.1f}%", f"RVOL {rvol:.1f}x"]
        if open_is_low:
            fit_parts.append("Open=Low (bullish)")
        if open_is_high:
            fit_parts.append("Open=High (bearish)")
        res.regime_fit = "GAP: " + ", ".join(fit_parts)

    res.passed = passed
    if not passed and not res.reasons:
        res.reasons.append("regime criteria not met")

    # composite score for ranking
    res.score = (res.rs_score * 0.4) + (min(rvol, 5.0) * 10.0) + (50.0 if passed else 0.0)
    if gap_ok:
        res.score += 10.0
    return res


def screen_universe(universe: List[Tuple[str, str]],
                    daily_data: Dict[str, pd.DataFrame],
                    regime: str,
                    nifty_ret_20: float = 0.0,
                    restricted: Optional[Dict[str, bool]] = None) -> List[ScreenResult]:
    restricted = restricted or {}
    out = []
    for symbol, sector in universe:
        df = daily_data.get(symbol)
        if df is None or df.empty:
            continue
        r = screen_symbol(symbol, sector, df, regime, nifty_ret_20=nifty_ret_20,
                          is_asm=restricted.get(symbol + "_ASM", False),
                          is_gsm=restricted.get(symbol + "_GSM", False))
        out.append(r)
    # only passed
    passed = [r for r in out if r.passed]
    passed.sort(key=lambda x: x.score, reverse=True)
    return passed


def top5(results: List[ScreenResult]) -> List[ScreenResult]:
    return results[:5]


def format_table(results: List[ScreenResult]) -> List[Dict[str, Any]]:
    return [
        {
            "Ticker": r.symbol,
            "Regime Fit": r.regime_fit,
            "RS Score": round(r.rs_score, 1),
            "RVOL": round(r.rvol, 2),
            "Strategy": r.strategy or "-",
        }
        for r in results
    ]
