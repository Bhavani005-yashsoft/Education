"""Bull market strategies (Regime 1: Trend Following & Momentum)."""

from typing import Optional
import numpy as np
import pandas as pd
import pandas_ta_classic as ta

from strategy.base import Signal, MarketContext
from strategy.common import *


def _ctx(ctx):
    o = ctx.ohlcv
    return o["open"], o["high"], o["low"], o["close"], o["volume"]


class VCPStrategy:
    name = "vcp"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 60) or not regime_allows(ctx, ("BULLISH", "CAUTIOUS")):
            return None
        # contractions: last 20 range shrinking
        r20 = (h.iloc[-20:].max() - l.iloc[-20:].min())
        r40 = (h.iloc[-40:-20].max() - l.iloc[-40:-20].min())
        if not (r20 < r40):
            return None
        # drying volume
        vr = vol_ratio(v, 20)
        if not (last(vr) < 1.0):
            return None
        # breakout above pivot (20-high)
        pivot = h.iloc[-21:-1].max()
        if not (c.iloc[-1] > pivot):
            return None
        # volume surge on breakout
        if not (v.iloc[-1] >= 1.5 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = entry - 1.5 * a_val
        target = entry + 2.5 * (entry - sl)
        conf = 7 + (1 if last(vr) < 0.8 else 0) + (1 if ctx.regime == "BULLISH" else 0)
        return make_signal(ctx, "vcp", entry, sl, target, a_val, rsi_val, last(vr), last(cr(h, l, c)), ctx.regime, conf,
                          ["vcp contraction", "volume dry-up", "breakout", "volume surge"], self.version)


class EMA20PullbackStrategy:
    name = "ema20_pullback"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 60) or not regime_allows(ctx):
            return None
        e20 = ema(c, 20); e50 = ema(c, 50); e200 = ema(c, 200)
        if not (c.iloc[-1] > e50.iloc[-1] > e200.iloc[-1] and e20.iloc[-1] > e200.iloc[-1]):
            return None
        # pullback to 20 EMA: low touched/near e20 in last 3 bars
        touched = False
        for i in range(-3, 0):
            if l.iloc[i] <= e20.iloc[i] * 1.01 and c.iloc[i] >= e20.iloc[i] * 0.99:
                touched = True
        if not touched:
            return None
        # bullish rejection candle last bar
        body = abs(c.iloc[-1] - o.iloc[-1])
        lower_wick = min(o.iloc[-1], c.iloc[-1]) - l.iloc[-1]
        if not (lower_wick >= body):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = l.iloc[-3:].min(); 
        if sl >= entry: sl = entry - 1.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 7
        return make_signal(ctx, "ema20_pullback", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["uptrend", "pullback to 20EMA", "rejection candle"], self.version)


