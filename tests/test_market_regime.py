"""
Comprehensive Pytest Unit Tests for Market Regime Skill
Tests Nifty 50, Sector Rotation & India VIX Filter logic
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any

# Import the skill (will fail initially - RED phase)
from skills.market_regime_skill import (
    calculate_nifty_trend,
    calculate_sector_strength,
    check_vix_level,
    determine_market_regime,
    get_regime_parameters,
    MarketRegimeSkill,
    MarketRegime,
    RegimeParameters,
    SectorData,
)


class TestNiftyTrend:
    """Test Nifty 50 trend calculation (20 EMA vs 50 EMA)."""

    def test_nifty_bullish_trend(self):
        """Test Nifty close > 20 EMA > 50 EMA (bullish alignment)."""
        # Create Nifty data in strong uptrend
        np.random.seed(42)
        n = 100
        trend = np.linspace(17000, 19000, n)
        noise = np.random.randn(n) * 50
        nifty_close = pd.Series(trend + noise)

        trend_state = calculate_nifty_trend(nifty_close, 20, 50)
        assert trend_state == "BULLISH"

    def test_nifty_bearish_trend(self):
        """Test Nifty close < 50 EMA (bearish)."""
        np.random.seed(42)
        n = 100
        trend = np.linspace(19000, 17000, n)
        noise = np.random.randn(n) * 50
        nifty_close = pd.Series(trend + noise)

        trend_state = calculate_nifty_trend(nifty_close, 20, 50)
        assert trend_state == "BEARISH"

    def test_nifty_sideways_trend(self):
        """Test Nifty between 20 EMA and 50 EMA (sideways/cautious)."""
        # Create data where price is between EMAs
        np.random.seed(42)
        n = 100
        # Price oscillates around 18000
        base = 18000 + np.sin(np.linspace(0, 4*np.pi, n)) * 200
        noise = np.random.randn(n) * 30
        nifty_close = pd.Series(base + noise)

        trend_state = calculate_nifty_trend(nifty_close, 20, 50)
        assert trend_state in ["SIDEWAYS", "CAUTIOUS"]

    def test_nifty_insufficient_data(self):
        """Test with insufficient data for 50 EMA."""
        nifty_close = pd.Series([18000] * 30)  # Only 30 points
        trend_state = calculate_nifty_trend(nifty_close, 20, 50)
        assert trend_state == "UNKNOWN"


class TestVIXLevel:
    """Test India VIX level classification."""

    def test_vix_low_bullish(self):
        """Test VIX < 16 -> bullish favorable."""
        result = check_vix_level(14)
        assert result == "LOW"

    def test_vix_moderate_cautious(self):
        """Test VIX 16-20 -> cautious."""
        assert check_vix_level(16) == "MODERATE"
        assert check_vix_level(18) == "MODERATE"
        assert check_vix_level(20) == "MODERATE"

    def test_vix_high_bearish(self):
        """Test VIX > 20 -> bearish unfavorable."""
        assert check_vix_level(21) == "HIGH"
        assert check_vix_level(25) == "HIGH"
        assert check_vix_level(30) == "HIGH"


class TestSectorRotation:
    """Test sector rotation and strength analysis."""

    def test_sector_strength_calculation(self):
        """Test sector strength based on performance vs Nifty."""
        sector_data = {
            "NIFTY IT": {"close": 35000, "change_pct": 2.5},
            "NIFTY PHARMA": {"close": 15000, "change_pct": 1.0},
            "NIFTY AUTO": {"close": 12000, "change_pct": -0.5},
            "NIFTY BANK": {"close": 45000, "change_pct": 3.0},
        }
        nifty_change = 1.5

        strengths = calculate_sector_strength(sector_data, nifty_change)

        # IT: 2.5 - 1.5 = +1.0 (outperforming)
        # BANK: 3.0 - 1.5 = +1.5 (strongest)
        # PHARMA: 1.0 - 1.5 = -0.5 (underperforming)
        # AUTO: -0.5 - 1.5 = -2.0 (weakest)
        assert strengths["NIFTY BANK"] > strengths["NIFTY IT"]
        assert strengths["NIFTY IT"] > strengths["NIFTY PHARMA"]
        assert strengths["NIFTY PHARMA"] > strengths["NIFTY AUTO"]

    def test_top_sectors_selection(self):
        """Test selecting top N strongest sectors."""
        sector_data = {
            "NIFTY IT": {"close": 35000, "change_pct": 2.5},
            "NIFTY PHARMA": {"close": 15000, "change_pct": 1.0},
            "NIFTY AUTO": {"close": 12000, "change_pct": -0.5},
            "NIFTY BANK": {"close": 45000, "change_pct": 3.0},
            "NIFTY FMCG": {"close": 50000, "change_pct": 0.5},
        }
        nifty_change = 1.5

        top_2 = calculate_sector_strength(sector_data, nifty_change, top_n=2)

        # Should return top 2: BANK (+1.5), IT (+1.0)
        assert len(top_2) == 2
        assert "NIFTY BANK" in top_2
        assert "NIFTY IT" in top_2


class TestMarketRegimeDetermination:
    """Test complete market regime determination logic."""

    def test_bullish_regime_full_alignment(self):
        """Test BULLISH: Nifty > 20EMA > 50EMA AND VIX < 16."""
        nifty_close = 18500
        nifty_ema20 = 18300
        nifty_ema50 = 18000
        vix = 14
        sector_data = {"NIFTY IT": {"change_pct": 2.0}, "NIFTY BANK": {"change_pct": 2.5}}
        nifty_change = 1.5

        regime = determine_market_regime(
            nifty_close, nifty_ema20, nifty_ema50, vix, sector_data, nifty_change
        )

        assert regime.regime == MarketRegime.BULLISH
        assert regime.max_risk_pct == 0.01  # 1%
        assert regime.max_trades == 5
        assert regime.new_entries_allowed is True

    def test_cautious_regime_nifty_between_emas(self):
        """Test CAUTIOUS: Nifty between 20EMA and 50EMA."""
        nifty_close = 18100  # Between 20EMA (18300) and 50EMA (17900)
        nifty_ema20 = 18300
        nifty_ema50 = 17900
        vix = 14
        sector_data = {"NIFTY IT": {"change_pct": 1.0}}
        nifty_change = 0.5

        regime = determine_market_regime(
            nifty_close, nifty_ema20, nifty_ema50, vix, sector_data, nifty_change
        )

        assert regime.regime == MarketRegime.CAUTIOUS
        assert regime.max_risk_pct == 0.005  # 0.5%
        assert regime.max_trades == 3
        assert regime.new_entries_allowed is True
        assert len(regime.allowed_sectors) <= 2  # Only top 2 sectors

    def test_cautious_regime_vix_elevated(self):
        """Test CAUTIOUS: VIX 16-20 with bullish Nifty."""
        nifty_close = 18500
        nifty_ema20 = 18300
        nifty_ema50 = 18000
        vix = 18  # Elevated
        sector_data = {"NIFTY IT": {"change_pct": 2.0}}
        nifty_change = 1.5

        regime = determine_market_regime(
            nifty_close, nifty_ema20, nifty_ema50, vix, sector_data, nifty_change
        )

        assert regime.regime == MarketRegime.CAUTIOUS
        assert regime.max_risk_pct == 0.005
        assert regime.max_trades == 3

    def test_bearish_regime_nifty_below_50ema(self):
        """Test BEARISH: Nifty < 50 EMA."""
        nifty_close = 17500
        nifty_ema20 = 17800
        nifty_ema50 = 18000
        vix = 14
        sector_data = {"NIFTY IT": {"change_pct": -1.0}}
        nifty_change = -1.0

        regime = determine_market_regime(
            nifty_close, nifty_ema20, nifty_ema50, vix, sector_data, nifty_change
        )

        assert regime.regime == MarketRegime.BEARISH
        assert regime.max_risk_pct == 0.0  # No new risk
        assert regime.max_trades == 0
        assert regime.new_entries_allowed is False
        assert regime.reason is not None

    def test_bearish_regime_vix_high(self):
        """Test BEARISH: VIX > 20 overrides bullish Nifty."""
        nifty_close = 18500
        nifty_ema20 = 18300
        nifty_ema50 = 18000
        vix = 22  # High VIX
        sector_data = {"NIFTY IT": {"change_pct": 2.0}}
        nifty_change = 1.5

        regime = determine_market_regime(
            nifty_close, nifty_ema20, nifty_ema50, vix, sector_data, nifty_change
        )

        assert regime.regime == MarketRegime.BEARISH
        assert regime.new_entries_allowed is False


class TestRegimeParameters:
    """Test regime parameter retrieval."""

    def test_bullish_parameters(self):
        """Test bullish regime parameters."""
        params = get_regime_parameters(MarketRegime.BULLISH)
        assert params.max_risk_pct == 0.01
        assert params.max_trades == 5
        assert params.new_entries_allowed is True
        assert params.allowed_sectors is None  # All sectors allowed

    def test_cautious_parameters(self):
        """Test cautious regime parameters."""
        params = get_regime_parameters(MarketRegime.CAUTIOUS, allowed_sectors=["IT", "BANK"])
        assert params.max_risk_pct == 0.005
        assert params.max_trades == 3
        assert params.new_entries_allowed is True
        assert params.allowed_sectors == ["IT", "BANK"]

    def test_bearish_parameters(self):
        """Test bearish regime parameters."""
        params = get_regime_parameters(MarketRegime.BEARISH)
        assert params.max_risk_pct == 0.0
        assert params.max_trades == 0
        assert params.new_entries_allowed is False


class TestMarketRegimeSkillIntegration:
    """Integration tests for MarketRegimeSkill class."""

    def test_skill_analyzes_full_market(self):
        """Test skill runs complete market analysis."""
        skill = MarketRegimeSkill()

        # Mock market data
        market_data = {
            "nifty": {
                "close": 18500,
                "ema_20": 18300,
                "ema_50": 18000,
            },
            "vix": 14,
            "sectors": {
                "NIFTY IT": {"close": 35000, "change_pct": 2.5},
                "NIFTY BANK": {"close": 45000, "change_pct": 3.0},
                "NIFTY PHARMA": {"close": 15000, "change_pct": 1.0},
                "NIFTY AUTO": {"close": 12000, "change_pct": -0.5},
            },
            "nifty_change_pct": 1.5,
        }

        result = skill.analyze(market_data)

        assert result.regime == MarketRegime.BULLISH
        assert result.max_risk_pct == 0.01
        assert result.max_trades == 5
        assert result.new_entries_allowed is True
        assert len(result.top_sectors) >= 2

    def test_skill_bearish_blocks_entries(self):
        """Test skill blocks new entries in bearish regime."""
        skill = MarketRegimeSkill()

        market_data = {
            "nifty": {
                "close": 17000,
                "ema_20": 17500,
                "ema_50": 18000,
            },
            "vix": 22,
            "sectors": {
                "NIFTY IT": {"close": 30000, "change_pct": -2.0},
            },
            "nifty_change_pct": -2.0,
        }

        result = skill.analyze(market_data)

        assert result.regime == MarketRegime.BEARISH
        assert result.new_entries_allowed is False
        assert result.max_trades == 0

    def test_skill_cautious_limits_sectors(self):
        """Test skill limits to top 2 sectors in cautious regime."""
        skill = MarketRegimeSkill()

        market_data = {
            "nifty": {
                "close": 18100,
                "ema_20": 18300,
                "ema_50": 17900,
            },
            "vix": 14,
            "sectors": {
                "NIFTY IT": {"close": 35000, "change_pct": 2.5},
                "NIFTY BANK": {"close": 45000, "change_pct": 3.0},
                "NIFTY PHARMA": {"close": 15000, "change_pct": 1.0},
                "NIFTY AUTO": {"close": 12000, "change_pct": -0.5},
                "NIFTY FMCG": {"close": 50000, "change_pct": 0.5},
            },
            "nifty_change_pct": 0.5,
        }

        result = skill.analyze(market_data)

        assert result.regime == MarketRegime.CAUTIOUS
        assert len(result.allowed_sectors) <= 2
        assert "NIFTY BANK" in result.allowed_sectors
        assert "NIFTY IT" in result.allowed_sectors


class TestMarketRegimeEnum:
    """Test MarketRegime enum values."""

    def test_enum_values(self):
        """Test enum has correct values."""
        assert MarketRegime.BULLISH.value == "BULLISH"
        assert MarketRegime.CAUTIOUS.value == "CAUTIOUS"
        assert MarketRegime.BEARISH.value == "BEARISH"
        assert MarketRegime.UNKNOWN.value == "UNKNOWN"


class TestRegimeParametersDataclass:
    """Test RegimeParameters dataclass."""

    def test_dataclass_fields(self):
        """Test all required fields present."""
        from skills.market_regime_skill import RegimeParameters

        params = RegimeParameters(
            regime=MarketRegime.BULLISH,
            max_risk_pct=0.01,
            max_trades=5,
            new_entries_allowed=True,
            allowed_sectors=None,
            reason="Bullish alignment",
            top_sectors=["IT", "BANK"],
        )

        assert params.regime == MarketRegime.BULLISH
        assert params.max_risk_pct == 0.01
        assert params.max_trades == 5
        assert params.new_entries_allowed is True
        assert params.allowed_sectors is None
        assert params.reason == "Bullish alignment"
        assert params.top_sectors == ["IT", "BANK"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
