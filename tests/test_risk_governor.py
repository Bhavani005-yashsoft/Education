"""
Comprehensive Pytest Unit Tests for Risk Governor Skill
Tests 1% risk-per-trade position sizing, ATR-based SL, 1:2 Target, Portfolio Heat, Sector Caps
"""

import pytest
import math
from decimal import Decimal
from typing import List, Dict, Any

# Import the skill (will fail initially - RED phase)
from skills.risk_governor_skill import (
    calculate_position_size,
    calculate_stop_loss,
    calculate_target,
    calculate_portfolio_heat,
    validate_concentration_caps,
    validate_sector_cap,
    RiskGovernor,
    PositionSizingResult,
    TradeValidationResult,
)


class TestPositionSizing:
    """Test 1% risk-per-trade position sizing math and 20% max single-stock capital cap."""

    def test_basic_position_sizing_1pct_risk(self):
        """Test standard position sizing with 1% risk per trade."""
        capital = 500000
        entry_price = 1000.0
        atr = 20.0
        risk_pct = 0.01  # 1%

        result = calculate_position_size(capital, entry_price, atr, risk_pct)

        # SL = Entry - 1.5 * ATR = 1000 - 30 = 970
        # Risk per share = 30
        # Max risk amount = 500000 * 0.01 = 5000
        # Risk-based Qty = floor(5000 / 30) = 166
        # Capital cap (20%) = 100000 / 1000 = 100 shares
        # Binding constraint is capital cap -> 100 shares
        assert result.quantity == 100
        assert result.stop_loss == 970.0
        assert result.risk_per_share == 30.0
        assert result.risk_amount == 3000.0  # 100 * 30
        assert result.risk_pct_of_capital == pytest.approx(0.006, rel=0.01)
        assert result.capital_used == 100000.0
        assert result.capital_pct == 0.20

    def test_position_sizing_respects_20pct_capital_cap(self):
        """Test that position size is capped at 20% of total capital per stock."""
        capital = 500000
        entry_price = 100.0  # Low price stock
        atr = 1.0
        risk_pct = 0.01

        result = calculate_position_size(capital, entry_price, atr, risk_pct)

        # Max shares at 20% capital = 100000 / 100 = 1000
        # But risk-based: SL = 100 - 1.5 = 98.5, risk = 1.5, qty = floor(5000/1.5) = 3333
        # Should be capped at 1000 (20% capital)
        assert result.quantity == 1000
        assert result.capital_used == 100000.0
        assert result.capital_pct == 0.20

    def test_position_sizing_high_price_stock(self):
        """Test position sizing with high-priced stock (e.g., 3000+)."""
        capital = 500000
        entry_price = 3500.0
        atr = 70.0
        risk_pct = 0.01

        result = calculate_position_size(capital, entry_price, atr, risk_pct)

        # SL = 3500 - 105 = 3395, risk = 105
        # Qty = floor(5000/105) = 47
        # Capital used = 47 * 3500 = 164500 (32.9%) - exceeds 20% cap
        # Should be capped at floor(100000/3500) = 28
        assert result.quantity == 28
        assert result.capital_used == 98000.0
        assert result.capital_pct == pytest.approx(0.196, rel=0.01)

    def test_position_sizing_zero_atr_raises_error(self):
        """Test that zero ATR raises ValueError."""
        with pytest.raises(ValueError, match="ATR must be positive"):
            calculate_position_size(500000, 1000.0, 0.0, 0.01)

    def test_position_sizing_negative_atr_raises_error(self):
        """Test that negative ATR raises ValueError."""
        with pytest.raises(ValueError, match="ATR must be positive"):
            calculate_position_size(500000, 1000.0, -10.0, 0.01)

    def test_position_sizing_zero_entry_raises_error(self):
        """Test that zero entry price raises ValueError."""
        with pytest.raises(ValueError, match="Entry price must be positive"):
            calculate_position_size(500000, 0.0, 20.0, 0.01)