class EMA50SupportStrategy:
    name = "ema50_dynamic_support"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 80) or not regime_allows(ctx):
            return None
        e50 = ema(c, 50); e200 = ema(c, 200)
        if not (c.iloc[-1] > e200.iloc[-1] and e50.iloc[-1] > e200.iloc[-1]):
            return None
        # price tested 50 EMA in last 3 bars
        tested = any(l.iloc[i] <= e50.iloc[i] * 1.01 for i in range(-3, 0))
        if not tested:
            return None
        # bounce: close above e50 last bar
        if not (c.iloc[-1] > e50.iloc[-1]):
            return None
        if not (v.iloc[-1] > v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = min(l.iloc[-3:].min(), e50.iloc[-1]) - 0.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6 + (1 if ctx.regime == "BULLISH" else 0)
        return make_signal(ctx, "ema50_dynamic_support", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["uptrend", "50EMA support", "bounce", "volume"], self.version)


class GoldenCrossoverStrategy:
    name = "golden_crossover"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 210) or not regime_allows(ctx):
            return None
        e50 = ema(c, 50); e200 = ema(c, 200)
        # golden cross within last 10 bars
        cross = False
        for i in range(-10, 0):
            if e50.iloc[i-1] <= e200.iloc[i-1] and e50.iloc[i] > e200.iloc[i]:
                cross = True
        if not cross and not (e50.iloc[-1] > e200.iloc[-1] and e200.iloc[-1] > e200.iloc[-20]):
            return None
        # pullback above rising 200
        if not (c.iloc[-1] > e200.iloc[-1]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = e200.iloc[-1] - a_val
        target = entry + 2.5 * (entry - sl)
        conf = 6
        return make_signal(ctx, "golden_crossover", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["golden cross", "rising 200EMA", "pullback"], self.version)


class FiftyTwoWeekHighBreakoutStrategy:
    name = "52w_high_breakout"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 260) or not regime_allows(ctx):
            return None
        hi52 = h.iloc[-252:].max()
        # breakout today
        if not (c.iloc[-1] >= hi52 * 0.998):
            return None
        if not (v.iloc[-1] >= 1.5 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = entry - 2.0 * a_val
        target = entry + 3.0 * (entry - sl)
        conf = 8
        return make_signal(ctx, "52w_high_breakout", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["52w high breakout", "volume expansion"], self.version)


class CupHandleStrategy:
    name = "cup_handle"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 90) or not regime_allows(ctx):
            return None
        # cup: high 60 bars ago ~ current resistance; handle shallow pullback last 15
        left_rim = h.iloc[-90:-70].max()
        cup_low = l.iloc[-70:-20].min()
        right_rim = h.iloc[-20:].max()
        if not (abs(left_rim - right_rim) / left_rim < 0.05):
            return None
        if not (cup_low < left_rim * 0.85):
            return None
        handle_low = l.iloc[-15:].min()
        if not (handle_low > cup_low):
            return None
        # breakout above handle resistance
        handle_res = h.iloc[-15:].max()
        if not (c.iloc[-1] > handle_res):
            return None
        if not (v.iloc[-1] >= 1.3 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = handle_low - 0.5 * a_val
        target = entry + (left_rim - cup_low)  # cup depth
        if target <= entry: target = entry + 2 * (entry - sl)
        conf = 7
        return make_signal(ctx, "cup_handle", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["cup", "handle", "breakout", "volume"], self.version)


class BullFlagStrategy:
    name = "bull_flag"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20) or not regime_allows(ctx):
            return None
        # impulse: big up move 5-10 bars ago
        impulse = (c.iloc[-10] - c.iloc[-15]) / c.iloc[-15] if len(c) >= 15 else 0
        if impulse < 0.05:
            return None
        # flag: tight downward channel last 5 bars
        flag_high = h.iloc[-5:].max()
        flag_low = l.iloc[-5:].min()
        if not ((flag_high - flag_low) / c.iloc[-5] < 0.04):
            return None
        if not (c.iloc[-1] > flag_high * 0.995):
            return None
        if not (v.iloc[-1] >= 1.2 * v.iloc[-11:-6].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = flag_low - 0.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "bull_flag", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["impulse", "flag", "breakout"], self.version)


class AscendingTriangleStrategy:
    name = "ascending_triangle"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30) or not regime_allows(ctx):
            return None
        # horizontal resistance ~ last 20 highs
        res = h.iloc[-20:].max()
        touches = (h.iloc[-20:] >= res * 0.985).sum()
        if touches < 2:
            return None
        # rising lows
        lows = l.iloc[-20:]
        if not (lows.iloc[-1] > lows.iloc[0]):
            return None
        if not (c.iloc[-1] > res * 0.995):
            return None
        if not (v.iloc[-1] >= 1.3 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = l.iloc[-10:].min() - 0.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 7
        return make_signal(ctx, "ascending_triangle", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["ascending triangle", "resistance", "breakout"], self.version)


class DarvasBoxStrategy:
    name = "darvas_box"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30) or not regime_allows(ctx):
            return None
        box_high = h.iloc[-20:-5].max()
        box_low = l.iloc[-20:-5].min()
        # breakout above box top
        if not (c.iloc[-1] > box_high):
            return None
        if not (v.iloc[-1] >= 1.5 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = box_low
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "darvas_box", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["darvas box", "breakout", "volume"], self.version)


class RSI4045BounceStrategy:
    name = "rsi_40_45_bounce"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 60) or not regime_allows(ctx):
            return None
        if not above_ema(c, 200):
            return None
        r = rsi(c, 14)
        # dipped to 40-45 in last 5 bars and turning up
        dipped = any(40 <= r.iloc[i] <= 45 for i in range(-5, 0))
        if not dipped:
            return None
        if not (r.iloc[-1] > r.iloc[-2]):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(r)
        entry = last(c); sl = l.iloc[-5:].min() - 0.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "rsi_40_45_bounce", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["uptrend", "rsi 40-45 dip", "turning up"], self.version)


