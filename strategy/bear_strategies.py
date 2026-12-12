"""Bear market strategies (Regime 2: Shorts / Puts / Reversal Traps)."""

from typing import Optional
import numpy as np
import pandas as pd
import pandas_ta_classic as ta

from strategy.base import Signal, MarketContext
from strategy.common import *


def _ctx(ctx):
    o = ctx.ohlcv
    return o["open"], o["high"], o["low"], o["close"], o["volume"]


class BearFlagBreakdownStrategy:
    name = "bear_flag_breakdown"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        # sharp drop 5-10 bars ago
        drop = (c.iloc[-10] - c.iloc[-15]) / c.iloc[-15] if len(c) >= 15 else 0
        if drop > -0.05:
            return None
        # weak upward channel last 5 bars
        if not ((h.iloc[-5:].max() - l.iloc[-5:].min()) / c.iloc[-5] < 0.04):
            return None
        if not (c.iloc[-1] < l.iloc[-5:].min() * 1.005):
            return None
        if not (v.iloc[-1] >= 1.2 * v.iloc[-11:-6].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = h.iloc[-5:].max() + 0.5 * a_val
        target = entry - 2.0 * (sl - entry)
        conf = 6
        return make_signal(ctx, "bear_flag_breakdown", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["sharp drop", "bear flag", "breakdown"], self.version, side="short")


class DeathCrossoverStrategy:
    name = "death_crossover"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 210):
            return None
        e50 = ema(c, 50); e200 = ema(c, 200)
        cross = any(e50.iloc[i-1] >= e200.iloc[i-1] and e50.iloc[i] < e200.iloc[i] for i in range(-10, 0))
        if not cross and not (e50.iloc[-1] < e200.iloc[-1] and e200.iloc[-1] < e200.iloc[-20]):
            return None
        if not (c.iloc[-1] < e50.iloc[-1]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = e50.iloc[-1] + a_val
        target = entry - 2.5 * (sl - entry)
        conf = 6
        return make_signal(ctx, "death_crossover", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["death cross", "declining MAs"], self.version, side="short")


class EMAResistanceStrategy:
    name = "ema_resistance"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 60):
            return None
        if not below_ema(c, 200):
            return None
        e20 = ema(c, 20); e50 = ema(c, 50)
        # rally rejected at 20/50 EMA
        rejected = False
        for i in range(-3, 0):
            if h.iloc[i] >= e20.iloc[i] * 0.99 and c.iloc[i] < e20.iloc[i]:
                rejected = True
            if h.iloc[i] >= e50.iloc[i] * 0.99 and c.iloc[i] < e50.iloc[i]:
                rejected = True
        if not rejected:
            return None
        # bearish candle last
        if not (c.iloc[-1] < o.iloc[-1]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = max(e20.iloc[-1], e50.iloc[-1]) + 0.5 * a_val
        target = entry - 2.0 * (sl - entry)
        conf = 6
        return make_signal(ctx, "ema_resistance", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["downtrend", "EMA rejection", "bearish candle"], self.version, side="short")


class DescendingTriangleStrategy:
    name = "descending_triangle"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30):
            return None
        support = l.iloc[-20:].min()
        touches = (l.iloc[-20:] <= support * 1.015).sum()
        if touches < 2:
            return None
        # lower highs
        highs = h.iloc[-20:]
        if not (highs.iloc[-1] < highs.iloc[0]):
            return None
        if not (c.iloc[-1] < support * 1.005):
            return None
        if not (v.iloc[-1] >= 1.3 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = h.iloc[-10:].max() + 0.5 * a_val
        target = entry - 2.0 * (sl - entry)
        conf = 6
        return make_signal(ctx, "descending_triangle", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["descending triangle", "support breakdown"], self.version, side="short")


class HeadShouldersStrategy:
    name = "head_shoulders"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 60):
            return None
        # rough: left shoulder, head, right shoulder over last 60
        seg = h.iloc[-60:]
        left = seg.iloc[:20].max()
        head = seg.iloc[20:40].max()
        right = seg.iloc[40:].max()
        if not (head > left and head > right and right < left * 1.02):
            return None
        neckline = l.iloc[-60:].min()
        if not (c.iloc[-1] < neckline * 1.01):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = head + 0.5 * a_val
        target = entry - (head - neckline)
        if target >= entry: target = entry - 2 * (sl - entry)
        conf = 6
        return make_signal(ctx, "head_shoulders", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["head & shoulders", "neckline breakdown"], self.version, side="short")