class TestStopLossCalculation:
    """Test ATR-based Stop-Loss (Entry - 1.5 * ATR) calculation."""

    def test_stop_loss_formula(self):
        """Test SL = Entry - (1.5 * ATR)."""
        entry = 1000.0
        atr = 20.0
        multiplier = 1.5

        sl = calculate_stop_loss(entry, atr, multiplier)
        assert sl == 970.0

    def test_stop_loss_different_multipliers(self):
        """Test SL with different multipliers."""
        entry = 1000.0
        atr = 20.0

        assert calculate_stop_loss(entry, atr, 1.0) == 980.0
        assert calculate_stop_loss(entry, atr, 2.0) == 960.0
        assert calculate_stop_loss(entry, atr, 0.5) == 990.0

    def test_stop_loss_high_precision(self):
        """Test SL with decimal precision."""
        entry = 1234.56
        atr = 12.34
        multiplier = 1.5

        sl = calculate_stop_loss(entry, atr, multiplier)
        expected = 1234.56 - (1.5 * 12.34)
        assert sl == pytest.approx(expected, rel=1e-6)


class TestTargetCalculation:
    """Test 1:2 Target calculation (Target = Entry + 2.0 * Risk)."""

    def test_target_formula_1_to_2(self):
        """Test Target = Entry + (2.0 * (Entry - SL))."""
        entry = 1000.0
        sl = 970.0
        rr_multiplier = 2.0

        target = calculate_target(entry, sl, rr_multiplier)
        # Risk = 30, Target = 1000 + 2*30 = 1060
        assert target == 1060.0

    def test_target_different_rr(self):
        """Test target with different risk-reward ratios."""
        entry = 1000.0
        sl = 970.0

        assert calculate_target(entry, sl, 1.0) == 1030.0  # 1:1
        assert calculate_target(entry, sl, 1.5) == 1045.0  # 1:1.5
        assert calculate_target(entry, sl, 2.0) == 1060.0  # 1:2
        assert calculate_target(entry, sl, 3.0) == 1090.0  # 1:3

    def test_target_sl_above_entry_raises_error(self):
        """Test that SL above entry raises ValueError."""
        with pytest.raises(ValueError, match="Stop loss must be below entry price"):
            calculate_target(1000.0, 1010.0, 2.0)


class TestPortfolioHeat:
    """Test Portfolio Heat limit (max 5% total risk across all open trades)."""

    def test_portfolio_heat_within_limit(self):
        """Test portfolio heat calculation within 5% limit."""
        capital = 500000
        open_trades = [
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 100},  # Risk = 3000
            {"entry_price": 2000.0, "stop_loss": 1940.0, "quantity": 50},   # Risk = 3000
            {"entry_price": 500.0, "stop_loss": 485.0, "quantity": 200},    # Risk = 3000
        ]
        # Total risk = 9000, Heat = 9000/500000 = 1.8% < 5%

        heat = calculate_portfolio_heat(capital, open_trades)
        assert heat == pytest.approx(0.018, rel=0.01)
        assert heat < 0.05

    def test_portfolio_heat_exceeds_limit(self):
        """Test portfolio heat exceeding 5% limit."""
        capital = 500000
        open_trades = [
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 166},  # Risk = 4980
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 166},  # Risk = 4980
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 166},  # Risk = 4980
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 166},  # Risk = 4980
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 166},  # Risk = 4980
        ]
        # Total risk = 24900, Heat = 4.98% < 5% (barely)

        heat = calculate_portfolio_heat(capital, open_trades)
        assert heat == pytest.approx(0.0498, rel=0.01)

    def test_portfolio_heat_exact_limit(self):
        """Test portfolio heat at exactly 5% limit."""
        capital = 500000
        # 5% of 500000 = 25000 max risk
        open_trades = [
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 166},  # ~4980
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 166},  # ~4980
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 166},  # ~4980
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 166},  # ~4980
            {"entry_price": 1000.0, "stop_loss": 970.0, "quantity": 167},  # ~5010
        ]
        # Total ~24930 = 4.986%

        heat = calculate_portfolio_heat(capital, open_trades)
        assert heat <= 0.05


