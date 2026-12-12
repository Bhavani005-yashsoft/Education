"""
Market Regime Skill - Macro & Sector Rotation Radar
Prevents buying breakouts during broader market crash or high-volatility bear regime.
"""

from dataclasses import dataclass
from typing import Dict, List, Any, Optional
from enum import Enum
import pandas as pd
import numpy as np


@dataclass
class RegimeParameters:
    """Parameters for a given market regime."""
    regime: 'MarketRegime'
    max_risk_pct: float
    max_trades: int
    new_entries_allowed: bool
    allowed_sectors: Optional[List[str]] = None
    reason: str = ""
    top_sectors: Optional[List[str]] = None


class MarketRegime(str, Enum):
    """Market regime states."""
    BULLISH = "BULLISH"
    CAUTIOUS = "CAUTIOUS"
    BEARISH = "BEARISH"
    UNKNOWN = "UNKNOWN"


@dataclass
class SectorData:
    """Sector data for rotation analysis."""
    name: str
    close: float
    change_pct: float
    relative_strength: float = 0.0


def calculate_nifty_trend(
    nifty_close: pd.Series,
    ema_short: int = 20,
    ema_medium: int = 50,
) -> str:
    """
    Calculate Nifty trend state based on EMA alignment.

    Returns:
        "BULLISH" if close > EMA20 > EMA50
        "BEARISH" if close < EMA50
        "SIDEWAYS" if between EMAs
        "UNKNOWN" if insufficient data
    """
    if len(nifty_close) < ema_medium:
        return "UNKNOWN"

    ema20 = nifty_close.ewm(span=ema_short, adjust=False).mean()
    ema50 = nifty_close.ewm(span=ema_medium, adjust=False).mean()

    current_close = nifty_close.iloc[-1]
    current_ema20 = ema20.iloc[-1]
    current_ema50 = ema50.iloc[-1]

    if current_close > current_ema20 > current_ema50:
        return "BULLISH"
    elif current_close < current_ema50:
        return "BEARISH"
    else:
        return "SIDEWAYS"


def check_vix_level(vix: float) -> str:
    """
    Classify VIX level.

    Returns:
        "LOW" if VIX < 16
        "MODERATE" if 16 <= VIX <= 20
        "HIGH" if VIX > 20
    """
    if vix < 16:
        return "LOW"
    elif vix <= 20:
        return "MODERATE"
    else:
        return "HIGH"


def calculate_sector_strength(
    sector_data: Dict[str, Dict[str, float]],
    nifty_change_pct: float,
    top_n: Optional[int] = None,
) -> Dict[str, float]:
    """
    Calculate sector relative strength vs Nifty.

    Args:
        sector_data: Dict of sector_name -> {"close": float, "change_pct": float}
        nifty_change_pct: Nifty 50 change percentage
        top_n: If set, return only top N sectors

    Returns:
        Dict of sector_name -> relative_strength (sector_change - nifty_change)
    """
    strengths = {}
    for sector, data in sector_data.items():
        sector_change = data.get("change_pct", 0.0)
        relative_strength = sector_change - nifty_change_pct
        strengths[sector] = relative_strength

    # Sort by strength descending
    sorted_sectors = dict(sorted(strengths.items(), key=lambda x: x[1], reverse=True))

    if top_n:
        return dict(list(sorted_sectors.items())[:top_n])

    return sorted_sectors


def determine_market_regime(
    nifty_close: float,
    nifty_ema20: float,
    nifty_ema50: float,
    vix: float,
    sector_data: Optional[Dict[str, Dict[str, float]]] = None,
    nifty_change_pct: float = 0.0,
) -> RegimeParameters:
    """
    Determine complete market regime with parameters.

    Logic per blueprint:
    - BULLISH: Nifty > 20 EMA > 50 EMA AND VIX < 16 -> max_risk=1.0%, max_trades=5
    - CAUTIOUS: Nifty between EMAs OR VIX 16-20 -> max_risk=0.5%, max_trades=3, top 2 sectors
    - BEARISH: Nifty < 50 EMA OR VIX > 20 -> NEW_ENTRIES=BLOCKED
    """
    # Bearish conditions (highest priority - veto)
    if nifty_close < nifty_ema50 or vix > 20:
        return RegimeParameters(
            regime=MarketRegime.BEARISH,
            max_risk_pct=0.0,
            max_trades=0,
            new_entries_allowed=False,
            reason=f"Bearish: Nifty {nifty_close:.0f} < 50EMA {nifty_ema50:.0f} or VIX {vix:.1f} > 20",
        )

    # Bullish conditions
    nifty_above_ema20 = nifty_close > nifty_ema20
    ema20_above_ema50 = nifty_ema20 > nifty_ema50
    vix_low = vix < 16

    if nifty_above_ema20 and ema20_above_ema50 and vix_low:
        # Get top sectors if provided
        top_sectors = None
        allowed_sectors = None
        if sector_data:
            strengths = calculate_sector_strength(sector_data, nifty_change_pct)
            top_sectors = list(strengths.keys())[:5]  # Top 5 for reference
            allowed_sectors = None  # All sectors allowed in bullish

        return RegimeParameters(
            regime=MarketRegime.BULLISH,
            max_risk_pct=0.01,
            max_trades=5,
            new_entries_allowed=True,
            allowed_sectors=allowed_sectors,
            reason=f"Bullish: Nifty > 20EMA > 50EMA, VIX={vix:.1f}",
            top_sectors=top_sectors,
        )

    # Cautious conditions
    nifty_between_emas = not nifty_above_ema20 and nifty_close > nifty_ema50
    vix_moderate = 16 <= vix <= 20

    if nifty_between_emas or vix_moderate:
        # Get top 2 sectors for cautious regime
        allowed_sectors = None
        top_sectors = None
        if sector_data:
            strengths = calculate_sector_strength(sector_data, nifty_change_pct, top_n=2)
            allowed_sectors = list(strengths.keys())
            top_sectors = list(strengths.keys())[:5]

        reason_parts = []
        if nifty_between_emas:
            reason_parts.append(f"Nifty between EMAs ({nifty_ema50:.0f} < {nifty_close:.0f} < {nifty_ema20:.0f})")
        if vix_moderate:
            reason_parts.append(f"VIX elevated ({vix:.1f})")

        return RegimeParameters(
            regime=MarketRegime.CAUTIOUS,
            max_risk_pct=0.005,
            max_trades=3,
            new_entries_allowed=True,
            allowed_sectors=allowed_sectors,
            reason=f"Cautious: {'; '.join(reason_parts)}",
            top_sectors=top_sectors,
        )

    # Default to cautious
    return RegimeParameters(
        regime=MarketRegime.CAUTIOUS,
        max_risk_pct=0.005,
        max_trades=3,
        new_entries_allowed=True,
        reason="Default cautious",
    )


