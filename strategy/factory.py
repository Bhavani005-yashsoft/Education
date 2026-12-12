"""Safe strategy factory: composes strategies from primitives only."""

from typing import Any, Dict, Optional
import numpy as np

from strategy.base import Signal, MarketContext
from strategy.primitives import (
    StrategySpec, Indicator, Filter, EntryRule, ExitRule,
    FILTERS, ENTRY_RULES, EXIT_RULES, compute_indicators,
)
from strategy.common import *


class ComposedStrategy:
    def __init__(self, spec, config=None):
        if isinstance(spec, dict):
            spec = _dict_to_spec(spec)
        self.spec = spec
        self.config = config or {}
        self.name = spec.name
        self.version = spec.version

    def evaluate(self, ctx):
        o = ctx.ohlcv
        c = o["close"]; h = o["high"]; l = o["low"]; v = o["volume"]
        if not min_bars(ctx.ohlcv, 60):
            return None
        if ctx.regime not in self.spec.regime_allowed:
            return None
        state = compute_indicators(ctx, self.spec)
        # filters
        for f in self.spec.filters:
            fn = FILTERS.get(f.name)
            if fn is None:
                return None
            try:
                if not fn(ctx, state, **f.params):
                    return None
            except Exception:
                return None
        # entry rules
        entry_ok = True
        if self.spec.entry_rules:
            entry_ok = all(
                (ENTRY_RULES.get(e.name)(ctx, state, **e.params) if ENTRY_RULES.get(e.name) else False)
                for e in self.spec.entry_rules
            )
        if not entry_ok:
            return None
        # exit params
        sl_mult = 1.5
        tgt_mult = 2.0
        for er in self.spec.exit_rules:
            if er.name == "atr_stop":
                sl_mult = er.params.get("mult", sl_mult)
            if er.name == "atr_target":
                tgt_mult = er.params.get("mult", tgt_mult)
        a_val = float(state["atr14"].iloc[-1])
        rsi_val = float(state["rsi14"].iloc[-1])
        vr_val = float(state.get("volratio20", vol_ratio(v, 20)).iloc[-1]) if hasattr(state.get("volratio20", None), "iloc") else float(vol_ratio(v, 20).iloc[-1])
        entry = float(c.iloc[-1])
        if self.spec.side == "short":
            sl = entry + sl_mult * a_val
            target = entry - tgt_mult * (sl - entry)
        else:
            sl = entry - sl_mult * a_val
            target = entry + tgt_mult * (entry - sl)
        conf = self.spec.confidence_base
        if ctx.regime == "BULLISH":
            conf += 1
        return Signal(
            symbol=ctx.symbol, sector=ctx.sector, setup_name=self.spec.name,
            entry_price=entry, initial_sl=sl, target_1=target,
            atr=a_val, rsi=rsi_val, volume_ratio=vr_val,
            closing_range=float(cr(h, l, c).iloc[-1]),
            regime=ctx.regime, confidence=int(max(1, min(10, conf))),
            reasons=[f"composed:{self.spec.name}"], feature_snapshot={"spec": self.spec.name},
            strategy_version=self.spec.version, side=self.spec.side,
        )


def _dict_to_spec(d):
    def _wrap(cls, items):
        out = []
        for it in (items or []):
            if isinstance(it, dict):
                out.append(cls(**{k: v for k, v in it.items() if k in ("name", "params")}))
            else:
                out.append(it)
        return out
    return StrategySpec(
        name=d["name"],
        version=d.get("version", "1.0.0"),
        indicators=_wrap(Indicator, d.get("indicators", [])),
        filters=_wrap(Filter, d.get("filters", [])),
        entry_rules=_wrap(EntryRule, d.get("entry_rules", d.get("entry", []))),
        exit_rules=_wrap(ExitRule, d.get("exit_rules", d.get("exit", []))),
        regime_allowed=d.get("regime_allowed", ["BULLISH", "CAUTIOUS"]),
        side=d.get("side", "long"),
        confidence_base=d.get("confidence_base", 6),
    )


def compose(spec) -> ComposedStrategy:
    """Compose a strategy from a spec dict or StrategySpec. Returns an instance factory callable? Returns instance-ready class."""
    # Return a class-like factory: compose returns an instance when given config? 
    # We return a class wrapper so registry can store and instantiate with config.
    class _Factory:
        def __init__(self, config=None):
            self._s = ComposedStrategy(spec, config)
            self.name = self._s.name
            self.version = self._s.version
        def evaluate(self, ctx):
            return self._s.evaluate(ctx)
    _Factory.__name__ = f"Composed_{getattr(spec,'name', spec.get('name','x') if isinstance(spec,dict) else 'x')}"
    return _Factory