class MACDBullCrossoverStrategy:
    name = "macd_bull_crossover"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 60) or not regime_allows(ctx):
            return None
        macd = ta.macd(c, fast=12, slow=26, signal=9)
        if macd is None or macd.empty:
            return None
        mcol = [x for x in macd.columns if x.startswith("MACD_") and not x.startswith("MACDs") and not x.startswith("MACDh")][0]
        scol = [x for x in macd.columns if x.startswith("MACDs_")][0]
        m = macd[mcol]; s_ = macd[scol]
        # crossover above zero in last 3
        cross = False
        for i in range(-3, 0):
            if m.iloc[i-1] <= s_.iloc[i-1] and m.iloc[i] > s_.iloc[i] and m.iloc[i] > 0:
                cross = True
        if not cross:
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = entry - 1.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "macd_bull_crossover", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["macd crossover", "above zero"], self.version)


class SuperTrendStrategy:
    name = "supertrend"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 30) or not regime_allows(ctx):
            return None
        st = ta.supertrend(h, l, c, length=10, multiplier=3)
        if st is None or st.empty:
            return None
        dcol = [x for x in st.columns if x.startswith("SUPERTd_")][0]
        trend = st[dcol]
        # bullish flip in last 3 or continuation
        if not (trend.iloc[-1] == 1):
            return None
        flip = any(trend.iloc[i-1] != 1 and trend.iloc[i] == 1 for i in range(-3, 0))
        cont = trend.iloc[-1] == 1 and c.iloc[-1] > (c.iloc[-5] if len(c) >= 5 else c.iloc[0])
        if not (flip or cont):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        stval = st[[x for x in st.columns if x.startswith("SUPERT_")][0]].iloc[-1]
        entry = last(c); sl = float(stval) if not pd.isna(stval) else entry - 1.5 * a_val
        if sl >= entry: sl = entry - 1.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 6
        return make_signal(ctx, "supertrend", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["supertrend bullish"], self.version)


class InsideBarBreakoutStrategy:
    name = "inside_bar_breakout"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 20) or not regime_allows(ctx):
            return None
        # mother bar = previous bar, inside bar = current? check last two
        mother_h = h.iloc[-2]; mother_l = l.iloc[-2]
        if not (h.iloc[-1] <= mother_h and l.iloc[-1] >= mother_l):
            return None
        # breakout above mother high today? use last close vs mother high
        if not (c.iloc[-1] > mother_h):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = mother_l - 0.5 * a_val
        target = entry + 2.0 * (entry - sl)
        conf = 5
        return make_signal(ctx, "inside_bar_breakout", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["inside bar", "breakout"], self.version)


class MultiYearBreakoutStrategy:
    name = "multi_year_breakout"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 500) or not regime_allows(ctx):
            return None
        res = h.iloc[-500:-1].max() if len(h) >= 500 else h.iloc[:-1].max()
        if not (c.iloc[-1] > res * 0.998):
            return None
        if not (v.iloc[-1] >= 2.0 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = entry - 2.5 * a_val
        target = entry + 4.0 * (entry - sl)
        conf = 8
        return make_signal(ctx, "multi_year_breakout", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["multi-year breakout", "institutional volume"], self.version)


class SectorRotationMomentumStrategy:
    name = "sector_rotation_momentum"
    version = "1.0.0"
    def __init__(self, config=None):
        self.config = config or {}
    def evaluate(self, ctx):
        o, h, l, c, v = _ctx(ctx)
        if not min_bars(ctx.ohlcv, 60) or not regime_allows(ctx):
            return None
        # strong sector: nifty context top sectors
        if not trend_up(c, 20, 50):
            return None
        # relative strength vs nifty: stock 20d return > nifty implied
        stock_ret = (c.iloc[-1] - c.iloc[-20]) / c.iloc[-20]
        if stock_ret < 0.05:
            return None
        if not (v.iloc[-1] >= 1.2 * v.iloc[-21:-1].mean()):
            return None
        a = atr(h, l, c, 14); a_val = last(a)
        rsi_val = last(rsi(c, 14))
        entry = last(c); sl = entry - 1.5 * a_val
        target = entry + 2.5 * (entry - sl)
        conf = 6 + (1 if ctx.sector else 0)
        return make_signal(ctx, "sector_rotation_momentum", entry, sl, target, a_val, rsi_val, last(vol_ratio(v, 20)), last(cr(h, l, c)), ctx.regime, conf,
                          ["sector leader", "momentum", "volume"], self.version)
