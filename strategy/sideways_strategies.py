"""Sideways / range-bound strategies (Regime 3: Mean Reversion & Range)."""

from typing import Optional
import numpy as np
import pandas as pd
import pandas_ta_classic as ta

from strategy.base import Signal, MarketContext
from strategy.common import *


def _ctx(ctx):
    o = ctx.ohlcv
    return o["open"], o["high"], o["low"], o["close"], o["volume"]


def _range_bounds(h, l, lookback=30):
    hi = h.iloc[-lookback:].max()
    lo = l.iloc[-lookback:].min()
    return hi, lo


class SupportBuyResistanceSellStrategy:
    name = "support_resistance_range"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30):
            return None
        hi, lo = _range_bounds(h, l, 30)
        rng = hi - lo
        if rng / lo < 0.03:
            return None  # too tight
        # near support
        if not (c.iloc[-1] <= lo + 0.25 * rng):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = lo - 0.5 * a_val
        target = hi - 0.25 * rng
        if target <= entry: target = entry + 1.5 * (entry - sl)
        conf = 5
        return make_signal(ctx, "support_resistance_range", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["range support buy"], self.version, side="long")


class BollingerSqueezeMeanReversionStrategy:
    name = "bollinger_squeeze_mr"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30):
            return None
        bb = ta.bbands(c, length=20, std=2)
        if bb is None or bb.empty:
            return None
        lower = bb[[x for x in bb.columns if x.startswith("BBL_")][0]]
        upper = bb[[x for x in bb.columns if x.startswith("BBU_")][0]]
        mid = bb[[x for x in bb.columns if x.startswith("BBM_")][0]]
        bw = (upper - lower) / mid
        # squeeze: low bandwidth
        if not (last(bw) < bw.iloc[-30:].median() * 0.8):
            # mean reversion: near lower band
            if not (c.iloc[-1] <= lower.iloc[-1] * 1.01):
                return None
        elif not (c.iloc[-1] <= lower.iloc[-1] * 1.01 or c.iloc[-1] >= upper.iloc[-1] * 0.99):
            return None
        # long near lower band
        if not (c.iloc[-1] <= lower.iloc[-1] * 1.02):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = lower.iloc[-1] - a_val
        if sl >= entry: sl = entry - 1.0 * a_val
        target = mid.iloc[-1]
        if target <= entry: target = entry + 1.5 * (entry - sl)
        conf = 5
        return make_signal(ctx, "bollinger_squeeze_mr", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["bollinger lower band", "mean reversion"], self.version, side="long")


class RSI7030Strategy:
    name = "rsi_70_30"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30):
            return None
        r = rsi(c, 14)
        # long: rsi <= 30 turning up
        if not (r.iloc[-2] <= 30 and r.iloc[-1] > r.iloc[-2]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(r)
        entry = last(c); sl = l.iloc[-3:].min() - 0.5 * a_val
        target = entry + 1.5 * (entry - sl)
        conf = 5
        return make_signal(ctx, "rsi_70_30", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["rsi oversold", "turning up"], self.version, side="long")


class RectangleBoxRangeStrategy:
    name = "rectangle_box_range"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30):
            return None
        hi, lo = _range_bounds(h, l, 30)
        rng = hi - lo
        if rng / lo < 0.04:
            return None
        if not (c.iloc[-1] <= lo + 0.2 * rng):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = lo - 0.5 * a_val
        target = hi - 0.2 * rng
        if target <= entry: target = entry + 1.5 * (entry - sl)
        conf = 5
        return make_signal(ctx, "rectangle_box_range", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["rectangle range", "support"], self.version, side="long")


class StochasticCrossoverStrategy:
    name = "stochastic_crossover"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30):
            return None
        st = ta.stoch(h, l, c, k=14, d=3, smooth_k=3)
        if st is None or st.empty:
            return None
        kcol = [x for x in st.columns if x.startswith("STOCHk_")][0]
        dcol = [x for x in st.columns if x.startswith("STOCHd_")][0]
        k = st[kcol]; d = st[dcol]
        # oversold crossover
        if not (k.iloc[-2] < 20 and k.iloc[-1] > d.iloc[-1] and k.iloc[-2] <= d.iloc[-2]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = l.iloc[-3:].min() - 0.5 * a_val
        target = entry + 1.5 * (entry - sl)
        conf = 5
        return make_signal(ctx, "stochastic_crossover", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["stochastic oversold cross"], self.version, side="long")


class VWAPMeanReversionStrategy:
    name = "vwap_mean_reversion"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        # VWAP
        tp = (h + l + c) / 3
        vwap = (tp * v).cumsum() / v.cumsum()
        dev = (c.iloc[-1] - vwap.iloc[-1]) / vwap.iloc[-1]
        if not (dev <= -0.02):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = entry - 1.0 * a_val
        target = vwap.iloc[-1]
        if target <= entry: target = entry + 1.5 * (entry - sl)
        conf = 5
        return make_signal(ctx, "vwap_mean_reversion", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["below vwap", "mean reversion"], self.version, side="long")


class FalseBreakoutFadeStrategy:
    name = "false_breakout_fade"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30):
            return None
        hi, lo = _range_bounds(h, l, 30)
        # false breakout above resistance then back inside
        if not (h.iloc[-2] > hi * 0.995 and c.iloc[-1] < hi * 0.99):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = h.iloc[-2] + 0.5 * a_val
        target = (hi + lo) / 2
        if target <= entry: target = entry - 1.0 * a_val  # fade down? but long-only; keep long target
        # this is a fade short; convert to short
        return make_signal(ctx, "false_breakout_fade", entry, sl, target if target > entry else entry - 0.5*a_val, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, 5,
                          ["false breakout", "fade"], self.version, side="short")


class PivotPointReversalStrategy:
    name = "pivot_point_reversal"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20):
            return None
        # pivot from yesterday
        ph = h.iloc[-2]; pl = l.iloc[-2]; pc = c.iloc[-2]
        pp = (ph + pl + pc) / 3
        s1 = 2 * pp - ph
        r1 = 2 * pp - pl
        # bounce at S1
        if not (l.iloc[-1] <= s1 * 1.01 and c.iloc[-1] > s1):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = s1 - 0.5 * a_val
        target = pp
        if target <= entry: target = entry + 1.5 * (entry - sl)
        conf = 5
        return make_signal(ctx, "pivot_point_reversal", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["pivot S1 bounce"], self.version, side="long")


class DonchianBounceStrategy:
    name = "donchian_bounce"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30):
            return None
        upper = h.iloc[-20:].max()
        lower = l.iloc[-20:].min()
        mid = (upper + lower) / 2
        # near lower band in sideways/uptrend
        if not (c.iloc[-1] <= lower + 0.15 * (upper - lower)):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = lower - 0.5 * a_val
        target = mid
        if target <= entry: target = entry + 1.5 * (entry - sl)
        conf = 5
        return make_signal(ctx, "donchian_bounce", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["donchian lower band", "bounce"], self.version, side="long")


class IronCondorPlaceholderStrategy:
    name = "iron_condor"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        # Options strategy; not auto-executable in equity CNC. Return None always.
        return None