def get_regime_parameters(
    regime: MarketRegime,
    allowed_sectors: Optional[List[str]] = None,
) -> RegimeParameters:
    """Get standard parameters for a regime."""
    configs = {
        MarketRegime.BULLISH: RegimeParameters(
            regime=MarketRegime.BULLISH,
            max_risk_pct=0.01,
            max_trades=5,
            new_entries_allowed=True,
            allowed_sectors=None,
        ),
        MarketRegime.CAUTIOUS: RegimeParameters(
            regime=MarketRegime.CAUTIOUS,
            max_risk_pct=0.005,
            max_trades=3,
            new_entries_allowed=True,
            allowed_sectors=allowed_sectors,
        ),
        MarketRegime.BEARISH: RegimeParameters(
            regime=MarketRegime.BEARISH,
            max_risk_pct=0.0,
            max_trades=0,
            new_entries_allowed=False,
            allowed_sectors=None,
        ),
        MarketRegime.UNKNOWN: RegimeParameters(
            regime=MarketRegime.UNKNOWN,
            max_risk_pct=0.005,
            max_trades=2,
            new_entries_allowed=True,
            allowed_sectors=None,
        ),
    }
    return configs.get(regime, configs[MarketRegime.UNKNOWN])


class MarketRegimeSkill:
    """
    Market Regime Skill - Macro & Sector Rotation Radar.
    Analyzes Nifty 50, India VIX, and sector rotation to determine regime.
    """

    def __init__(self):
        self.current_regime: Optional[RegimeParameters] = None

    def analyze(
        self,
        market_data: Dict[str, Any],
    ) -> RegimeParameters:
        """
        Analyze market data and determine regime.

        Args:
            market_data: Dict containing:
                - nifty: {"close": float, "ema_20": float, "ema_50": float}
                - vix: float
                - sectors: Dict[sector_name, {"close": float, "change_pct": float}]
                - nifty_change_pct: float (optional)

        Returns:
            RegimeParameters with regime and trading parameters
        """
        nifty = market_data.get("nifty", {})
        nifty_close = nifty.get("close", 0)
        nifty_ema20 = nifty.get("ema_20", 0)
        nifty_ema50 = nifty.get("ema_50", 0)
        vix = market_data.get("vix", 20)
        sector_data = market_data.get("sectors", {})
        nifty_change_pct = market_data.get("nifty_change_pct", 0.0)

        regime_params = determine_market_regime(
            nifty_close=nifty_close,
            nifty_ema20=nifty_ema20,
            nifty_ema50=nifty_ema50,
            vix=vix,
            sector_data=sector_data,
            nifty_change_pct=nifty_change_pct,
        )

        self.current_regime = regime_params
        return regime_params

    def get_regime(self) -> Optional[RegimeParameters]:
        """Get current regime."""
        return self.current_regime

    def is_entry_allowed(self) -> bool:
        """Check if new entries allowed in current regime."""
        return self.current_regime.new_entries_allowed if self.current_regime else False

    def get_max_risk(self) -> float:
        """Get max risk per trade for current regime."""
        return self.current_regime.max_risk_pct if self.current_regime else 0.005

    def get_max_trades(self) -> int:
        """Get max open trades for current regime."""
        return self.current_regime.max_trades if self.current_regime else 3

    def get_allowed_sectors(self) -> Optional[List[str]]:
        """Get allowed sectors for current regime."""
        return self.current_regime.allowed_sectors if self.current_regime else None

    def filter_sectors(self, sectors: List[str]) -> List[str]:
        """Filter sectors based on current regime."""
        allowed = self.get_allowed_sectors()
        if allowed is None:
            return sectors  # All sectors allowed
        return [s for s in sectors if s in allowed]
