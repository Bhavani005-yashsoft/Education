"""
Risk Governor Skill - Deterministic Capital Protection (Veto Power)
Hardcoded mathematical rules that the LLM cannot override.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from enum import Enum
import math

from config.settings import (
    CAPITAL,
    MAX_RISK_PER_TRADE,
    MAX_OPEN_POSITIONS,
    MAX_CAPITAL_PER_STOCK,
    MAX_STOCKS_PER_SECTOR,
    MAX_PORTFOLIO_HEAT,
    ATR_SL_MULTIPLIER,
    TARGET_RR_MULTIPLIER,
)


@dataclass
class PositionSizingResult:
    """Result of position sizing calculation."""
    quantity: int
    stop_loss: float
    target_1: float
    risk_per_share: float
    risk_amount: float
    risk_pct_of_capital: float
    capital_used: float
    capital_pct: float


@dataclass
class TradeValidationResult:
    """Result of trade validation."""
    is_valid: bool
    reason: str
    quantity: int = 0
    stop_loss: float = 0.0
    target_1: float = 0.0
    risk_pct_used: float = 0.0


class MarketRegime(str, Enum):
    """Market regime states."""
    BULLISH = "BULLISH"
    CAUTIOUS = "CAUTIOUS"
    BEARISH = "BEARISH"


def calculate_stop_loss(entry_price: float, atr: float, multiplier: float = ATR_SL_MULTIPLIER) -> float:
    """
    Calculate initial stop-loss: SL = Entry Price - (multiplier * ATR)

    Args:
        entry_price: Entry price for the trade
        atr: Average True Range (14 period)
        multiplier: ATR multiplier (default 1.5)

    Returns:
        Stop-loss price

    Raises:
        ValueError: If ATR is not positive
    """
    if atr <= 0:
        raise ValueError("ATR must be positive")
    return entry_price - (multiplier * atr)


def calculate_target(entry_price: float, stop_loss: float, rr_multiplier: float = TARGET_RR_MULTIPLIER) -> float:
    """
    Calculate initial target: Target = Entry + (rr_multiplier * (Entry - SL))

    Args:
        entry_price: Entry price for the trade
        stop_loss: Stop-loss price
        rr_multiplier: Risk-reward multiplier (default 2.0 for 1:2)

    Returns:
        Target price

    Raises:
        ValueError: If stop_loss >= entry_price
    """
    if stop_loss >= entry_price:
        raise ValueError("Stop loss must be below entry price")
    risk = entry_price - stop_loss
    return entry_price + (rr_multiplier * risk)


def calculate_position_size(
    capital: float,
    entry_price: float,
    atr: float,
    risk_pct: float = MAX_RISK_PER_TRADE,
    max_capital_pct: float = MAX_CAPITAL_PER_STOCK,
    atr_multiplier: float = ATR_SL_MULTIPLIER,
    rr_multiplier: float = TARGET_RR_MULTIPLIER,
) -> PositionSizingResult:
    """
    Calculate position size based on 1% risk rule with 20% capital cap.

    Formula: Qty = floor((Capital * Risk%) / (Entry - SL))
    Where SL = Entry - (1.5 * ATR)

    Args:
        capital: Total capital
        entry_price: Entry price
        atr: Average True Range
        risk_pct: Risk percentage per trade (default 1%)
        max_capital_pct: Maximum capital per stock (default 20%)
        atr_multiplier: ATR multiplier for SL
        rr_multiplier: Risk-reward multiplier for target

    Returns:
        PositionSizingResult with all calculated values

    Raises:
        ValueError: If ATR or entry_price not positive
    """
    if atr <= 0:
        raise ValueError("ATR must be positive")
    if entry_price <= 0:
        raise ValueError("Entry price must be positive")

    # Calculate stop loss
    stop_loss = calculate_stop_loss(entry_price, atr, atr_multiplier)
    risk_per_share = entry_price - stop_loss

    # Risk-based quantity
    max_risk_amount = capital * risk_pct
    qty_risk_based = int(math.floor(max_risk_amount / risk_per_share))

    # Capital-cap-based quantity (20% max per stock)
    max_capital_per_stock = capital * max_capital_pct
    qty_capital_capped = int(math.floor(max_capital_per_stock / entry_price))

    # Take minimum of both constraints
    quantity = min(qty_risk_based, qty_capital_capped)

    # Ensure at least 1 share if valid
    if quantity < 1:
        quantity = 0

    # Calculate actual values
    capital_used = quantity * entry_price
    capital_pct = capital_used / capital if capital > 0 else 0
    risk_amount = quantity * risk_per_share
    risk_pct_of_capital = risk_amount / capital if capital > 0 else 0

    # Calculate target
    target_1 = calculate_target(entry_price, stop_loss, rr_multiplier)

    return PositionSizingResult(
        quantity=quantity,
        stop_loss=stop_loss,
        target_1=target_1,
        risk_per_share=risk_per_share,
        risk_amount=risk_amount,
        risk_pct_of_capital=risk_pct_of_capital,
        capital_used=capital_used,
        capital_pct=capital_pct,
    )


def calculate_portfolio_heat(capital: float, open_trades: List[Dict[str, Any]]) -> float:
    """
    Calculate total portfolio heat (sum of risk across all open trades).

    Args:
        capital: Total capital
        open_trades: List of open trade dicts with entry_price, stop_loss, quantity

    Returns:
        Portfolio heat as percentage of capital (0.0 to 1.0+)
    """
    if capital <= 0:
        return 0.0

    total_risk = 0.0
    for trade in open_trades:
        entry = trade.get("entry_price", 0)
        sl = trade.get("stop_loss", 0)
        qty = trade.get("quantity", 0)
        if entry > sl and qty > 0:
            total_risk += (entry - sl) * qty

    return total_risk / capital


def validate_sector_cap(
    open_positions: List[Dict[str, Any]],
    new_trade_sector: str,
    max_per_sector: int = MAX_STOCKS_PER_SECTOR,
) -> TradeValidationResult:
    """
    Validate sector concentration cap (max 2 stocks per sector).

    Args:
        open_positions: List of open position dicts with sector
        new_trade_sector: Sector of the new trade
        max_per_sector: Maximum stocks per sector

    Returns:
        TradeValidationResult
    """
    sector_count = sum(1 for pos in open_positions if pos.get("sector") == new_trade_sector)

    if sector_count >= max_per_sector:
        return TradeValidationResult(
            is_valid=False,
            reason=f"Sector cap exceeded: {sector_count}/{max_per_sector} stocks in {new_trade_sector}",
        )

    return TradeValidationResult(is_valid=True, reason="Sector cap OK")


def validate_concentration_caps(
    capital: float,
    open_positions: List[Dict[str, Any]],
    new_trade: Dict[str, Any],
) -> TradeValidationResult:
    """
    Validate all concentration caps:
    - Max 20% capital per single stock
    - Max 2 stocks per sector
    - Max 5% portfolio heat

    Args:
        capital: Total capital
        open_positions: List of existing open positions
        new_trade: Dict with symbol, sector, entry_price, stop_loss, quantity

    Returns:
        TradeValidationResult
    """
    # Check single stock capital cap (20%)
    new_capital = new_trade["entry_price"] * new_trade["quantity"]
    if new_capital > capital * MAX_CAPITAL_PER_STOCK:
        return TradeValidationResult(
            is_valid=False,
            reason=f"Single stock capital cap exceeded: {new_capital:.0f} > {capital * MAX_CAPITAL_PER_STOCK:.0f} (20%)",
        )

    # Check sector cap (max 2 per sector)
    sector_result = validate_sector_cap(open_positions, new_trade["sector"])
    if not sector_result.is_valid:
        return sector_result

    # Check portfolio heat (max 5%)
    all_trades = open_positions + [new_trade]
    heat = calculate_portfolio_heat(capital, all_trades)
    if heat > MAX_PORTFOLIO_HEAT:
        return TradeValidationResult(
            is_valid=False,
            reason=f"Portfolio heat exceeded: {heat:.2%} > {MAX_PORTFOLIO_HEAT:.0%}",
        )

    return TradeValidationResult(is_valid=True, reason="All concentration caps OK")


class RiskGovernor:
    """
    Risk Governor - Deterministic capital protection with veto power.
    Hardcoded mathematical rules that cannot be overridden by LLM.
    """

    # Regime-based risk adjustments
    REGIME_CONFIG = {
        MarketRegime.BULLISH: {"risk_pct": 0.01, "max_trades": 5, "entries_allowed": True},
        MarketRegime.CAUTIOUS: {"risk_pct": 0.005, "max_trades": 3, "entries_allowed": True},
        MarketRegime.BEARISH: {"risk_pct": 0.0, "max_trades": 0, "entries_allowed": False},
    }

    def __init__(
        self,
        capital: float = CAPITAL,
        regime: str = "BULLISH",
        max_risk_per_trade: float = MAX_RISK_PER_TRADE,
        max_open_positions: int = MAX_OPEN_POSITIONS,
    ):
        self.capital = capital
        self.regime = MarketRegime(regime) if isinstance(regime, str) else regime
        self.max_risk_per_trade = max_risk_per_trade
        self.max_open_positions = max_open_positions
        self.regime_config = self.REGIME_CONFIG.get(self.regime, self.REGIME_CONFIG[MarketRegime.BULLISH])

    def validate_new_trade(
        self,
        symbol: str,
        sector: str,
        entry_price: float,
        atr: float,
        open_positions: Optional[List[Dict[str, Any]]] = None,
    ) -> TradeValidationResult:
        """
        Validate a new trade against all risk rules.

        Args:
            symbol: Stock symbol
            sector: Stock sector
            entry_price: Entry price
            atr: Average True Range (14)
            open_positions: List of existing open positions

        Returns:
            TradeValidationResult with validation outcome and calculated levels
        """
        if open_positions is None:
            open_positions = []

        # Check regime allows new entries
        if not self.regime_config["entries_allowed"]:
            return TradeValidationResult(
                is_valid=False,
                reason=f"New entries blocked in {self.regime.value} regime",
                risk_pct_used=self.regime_config["risk_pct"],
            )

        # Check max open positions
        if len(open_positions) >= self.regime_config["max_trades"]:
            return TradeValidationResult(
                is_valid=False,
                reason=f"Max open positions ({self.regime_config['max_trades']}) reached for {self.regime.value} regime",
                risk_pct_used=self.regime_config["risk_pct"],
            )

        # Calculate position sizing with regime-adjusted risk
        risk_pct = self.regime_config["risk_pct"]
        try:
            sizing = calculate_position_size(
                capital=self.capital,
                entry_price=entry_price,
                atr=atr,
                risk_pct=risk_pct,
            )
        except ValueError as e:
            return TradeValidationResult(
                is_valid=False,
                reason=str(e),
                risk_pct_used=risk_pct,
            )

        if sizing.quantity == 0:
            return TradeValidationResult(
                is_valid=False,
                reason="Position size calculated as 0",
                risk_pct_used=risk_pct,
            )

        # Validate concentration caps
        new_trade = {
            "symbol": symbol,
            "sector": sector,
            "entry_price": entry_price,
            "stop_loss": sizing.stop_loss,
            "quantity": sizing.quantity,
        }
        cap_result = validate_concentration_caps(self.capital, open_positions, new_trade)
        if not cap_result.is_valid:
            return TradeValidationResult(
                is_valid=False,
                reason=cap_result.reason,
                risk_pct_used=risk_pct,
            )

        # All checks passed
        return TradeValidationResult(
            is_valid=True,
            reason="All risk checks passed",
            quantity=sizing.quantity,
            stop_loss=sizing.stop_loss,
            target_1=sizing.target_1,
            risk_pct_used=risk_pct,
        )

    def update_trailing_stop(
        self,
        entry_price: float,
        current_sl: float,
        current_price: float,
        ema_10: float,
        atr: float,
        partial_booked: bool = False,
    ) -> float:
        """
        Update trailing stop-loss per Big Bull Trailing Protocol.

        Args:
            entry_price: Original entry price
            current_sl: Current stop-loss
            current_price: Current market price (LTP)
            ema_10: 10-day EMA
            atr: Current ATR(14)
            partial_booked: Whether 50% partial profit booked

        Returns:
            Updated stop-loss price
        """
        if not partial_booked:
            # Before partial booking: fixed at initial SL
            return current_sl

        # After partial booking: trail below max(10 EMA, Close - 1.5*ATR)
        trail_level_ema = ema_10
        trail_level_atr = current_price - (1.5 * atr)
        new_sl = max(trail_level_ema, trail_level_atr)

        # Only move SL up, never down
        return max(current_sl, new_sl)

    def check_partial_profit_booking(
        self,
        current_price: float,
        target_1: float,
        partial_booked: bool,
    ) -> tuple[bool, float]:
        """
        Check if 1:2 target hit for partial profit booking.

        Args:
            current_price: Current market price
            target_1: 1:2 target price
            partial_booked: Whether partial already booked

        Returns:
            Tuple of (should_book, new_sl_after_booking)
        """
        if partial_booked:
            return False, 0.0

        if current_price >= target_1:
            # Book 50%, move SL to entry + 0.2% buffer
            return True, 0.0  # new_sl calculated by caller

        return False, 0.0
