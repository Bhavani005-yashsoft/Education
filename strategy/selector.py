"""Smart strategy selector: picks best strategies for a market regime."""

from typing import List, Dict, Any
from strategy.base import MarketContext
from strategy.registry import REGISTRY, get_strategy


# Map strategy -> primary regime bucket
REGIME_MAP = {
    "vcp": "BULLISH", "ema20_pullback": "BULLISH", "ema50_dynamic_support": "BULLISH",
    "golden_crossover": "BULLISH", "52w_high_breakout": "BULLISH", "cup_handle": "BULLISH",
    "bull_flag": "BULLISH", "ascending_triangle": "BULLISH", "darvas_box": "BULLISH",
    "rsi_40_45_bounce": "BULLISH", "macd_bull_crossover": "BULLISH", "supertrend": "BULLISH",
    "inside_bar_breakout": "BULLISH", "multi_year_breakout": "BULLISH",
    "sector_rotation_momentum": "BULLISH", "swing_breakout": "BULLISH",
    "bear_flag_breakdown": "BEARISH", "death_crossover": "BEARISH", "ema_resistance": "BEARISH",
    "descending_triangle": "BEARISH", "head_shoulders": "BEARISH", "double_top": "BEARISH",
    "rsi_55_60_rejection": "BEARISH", "lh_ll": "BEARISH", "52w_low_breakdown": "BEARISH",
    "double_bottom": "BULLISH", "inverse_head_shoulders": "BULLISH",
    "bullish_rsi_divergence": "BULLISH",
    "support_resistance_range": "SIDEWAYS", "bollinger_squeeze_mr": "SIDEWAYS",
    "rsi_70_30": "SIDEWAYS", "rectangle_box_range": "SIDEWAYS",
    "stochastic_crossover": "SIDEWAYS", "vwap_mean_reversion": "SIDEWAYS",
    "false_breakout_fade": "SIDEWAYS", "pivot_point_reversal": "SIDEWAYS",
    "donchian_bounce": "SIDEWAYS",
    "gap_up_and_go": "GAP", "breakaway_gap": "GAP", "gap_fill": "GAP",
    "gap_up_vwap_pullback": "GAP", "gap_up_9ema_bounce": "GAP", "island_reversal": "GAP",
    "exhaustion_gap_reversal": "GAP", "premarket_high_breakout": "GAP",
    "earnings_gap_continuation": "GAP", "runaway_gap": "GAP",
    "morning_star_gapdown": "GAP", "o_equals_l_gapup": "GAP", "nr7_gap_breakout": "GAP",
}


def regime_to_bucket(regime: str) -> str:
    r = (regime or "").upper()
    if r == "BEARISH":
        return "BEARISH"
    if r == "SIDEWAYS":
        return "SIDEWAYS"
    return "BULLISH"


def select(regime: str, context: MarketContext = None, top_n: int = 5) -> List[Dict[str, Any]]:
    bucket = regime_to_bucket(regime)
    # candidate strategies whose primary bucket matches or are universal
    candidates = []
    for name in REGISTRY.keys():
        b = REGIME_MAP.get(name, "BULLISH")
        if b == bucket or bucket == "BULLISH":
            candidates.append(name)
    # evaluate each, keep those producing a signal
    results = []
    if context is not None:
        for name in candidates:
            try:
                strat = get_strategy(name)
                sig = strat.evaluate(context)
            except Exception:
                sig = None
            if sig is not None:
                results.append({"strategy": name, "signal": sig, "confidence": sig.confidence})
    else:
        for name in candidates:
            results.append({"strategy": name, "signal": None, "confidence": 5})
    results.sort(key=lambda x: x["confidence"], reverse=True)
    return results[:top_n]


def confluence_score(signals: List) -> int:
    if not signals:
        return 0
    # number of distinct strategies agreeing
    names = set(getattr(s, "setup_name", None) for s in signals)
    base = len(signals)
    if len(names) >= 3:
        base += 2
    elif len(names) >= 2:
        base += 1
    return min(10, base)