class DoubleTopStrategy:
    name = "double_top"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 40):
            return None
        left = h.iloc[-40:-20].max()
        right = h.iloc[-20:].max()
        if not (abs(left - right) / left < 0.03):
            return None
        valley = l.iloc[-30:-10].min()
        if not (c.iloc[-1] < valley * 1.01):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = max(left, right) + 0.5 * a_val
        target = entry - (max(left, right) - valley)
        if target >= entry: target = entry - 2 * (sl - entry)
        conf = 6
        return make_signal(ctx, "double_top", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["double top", "neckline breakdown"], self.version, side="short")


class RSI5560RejectionStrategy:
    name = "rsi_55_60_rejection"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 60):
            return None
        if not below_ema(c, 200):
            return None
        r = rsi(c, 14)
        # rallied to 55-60 and rolling over
        rallied = any(55 <= r.iloc[i] <= 60 for i in range(-5, 0))
        if not rallied:
            return None
        if not (r.iloc[-1] < r.iloc[-2]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(r)
        entry = last(c); sl = h.iloc[-5:].max() + 0.5 * a_val
        target = entry - 2.0 * (sl - entry)
        conf = 5
        return make_signal(ctx, "rsi_55_60_rejection", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["bear trend", "rsi 55-60 rejection"], self.version, side="short")


class LHLLStrategy:
    name = "lh_ll"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 15):
            return None
        if not (lower_lows(l, 4) and (h.iloc[-4:].max() < h.iloc[-8:-4].max() if len(h) >= 8 else False)):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = h.iloc[-5:].max() + 0.5 * a_val
        target = entry - 2.0 * (sl - entry)
        conf = 5
        return make_signal(ctx, "lh_ll", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["lower highs", "lower lows"], self.version, side="short")


class FiftyTwoWeekLowBreakdownStrategy:
    name = "52w_low_breakdown"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 260):
            return None
        lo52 = l.iloc[-252:].min()
        if not (c.iloc[-1] <= lo52 * 1.002):
            return None
        if not (v.iloc[-1] >= 1.5 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = l.iloc[-20:].max() + 0.5 * a_val  # recent high as sl
        # ensure sl > entry
        if sl <= entry: sl = entry + 1.5 * a_val
        target = entry - 3.0 * (sl - entry)
        conf = 6
        return make_signal(ctx, "52w_low_breakdown", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["52w low breakdown", "heavy selling"], self.version, side="short")


class DoubleBottomStrategy:
    name = "double_bottom"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 40) or not regime_allows(ctx, ("BULLISH", "CAUTIOUS", "BEARISH")):
            return None
        left = l.iloc[-40:-20].min()
        right = l.iloc[-20:].min()
        if not (abs(left - right) / left < 0.03):
            return None
        peak = h.iloc[-30:-10].max()
        if not (c.iloc[-1] > peak * 0.99):
            return None
        if not (v.iloc[-1] >= 1.3 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = min(left, right) - 0.5 * a_val
        target = entry + (peak - min(left, right))
        if target <= entry: target = entry + 2 * (entry - sl)
        conf = 6
        return make_signal(ctx, "double_bottom", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["double bottom", "neckline breakout"], self.version, side="long")


class InverseHeadShouldersStrategy:
    name = "inverse_head_shoulders"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 60) or not regime_allows(ctx, ("BULLISH", "CAUTIOUS", "BEARISH")):
            return None
        seg = l.iloc[-60:]
        left = seg.iloc[:20].min()
        head = seg.iloc[20:40].min()
        right = seg.iloc[40:].min()
        if not (head < left and head < right and right > left * 0.98):
            return None
        neckline = h.iloc[-60:].max()
        if not (c.iloc[-1] > neckline * 0.99):
            return None
        if not (v.iloc[-1] >= 1.3 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = head - 0.5 * a_val
        target = entry + (neckline - head)
        if target <= entry: target = entry + 2 * (entry - sl)
        conf = 6
        return make_signal(ctx, "inverse_head_shoulders", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["inverse H&S", "neckline breakout"], self.version, side="long")


class BullishRSIDivergenceStrategy:
    name = "bullish_rsi_divergence"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30) or not regime_allows(ctx, ("BULLISH", "CAUTIOUS", "BEARISH")):
            return None
        # price lower low, rsi higher low at support
        if not (l.iloc[-1] < l.iloc[-10:-1].min() * 1.005):
            return None
        r = rsi(c, 14)
        if not (r.iloc[-1] > r.iloc[-10:-1].min()):
            return None
        # support bounce
        if not (c.iloc[-1] > c.iloc[-2]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(r)
        entry = last(c); sl = l.iloc[-5:].min() - 0.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 5
        return make_signal(ctx, "bullish_rsi_divergence", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["rsi divergence", "support bounce"], self.version, side="long")
