"""Gap-up & gap-down strategies (Regime 4: Opening & Gap Dynamics)."""

from typing import Optional
import numpy as np
import pandas as pd
import pandas_ta_classic as ta

from strategy.base import Signal, MarketContext
from strategy.common import *


def _ctx(ctx):
    o = ctx.ohlcv
    return o["open"], o["high"], o["low"], o["close"], o["volume"]


class GapUpAndGoStrategy:
    name = "gap_up_and_go"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        # gap up: open > prev close by 2%
        prev_close = c.iloc[-2]
        if not (o.iloc[-1] > prev_close * 1.02):
            return None
        # ORB: close above first-bar high (use last high as proxy)
        if not (c.iloc[-1] > h.iloc[-2] * 1.005):
            return None
        if not (v.iloc[-1] >= 1.5 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = l.iloc[-1] if l.iloc[-1] < entry else entry - 1.5 * a_val
        if sl >= entry: sl = entry - 1.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "gap_up_and_go", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["gap up", "orb breakout", "volume"], self.version, side="long")


class BreakawayGapStrategy:
    name = "breakaway_gap"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 40):
            return None
        # consolidation last 20 then gap
        cons_high = h.iloc[-40:-20].max()
        prev_close = c.iloc[-2]
        if not (o.iloc[-1] > prev_close * 1.015 and o.iloc[-1] > cons_high):
            return None
        if not (v.iloc[-1] >= 1.5 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = cons_high - 0.5 * a_val
        if sl >= entry: sl = entry - 1.5 * a_val
        target = entry + 3.0 * (entry - sl)
        conf = 7
        return make_signal(ctx, "breakaway_gap", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["breakaway gap", "consolidation breakout"], self.version, side="long")


class GapFillStrategy:
    name = "gap_fill"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        prev_close = c.iloc[-2]
        # unjustified gap up (no volume) fading
        if not (o.iloc[-1] > prev_close * 1.02):
            return None
        if not (v.iloc[-1] < v.iloc[-21:-1].mean()):
            return None
        # fade back to prev close
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = h.iloc[-1] + 0.5 * a_val
        target = prev_close
        if target >= entry: 
            # short
            return make_signal(ctx, "gap_fill", entry, sl, target if target < entry else entry - 1.0*a_val, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, 5,
                              ["gap fill fade"], self.version, side="short")
        return None


class GapUpVWAPPullbackStrategy:
    name = "gap_up_vwap_pullback"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        prev_close = c.iloc[-2]
        if not (o.iloc[-1] > prev_close * 1.015):
            return None
        tp = (h + l + c) / 3
        vwap = (tp * v).cumsum() / v.cumsum()
        # pullback to vwap and bounce
        if not (l.iloc[-1] <= vwap.iloc[-1] * 1.005 and c.iloc[-1] > vwap.iloc[-1]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = vwap.iloc[-1] - 0.5 * a_val
        if sl >= entry: sl = entry - 1.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "gap_up_vwap_pullback", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["gap up", "vwap pullback", "bounce"], self.version, side="long")


class GapUp9EMABounceStrategy:
    name = "gap_up_9ema_bounce"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        prev_close = c.iloc[-2]
        if not (o.iloc[-1] > prev_close * 1.015):
            return None
        e9 = ema(c, 9)
        if not (l.iloc[-1] <= e9.iloc[-1] * 1.01 and c.iloc[-1] > e9.iloc[-1]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = e9.iloc[-1] - 0.5 * a_val
        if sl >= entry: sl = entry - 1.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "gap_up_9ema_bounce", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["gap up", "9EMA bounce"], self.version, side="long")


class IslandReversalStrategy:
    name = "island_reversal"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        # gap down then gap up leaving island
        if not (o.iloc[-3] < c.iloc[-4] * 0.98 and o.iloc[-1] > c.iloc[-2] * 1.01):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = l.iloc[-3:].min() - 0.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "island_reversal", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["island reversal"], self.version, side="long")