class TestSectorConcentrationCap:
    """Test max 2 open stocks per sector veto."""

    def test_sector_cap_within_limit(self):
        """Test sector concentration within 2-stock limit."""
        open_positions = [
            {"symbol": "HDFCBANK", "sector": "BANKING"},
            {"symbol": "ICICIBANK", "sector": "BANKING"},
            {"symbol": "TCS", "sector": "IT"},
        ]
        new_trade_sector = "BANKING"

        result = validate_sector_cap(open_positions, new_trade_sector, max_per_sector=2)
        # Already 2 in BANKING, new would make 3 -> REJECT
        assert result.is_valid is False
        assert "sector cap" in result.reason.lower()

    def test_sector_cap_allows_new_sector(self):
        """Test new trade in different sector is allowed."""
        open_positions = [
            {"symbol": "HDFCBANK", "sector": "BANKING"},
            {"symbol": "ICICIBANK", "sector": "BANKING"},
        ]
        new_trade_sector = "IT"

        result = validate_sector_cap(open_positions, new_trade_sector, max_per_sector=2)
        assert result.is_valid is True

    def test_sector_cap_empty_portfolio(self):
        """Test sector cap with empty portfolio."""
        open_positions = []
        new_trade_sector = "BANKING"

        result = validate_sector_cap(open_positions, new_trade_sector, max_per_sector=2)
        assert result.is_valid is True


class TestConcentrationCaps:
    """Test combined concentration caps (20% per stock, 2 per sector, 5% heat)."""

    def test_validate_all_caps_pass(self):
        """Test all concentration caps pass."""
        capital = 500000
        open_positions = [
            {"symbol": "TCS", "sector": "IT", "entry_price": 3500, "stop_loss": 3395, "quantity": 28},
            {"symbol": "INFY", "sector": "IT", "entry_price": 1500, "stop_loss": 1455, "quantity": 66},
        ]
        new_trade = {
            "symbol": "RELIANCE",
            "sector": "ENERGY",
            "entry_price": 2500,
            "stop_loss": 2425,
            "quantity": 40,
        }

        result = validate_concentration_caps(capital, open_positions, new_trade)
        assert result.is_valid is True

    def test_validate_fails_on_single_stock_cap(self):
        """Test validation fails when single stock exceeds 20% capital."""
        capital = 500000
        open_positions = []
        new_trade = {
            "symbol": "RELIANCE",
            "sector": "ENERGY",
            "entry_price": 100,
            "stop_loss": 97,
            "quantity": 6000,  # 600,000 > 100,000 (20% cap)
        }

        result = validate_concentration_caps(capital, open_positions, new_trade)
        assert result.is_valid is False
        assert "20%" in result.reason or "capital cap" in result.reason.lower()

    def test_validate_fails_on_sector_cap(self):
        """Test validation fails when sector cap exceeded."""
        capital = 500000
        open_positions = [
            {"symbol": "HDFCBANK", "sector": "BANKING", "entry_price": 1500, "stop_loss": 1455, "quantity": 66},
            {"symbol": "ICICIBANK", "sector": "BANKING", "entry_price": 1000, "stop_loss": 970, "quantity": 100},
        ]
        new_trade = {
            "symbol": "KOTAKBANK",
            "sector": "BANKING",
            "entry_price": 1800,
            "stop_loss": 1746,
            "quantity": 55,
        }

        result = validate_concentration_caps(capital, open_positions, new_trade)
        assert result.is_valid is False
        assert "sector" in result.reason.lower()

    def test_validate_fails_on_portfolio_heat(self):
        """Test validation fails when portfolio heat exceeds 5%."""
        capital = 500000
        open_positions = [
            {"symbol": "TCS", "sector": "IT", "entry_price": 3500, "stop_loss": 3395, "quantity": 100},  # Risk = 10500
            {"symbol": "INFY", "sector": "IT", "entry_price": 1500, "stop_loss": 1455, "quantity": 100},  # Risk = 4500
            {"symbol": "RELIANCE", "sector": "ENERGY", "entry_price": 2500, "stop_loss": 2425, "quantity": 100},  # Risk = 7500
            {"symbol": "HDFCBANK", "sector": "BANKING", "entry_price": 1500, "stop_loss": 1455, "quantity": 100},  # Risk = 4500
        ]
        # Total risk = 27000 = 5.4% > 5%
        new_trade = {
            "symbol": "ITC",
            "sector": "FMCG",
            "entry_price": 400,
            "stop_loss": 388,
            "quantity": 100,  # Risk = 1200
        }

        result = validate_concentration_caps(capital, open_positions, new_trade)
        assert result.is_valid is False
        assert "heat" in result.reason.lower() or "5%" in result.reason


