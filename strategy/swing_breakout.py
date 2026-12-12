"""Stage-2 breakout strategy (versioned)."""

from typing import Optional
import pandas as pd
import numpy as np

from skills.scanner_skill import (
    calculate_ema, calculate_atr, calculate_rsi,
    calculate_volume_ratio, calculate_closing_range,
    check_weekly_trend, check_daily_trend_structure,
    check_breakout_volume, check_closing_range_filter,
    check_rsi_momentum, check_liquidity, check_market_regime,
)
from strategy.base import Signal, MarketContext


class SwingBreakoutStrategy:
    name = "swing_breakout"
    version = "1.0.0"

    def __init__(self, config: dict = None):
        self.config = config or {}

    def evaluate(self, context: MarketContext) -> Optional[Signal]:
        ohlcv = context.ohlcv
        close = ohlcv["close"]
        high = ohlcv["high"]
        low = ohlcv["low"]
        volume = ohlcv["volume"]

        # weekly trend
        weekly = context.weekly_close if context.weekly_close is not None else close.resample("W").last()
        if not check_weekly_trend(weekly, 20):
            return None

        if not check_daily_trend_structure(close, 50, 200):
            return None

        if not check_breakout_volume(close, 20, 2.0, volume):
            return None

        cr_series = calculate_closing_range(high, low, close)
        if not bool(cr_series.iloc[-1] >= 0.70):
            return None

        rsi_series = calculate_rsi(close, 14)
        rsi_val = float(rsi_series.iloc[-1])
        if not bool(check_rsi_momentum(pd.Series([rsi_val]), 55, 75).iloc[-1]):
            return None

        if not check_liquidity(close, volume, 20, min_turnover_crore=10.0):
            return None

        regime = check_market_regime(
            context.nifty.get("close", 0),
            context.nifty.get("ema20", 0),
            context.nifty.get("ema50", 0),
            context.vix,
        )
        if regime == "BEARISH":
            return None

        atr_series = calculate_atr(high, low, close, 14)
        atr_val = float(atr_series.iloc[-1])
        entry = float(close.iloc[-1])
        sl = entry - (1.5 * atr_val)
        target = entry + (2.0 * (entry - sl))

        vr_series = calculate_volume_ratio(volume, 20)
        vr_val = float(vr_series.iloc[-1])

        # confidence
        conf = 7
        if regime == "BULLISH":
            conf += 1
        if vr_val >= 3.0:
            conf += 1
        conf = min(conf, 10)

        return Signal(
            symbol=context.symbol,
            sector=context.sector,
            setup_name="stage2_breakout",
            entry_price=entry,
            initial_sl=sl,
            target_1=target,
            atr=atr_val,
            rsi=rsi_val,
            volume_ratio=vr_val,
            closing_range=float(cr_series.iloc[-1]),
            regime=regime,
            confidence=conf,
            reasons=["weekly uptrend", "stage2", "breakout", "volume", "closing range", "rsi", "liquidity"],
            feature_snapshot={"entry": entry, "atr": atr_val, "rsi": rsi_val},
            strategy_version=self.version,
        )