class ExhaustionGapReversalStrategy:
    name = "exhaustion_gap_reversal"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30):
            return None
        # extended trend up then large gap that closes weak
        if not (c.iloc[-10] > c.iloc[-30] * 1.1):
            return None
        prev_close = c.iloc[-2]
        if not (o.iloc[-1] > prev_close * 1.03):
            return None
        # closes weak (engulfing)
        if not (c.iloc[-1] < o.iloc[-1] and c.iloc[-1] < (h.iloc[-1] + l.iloc[-1]) / 2):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = h.iloc[-1] + 0.5 * a_val
        target = entry - 2.0 * (sl - entry)
        conf = 5
        return make_signal(ctx, "exhaustion_gap_reversal", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["exhaustion gap", "reversal"], self.version, side="short")


class PreMarketHighBreakoutStrategy:
    name = "premarket_high_breakout"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        pm_high = h.iloc[-5:].max()  # proxy pre-market high
        if not (c.iloc[-1] > pm_high * 0.998):
            return None
        if not (v.iloc[-1] >= 1.3 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = l.iloc[-3:].min() - 0.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 5
        return make_signal(ctx, "premarket_high_breakout", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["premarket high breakout"], self.version, side="long")


class EarningsGapContinuationStrategy:
    name = "earnings_gap_continuation"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        prev_close = c.iloc[-2]
        if not (o.iloc[-1] > prev_close * 1.03):
            return None
        if not (v.iloc[-1] >= 2.0 * v.iloc[-21:-1].mean()):
            return None
        # post-gap base: last 3 closes stable
        if not (c.iloc[-1] >= o.iloc[-1] * 0.98):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = l.iloc[-3:].min() - 0.5 * a_val
        target = entry + 2.5 * (entry - sl)
        conf = 7
        return make_signal(ctx, "earnings_gap_continuation", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["earnings gap", "high volume", "continuation"], self.version, side="long")


class RunawayGapStrategy:
    name = "runaway_gap"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30):
            return None
        # mid-trend gap
        if not (c.iloc[-15] > c.iloc[-30] * 1.05):
            return None
        prev_close = c.iloc[-2]
        if not (o.iloc[-1] > prev_close * 1.015):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = entry - 2.0 * a_val
        target = entry + 3.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "runaway_gap", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["runaway gap", "momentum"], self.version, side="long")


class MorningStarGapDownStrategy:
    name = "morning_star_gapdown"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        # gap down then doji then bullish engulfing
        if not (o.iloc[-3] < c.iloc[-4] * 0.98):
            return None
        body2 = abs(c.iloc[-2] - o.iloc[-2])
        rng2 = h.iloc[-2] - l.iloc[-2]
        if not (body2 < 0.3 * rng2):
            return None
        if not (c.iloc[-1] > o.iloc[-1] and c.iloc[-1] > h.iloc[-2]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = l.iloc[-3:].min() - 0.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "morning_star_gapdown", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["morning star", "gap down reversal"], self.version, side="long")


class OEqualsLGapUpStrategy:
    name = "o_equals_l_gapup"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        prev_close = c.iloc[-2]
        if not (o.iloc[-1] > prev_close * 1.01):
            return None
        # session low equals open (no lower wick)
        if not (abs(l.iloc[-1] - o.iloc[-1]) / o.iloc[-1] < 0.002):
            return None
        if not (v.iloc[-1] >= 1.2 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = o.iloc[-1] - 0.5 * a_val
        if sl >= entry: sl = entry - 1.0 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "o_equals_l_gapup", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["O=L gap up", "no lower wick"], self.version, side="long")


class NR7GapBreakoutStrategy:
    name = "nr7_gap_breakout"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        # NR7: narrowest range of last 7
        ranges = (h - l).iloc[-7:]
        if not (ranges.iloc[-1] == ranges.min()):
            return None
        prev_close = c.iloc[-2]
        # directional gap
        if o.iloc[-1] > prev_close * 1.01:
            side = "long"
        elif o.iloc[-1] < prev_close * 0.99:
            side = "short"
        else:
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c)
        if side == "long":
            sl = l.iloc[-1] - 0.5 * a_val
            if sl >= entry: sl = entry - 1.0 * a_val
            target = entry + 2.0 * (entry - sl)
        else:
            sl = h.iloc[-1] + 0.5 * a_val
            target = entry - 2.0 * (sl - entry)
        conf = 6
        return make_signal(ctx, "nr7_gap_breakout", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["nr7", "gap breakout"], self.version, side=side)
