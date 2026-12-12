"""Strategy registry - all 50 strategies."""

from strategy.swing_breakout import SwingBreakoutStrategy
from strategy.bull_strategies import *
from strategy.bear_strategies import *
from strategy.sideways_strategies import *
from strategy.gap_strategies import *

REGISTRY = {
    # Original
    "swing_breakout": SwingBreakoutStrategy,
    # Bull (15)
    "vcp": VCPStrategy,
    "ema20_pullback": EMA20PullbackStrategy,
    "ema50_dynamic_support": EMA50SupportStrategy,
    "golden_crossover": GoldenCrossoverStrategy,
    "52w_high_breakout": FiftyTwoWeekHighBreakoutStrategy,
    "cup_handle": CupHandleStrategy,
    "bull_flag": BullFlagStrategy,
    "ascending_triangle": AscendingTriangleStrategy,
    "darvas_box": DarvasBoxStrategy,
    "rsi_40_45_bounce": RSI4045BounceStrategy,
    "macd_bull_crossover": MACDBullCrossoverStrategy,
    "supertrend": SuperTrendStrategy,
    "inside_bar_breakout": InsideBarBreakoutStrategy,
    "multi_year_breakout": MultiYearBreakoutStrategy,
    "sector_rotation_momentum": SectorRotationMomentumStrategy,
    # Bear (12)
    "bear_flag_breakdown": BearFlagBreakdownStrategy,
    "death_crossover": DeathCrossoverStrategy,
    "ema_resistance": EMAResistanceStrategy,
    "descending_triangle": DescendingTriangleStrategy,
    "head_shoulders": HeadShouldersStrategy,
    "double_top": DoubleTopStrategy,
    "rsi_55_60_rejection": RSI5560RejectionStrategy,
    "lh_ll": LHLLStrategy,
    "52w_low_breakdown": FiftyTwoWeekLowBreakdownStrategy,
    "double_bottom": DoubleBottomStrategy,
    "inverse_head_shoulders": InverseHeadShouldersStrategy,
    "bullish_rsi_divergence": BullishRSIDivergenceStrategy,
    # Sideways (10)
    "support_resistance_range": SupportBuyResistanceSellStrategy,
    "bollinger_squeeze_mr": BollingerSqueezeMeanReversionStrategy,
    "rsi_70_30": RSI7030Strategy,
    "rectangle_box_range": RectangleBoxRangeStrategy,
    "stochastic_crossover": StochasticCrossoverStrategy,
    "vwap_mean_reversion": VWAPMeanReversionStrategy,
    "false_breakout_fade": FalseBreakoutFadeStrategy,
    "pivot_point_reversal": PivotPointReversalStrategy,
    "donchian_bounce": DonchianBounceStrategy,
    "iron_condor": IronCondorPlaceholderStrategy,
    # Gap (13)
    "gap_up_and_go": GapUpAndGoStrategy,
    "breakaway_gap": BreakawayGapStrategy,
    "gap_fill": GapFillStrategy,
    "gap_up_vwap_pullback": GapUpVWAPPullbackStrategy,
    "gap_up_9ema_bounce": GapUp9EMABounceStrategy,
    "island_reversal": IslandReversalStrategy,
    "exhaustion_gap_reversal": ExhaustionGapReversalStrategy,
    "premarket_high_breakout": PreMarketHighBreakoutStrategy,
    "earnings_gap_continuation": EarningsGapContinuationStrategy,
    "runaway_gap": RunawayGapStrategy,
    "morning_star_gapdown": MorningStarGapDownStrategy,
    "o_equals_l_gapup": OEqualsLGapUpStrategy,
    "nr7_gap_breakout": NR7GapBreakoutStrategy,
}


def list_strategies():
    return sorted(REGISTRY.keys())


def get_strategy(name: str, config: dict = None):
    cls = REGISTRY[name]
    return cls(config=config)
