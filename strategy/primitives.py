"""Primitive building blocks for safe strategy composition.

No free-form code execution: strategies are composed only from these
registered primitives. Each primitive is a pure function over OHLCV.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Callable, Optional
import numpy as np
import pandas as pd

from strategy.common import *


@dataclass
class Indicator:
    name: str
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Filter:
    name: str
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EntryRule:
    name: str
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExitRule:
    name: str
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PositionRule:
    name: str
    params: Dict[str, Any] = field(default_factory=dict)


# Registry of primitive functions. Each takes (ctx, state) and returns bool/series.
INDICATORS: Dict[str, Callable] = {}


def register_indicator(name, fn):
    INDICATORS[name] = fn


def ema_ind(ctx, state, period=20):
    c = ctx.ohlcv["close"]
    state[f"ema{period}"] = ema(c, period)
    return True


def atr_ind(ctx, state, period=14):
    o = ctx.ohlcv
    state[f"atr{period}"] = atr(o["high"], o["low"], o["close"], period)
    return True


def rsi_ind(ctx, state, period=14):
    c = ctx.ohlcv["close"]
    state[f"rsi{period}"] = rsi(c, period)
    return True


def volratio_ind(ctx, state, period=20):
    v = ctx.ohlcv["volume"]
    state[f"volratio{period}"] = vol_ratio(v, period)
    return True


for _name, _fn in [("ema", ema_ind), ("atr", atr_ind), ("rsi", rsi_ind), ("volratio", volratio_ind)]:
    register_indicator(_name, _fn)


FILTERS: Dict[str, Callable] = {}


def register_filter(name, fn):
    FILTERS[name] = fn


def f_trend_up(ctx, state, fast=20, slow=50):
    c = ctx.ohlcv["close"]
    return trend_up(c, fast, slow)


def f_above_ema(ctx, state, period=200):
    c = ctx.ohlcv["close"]
    return above_ema(c, period)


def f_regime(ctx, state, allowed=("BULLISH", "CAUTIOUS")):
    return ctx.regime in allowed


def f_min_volume(ctx, state, mult=1.2, lookback=20):
    v = ctx.ohlcv["volume"]
    return bool(v.iloc[-1] >= mult * v.iloc[-lookback-1:-1].mean())


def f_rsi_range(ctx, state, lo=40, hi=80):
    r = state.get("rsi14")
    if r is None:
        r = rsi(ctx.ohlcv["close"], 14)
    val = float(r.iloc[-1])
    return bool(lo <= val <= hi)


for _name, _fn in [("trend_up", f_trend_up), ("above_ema", f_above_ema),
                    ("regime", f_regime), ("min_volume", f_min_volume),
                    ("rsi_range", f_rsi_range)]:
    register_filter(_name, _fn)


ENTRY_RULES: Dict[str, Callable] = {}


def register_entry(name, fn):
    ENTRY_RULES[name] = fn


def e_close_above_ema(ctx, state, period=20):
    c = ctx.ohlcv["close"]
    e = state.get(f"ema{period}")
    if e is None:
        e = ema(c, period)
    return bool(c.iloc[-1] > e.iloc[-1])


def e_breakout_high(ctx, state, lookback=20):
    h = ctx.ohlcv["high"]
    c = ctx.ohlcv["close"]
    return bool(c.iloc[-1] > h.iloc[-lookback-1:-1].max())


def e_pullback_to_ema(ctx, state, period=20, tol=0.01):
    c = ctx.ohlcv["close"]
    l = ctx.ohlcv["low"]
    e = state.get(f"ema{period}")
    if e is None:
        e = ema(c, period)
    # touched ema in last 3
    for i in range(-3, 0):
        if l.iloc[i] <= e.iloc[i] * (1 + tol):
            return True
    return False


for _name, _fn in [("close_above_ema", e_close_above_ema),
                    ("breakout_high", e_breakout_high),
                    ("pullback_to_ema", e_pullback_to_ema)]:
    register_entry(_name, _fn)


EXIT_RULES: Dict[str, Callable] = {}


def register_exit(name, fn):
    EXIT_RULES[name] = fn


def x_atr_stop(ctx, state, mult=1.5):
    a = state.get("atr14")
    if a is None:
        a = atr(ctx.ohlcv["high"], ctx.ohlcv["low"], ctx.ohlcv["close"], 14)
    return float(a.iloc[-1]) * mult


def x_atr_target(ctx, state, mult=2.0, risk=None):
    a = state.get("atr14")
    if a is None:
        a = atr(ctx.ohlcv["high"], ctx.ohlcv["low"], ctx.ohlcv["close"], 14)
    r = risk if risk is not None else float(a.iloc[-1])
    return r * mult


for _name, _fn in [("atr_stop", x_atr_stop), ("atr_target", x_atr_target)]:
    register_exit(_name, _fn)


@dataclass
class StrategySpec:
    name: str
    version: str = "1.0.0"
    indicators: List[Indicator] = field(default_factory=list)
    filters: List[Filter] = field(default_factory=list)
    entry_rules: List[EntryRule] = field(default_factory=list)
    exit_rules: List[ExitRule] = field(default_factory=list)
    regime_allowed: List[str] = field(default_factory=lambda: ["BULLISH", "CAUTIOUS"])
    side: str = "long"
    confidence_base: int = 6


def compute_indicators(ctx, spec):
    state = {}
    o = ctx.ohlcv
    # always compute common
    state["atr14"] = atr(o["high"], o["low"], o["close"], 14)
    state["rsi14"] = rsi(o["close"], 14)
    state["ema20"] = ema(o["close"], 20)
    state["ema50"] = ema(o["close"], 50)
    state["ema200"] = ema(o["close"], 200)
    for ind in spec.indicators:
        fn = INDICATORS.get(ind.name)
        if fn:
            try:
                fn(ctx, state, **ind.params)
            except Exception:
                pass
    return state