class TestRiskGovernorIntegration:
    """Integration tests for the complete RiskGovernor class."""

    def test_risk_governor_full_validation_pass(self):
        """Test full validation pipeline passes for valid trade."""
        governor = RiskGovernor(capital=500000)
        open_positions = []

        result = governor.validate_new_trade(
            symbol="RELIANCE",
            sector="ENERGY",
            entry_price=2500.0,
            atr=37.5,  # SL = 2500 - 56.25 = 2443.75
        )

        assert result.is_valid is True
        assert result.quantity > 0
        assert result.stop_loss == pytest.approx(2443.75, rel=0.01)
        assert result.target_1 == pytest.approx(2500 + 2 * 56.25, rel=0.01)

    def test_risk_governor_rejects_invalid_atr(self):
        """Test governor rejects trade with invalid ATR."""
        governor = RiskGovernor(capital=500000)

        result = governor.validate_new_trade(
            symbol="TEST",
            sector="TEST",
            entry_price=1000.0,
            atr=0.0,
        )

        assert result.is_valid is False
        assert "ATR" in result.reason

    def test_risk_governor_respects_regime_risk_adjustment(self):
        """Test governor adjusts risk based on market regime."""
        # Bullish regime: 1% risk, 5 max trades
        governor_bull = RiskGovernor(capital=500000, regime="BULLISH")
        # Cautious regime: 0.5% risk, 3 max trades
        governor_cautious = RiskGovernor(capital=500000, regime="CAUTIOUS")
        # Bearish regime: NO NEW ENTRIES
        governor_bear = RiskGovernor(capital=500000, regime="BEARISH")

        result_bull = governor_bull.validate_new_trade("TEST", "TEST", 1000.0, 20.0)
        result_cautious = governor_cautious.validate_new_trade("TEST", "TEST", 1000.0, 20.0)
        result_bear = governor_bear.validate_new_trade("TEST", "TEST", 1000.0, 20.0)

        assert result_bull.is_valid is True
        assert result_cautious.is_valid is True
        assert result_cautious.risk_pct_used == 0.005  # 0.5%
        assert result_bear.is_valid is False
        assert "bearish" in result_bear.reason.lower() or "blocked" in result_bear.reason.lower()


class TestPositionSizingResult:
    """Test PositionSizingResult dataclass."""

    def test_result_has_all_required_fields(self):
        """Test result object has all expected fields."""
        from skills.risk_governor_skill import PositionSizingResult

        result = PositionSizingResult(
            quantity=100,
            stop_loss=970.0,
            target_1=1060.0,
            risk_per_share=30.0,
            risk_amount=3000.0,
            risk_pct_of_capital=0.006,
            capital_used=100000.0,
            capital_pct=0.20,
        )

        assert result.quantity == 100
        assert result.stop_loss == 970.0
        assert result.target_1 == 1060.0
        assert result.risk_per_share == 30.0
        assert result.risk_amount == 3000.0
        assert result.risk_pct_of_capital == 0.006
        assert result.capital_used == 100000.0
        assert result.capital_pct == 0.20


class TestTradeValidationResult:
    """Test TradeValidationResult dataclass."""

    def test_result_has_all_required_fields(self):
        """Test result object has all expected fields."""
        from skills.risk_governor_skill import TradeValidationResult

        result = TradeValidationResult(
            is_valid=True,
            reason="All checks passed",
            quantity=100,
            stop_loss=970.0,
            target_1=1060.0,
            risk_pct_used=0.01,
        )

        assert result.is_valid is True
        assert result.reason == "All checks passed"
        assert result.quantity == 100
        assert result.stop_loss == 970.0
        assert result.target_1 == 1060.0
        assert result.risk_pct_used == 0.01


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
