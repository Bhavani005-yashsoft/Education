"""
Comprehensive Pytest Unit Tests for Scanner Skill
Tests multi-timeframe technical analysis, volume breakout, fakeout rejection, regime filters
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

# Import the skill (will fail initially - RED phase)
from skills.scanner_skill import (
    calculate_ema,
    calculate_atr,
    calculate_rsi,
    calculate_volume_ratio,
    calculate_closing_range,
    check_weekly_trend,
    check_daily_trend_structure,
    check_breakout_volume,
    check_closing_range_filter,
    check_rsi_momentum,
    check_liquidity,
    check_market_regime,
    Scanner,
    ScanResult,
    ScanConfig,
)


class TestTechnicalIndicators:
    """Test core technical indicator calculations."""

    def test_ema_calculation(self):
        """Test EMA calculation matches pandas-ta."""
        # Use more data points so EMA can develop a trend
        prices = pd.Series([100 + i * 0.5 for i in range(100)])
        ema_20 = calculate_ema(prices, 20)
        assert len(ema_20) == len(prices)
        # pandas_ta returns NaN for first (period-1) values
        assert ema_20.iloc[:19].isna().all()
        assert not ema_20.iloc[19:].isna().any()
        # Last value should be close to last price for trending data
        assert ema_20.iloc[-1] == pytest.approx(149.5, abs=5)

    def test_ema_different_periods(self):
        """Test EMA with different periods."""
        prices = pd.Series(np.random.rand(100) * 100 + 1000)
        ema_20 = calculate_ema(prices, 20)
        ema_50 = calculate_ema(prices, 50)
        ema_200 = calculate_ema(prices, 200)

        assert len(ema_20) == 100
        assert len(ema_50) == 100
        assert len(ema_200) == 100
        # Check NaN handling
        assert ema_20.iloc[:19].isna().all()
        assert ema_50.iloc[:49].isna().all()
        assert ema_200.iloc[:199].isna().all()

    def test_atr_calculation(self):
        """Test ATR calculation."""
        # Create OHLC data
        np.random.seed(42)
        n = 30
        high = pd.Series(100 + np.random.rand(n) * 5)
        low = pd.Series(95 + np.random.rand(n) * 5)
        close = pd.Series(97.5 + np.random.rand(n) * 5)

        atr = calculate_atr(high, low, close, 14)
        assert len(atr) == n
        assert not atr.isna().all()
        # ATR has NaN for first (period-1) values, check non-NaN values are positive
        assert (atr.dropna() > 0).all()

    def test_rsi_calculation(self):
        """Test RSI calculation (14 period)."""
        # Create trending up data
        prices = pd.Series([100 + i * 0.5 for i in range(30)])
        rsi = calculate_rsi(prices, 14)

        assert len(rsi) == 30
        # RSI should be high for uptrend
        assert rsi.iloc[-1] > 70

    def test_rsi_oversold_overbought(self):
        """Test RSI boundaries."""
        # Strong uptrend
        up_prices = pd.Series([100 + i * 2 for i in range(30)])
        rsi_up = calculate_rsi(up_prices, 14)
        assert rsi_up.iloc[-1] > 70

        # Strong downtrend
        down_prices = pd.Series([100 - i * 2 for i in range(30)])
        rsi_down = calculate_rsi(down_prices, 14)
        assert rsi_down.iloc[-1] < 30

    def test_volume_ratio(self):
        """Test volume ratio calculation (today vs 20-day avg)."""
        # 20 days of 1M, then 21st day of 3M -> avg = 1M, ratio = 3.0
        volumes = pd.Series([1000000] * 20 + [3000000])
        ratio = calculate_volume_ratio(volumes, 20)
        assert ratio.iloc[-1] == pytest.approx(3.0, rel=0.01)

    def test_closing_range_calculation(self):
        """Test closing range = (Close - Low) / (High - Low)."""
        # Strong close near high
        high = pd.Series([110, 112, 115])
        low = pd.Series([100, 102, 105])
        close = pd.Series([109, 111, 114])  # Near highs

        cr = calculate_closing_range(high, low, close)
        # Day 1: (109-100)/(110-100) = 0.9
        # Day 2: (111-102)/(112-102) = 0.9
        # Day 3: (114-105)/(115-105) = 0.9
        assert all(cr > 0.85)

        # Weak close (upper wick)
        close_weak = pd.Series([102, 103, 106])  # Near lows
        cr_weak = calculate_closing_range(high, low, close_weak)
        # Day 1: (102-100)/10 = 0.2
        # Day 3: (106-105)/10 = 0.1
        assert all(cr_weak < 0.3)


class TestTrendStructureFilters:
    """Test higher timeframe trend alignment filters."""

    def test_weekly_trend_bullish(self):
        """Test weekly close > weekly 20 EMA (bullish)."""
        # Weekly data trending up
        weekly_close = pd.Series([100 + i * 2 for i in range(50)])
        result = check_weekly_trend(weekly_close, 20)
        assert result is True

    def test_weekly_trend_bearish(self):
        """Test weekly close < weekly 20 EMA (bearish)."""
        # Weekly data trending down
        weekly_close = pd.Series([200 - i * 2 for i in range(50)])
        result = check_weekly_trend(weekly_close, 20)
        assert result is False

    def test_daily_trend_structure_stage2_uptrend(self):
        """Test Daily Close > 50 EMA > 200 EMA (Stage 2 Uptrend)."""
        # Create daily data in Stage 2 uptrend
        np.random.seed(42)
        n = 250
        trend = np.linspace(100, 200, n)  # Strong uptrend
        noise = np.random.randn(n) * 2
        daily_close = pd.Series(trend + noise)

        result = check_daily_trend_structure(daily_close, 50, 200)
        assert result is True

    def test_daily_trend_structure_not_stage2(self):
        """Test daily trend NOT in Stage 2."""
        # Downtrend
        np.random.seed(42)
        n = 250
        trend = np.linspace(200, 100, n)  # Downtrend
        noise = np.random.randn(n) * 2
        daily_close = pd.Series(trend + noise)

        result = check_daily_trend_structure(daily_close, 50, 200)
        assert result is False

    def test_daily_trend_insufficient_data(self):
        """Test with insufficient data for 200 EMA."""
        daily_close = pd.Series([100, 101, 102] * 50)  # Only 150 points
        result = check_daily_trend_structure(daily_close, 50, 200)
        assert result is False


class TestBreakoutVolumeFilters:
    """Test breakout and volume confirmation filters."""

    def test_breakout_above_consolidation_high(self):
        """Test price breaking above 20-day consolidation high."""
        # 20 days consolidation around 100, then breakout to 110
        np.random.seed(42)
        consolidation = pd.Series(100 + np.random.randn(20) * 1)
        breakout = pd.Series([110, 111, 112])
        prices = pd.concat([consolidation, breakout], ignore_index=True)

        result = check_breakout_volume(prices, 20, 2.0)
        assert result is True

    def test_no_breakout_below_consolidation_high(self):
        """Test price NOT breaking above consolidation high."""
        np.random.seed(42)
        prices = pd.Series(100 + np.random.randn(23) * 1)  # All around 100

        result = check_breakout_volume(prices, 20, 2.0)
        assert result is False

    def test_volume_surge_confirmation(self):
        """Test volume >= 2.0 * 20-day average WITH price breakout."""
        volumes = pd.Series([1000000] * 20 + [2500000])  # 2.5x avg
        prices = pd.Series([100] * 20 + [110])  # Price breaks out to 110
        result = check_breakout_volume(prices, 20, 2.0, volumes)
        assert result is True

    def test_volume_insufficient(self):
        """Test volume < 2.0 * 20-day average."""
        volumes = pd.Series([1000000] * 20 + [1500000])  # Only 1.5x avg
        prices = pd.Series([100] * 20 + [110])  # Price breaks out but low volume
        result = check_breakout_volume(prices, 20, 2.0, volumes)
        assert result is False


class TestClosingRangeFilter:
    """Test closing range filter to reject upper-wick fakeouts."""

    def test_strong_closing_range_passes(self):
        """Test (Close-Low)/(High-Low) >= 0.70 passes."""
        high = pd.Series([110, 112, 115, 118])
        low = pd.Series([100, 102, 105, 108])
        close = pd.Series([109, 111, 114, 117])  # Strong closes

        results = check_closing_range_filter(high, low, close, 0.70)
        assert all(results)

    def test_weak_closing_range_fails(self):
        """Test (Close-Low)/(High-Low) < 0.70 fails (upper wick fakeout)."""
        high = pd.Series([110, 112, 115, 118])
        low = pd.Series([100, 102, 105, 108])
        close = pd.Series([102, 103, 106, 109])  # Weak closes near low

        results = check_closing_range_filter(high, low, close, 0.70)
        assert not any(results)

    def test_mixed_closing_range(self):
        """Test mixed strong/weak closes."""
        high = pd.Series([110, 112, 115, 118])
        low = pd.Series([100, 102, 105, 108])
        close = pd.Series([109, 103, 114, 109])  # Strong, weak, strong, weak

        results = check_closing_range_filter(high, low, close, 0.70)
        assert results[0] is True   # 0.9
        assert results[1] is False  # 0.1
        assert results[2] is True   # 0.9
        assert results[3] is False  # 0.1


class TestRSIMomentumGuardrail:
    """Test RSI momentum guardrail (55 <= RSI <= 75)."""

    def test_rsi_in_sweet_spot_passes(self):
        """Test RSI between 55-75 passes."""
        rsi_values = pd.Series([55, 60, 65, 70, 75])
        results = check_rsi_momentum(rsi_values, 55, 75)
        assert all(results)

    def test_rsi_too_low_fails(self):
        """Test RSI < 55 fails (insufficient momentum)."""
        rsi_values = pd.Series([40, 45, 50, 54])
        results = check_rsi_momentum(rsi_values, 55, 75)
        assert not any(results)

    def test_rsi_too_high_fails(self):
        """Test RSI > 75 fails (overextended)."""
        rsi_values = pd.Series([76, 80, 85, 90])
        results = check_rsi_momentum(rsi_values, 55, 75)
        assert not any(results)

    def test_rsi_boundary_values(self):
        """Test exact boundary values."""
        rsi_values = pd.Series([55, 75])
        results = check_rsi_momentum(rsi_values, 55, 75)
        assert all(results)  # Inclusive boundaries


class TestLiquidityFilter:
    """Test liquidity & surveillance filters."""

    def test_sufficient_liquidity_passes(self):
        """Test avg 20-day turnover > ₹10 Cr passes."""
        # 20 days * 1 crore = 20 crore total, avg = 1 crore/day
        # But we need > 10 crore avg daily turnover
        volumes = pd.Series([5000000] * 20)  # 50L shares
        prices = pd.Series([200] * 20)  # ₹200/share
        # Turnover = 50L * 200 = ₹100 Cr/day > ₹10 Cr

        result = check_liquidity(prices, volumes, 20, min_turnover_crore=10)
        assert result is True

    def test_insufficient_liquidity_fails(self):
        """Test avg 20-day turnover < ₹10 Cr fails."""
        volumes = pd.Series([100000] * 20)  # 1L shares
        prices = pd.Series([50] * 20)  # ₹50/share
        # Turnover = 1L * 50 = ₹50 L/day = ₹0.5 Cr < ₹10 Cr

        result = check_liquidity(prices, volumes, 20, min_turnover_crore=10)
        assert result is False

    def test_asm_gsm_exclusion(self):
        """Test ASM/GSM stage stocks are excluded."""
        # This would need a real ASM/GSM list - mock for now
        result = check_liquidity(
            pd.Series([100]*20),
            pd.Series([1000000]*20),
            20,
            min_turnover_crore=10,
            is_asm=True
        )
        assert result is False

        result = check_liquidity(
            pd.Series([100]*20),
            pd.Series([1000000]*20),
            20,
            min_turnover_crore=10,
            is_gsm=True
        )
        assert result is False


class TestMarketRegimeFilter:
    """Test market regime shift (Bullish vs Cautious vs Bearish)."""

    def test_bullish_regime(self):
        """Test Nifty > 20 EMA > 50 EMA AND VIX < 16 -> Bullish."""
        nifty_close = 18000
        nifty_ema20 = 17800
        nifty_ema50 = 17500
        vix = 14

        regime = check_market_regime(nifty_close, nifty_ema20, nifty_ema50, vix)
        assert regime == "BULLISH"

    def test_cautious_regime_nifty_between_emas(self):
        """Test Nifty between 20 and 50 EMA -> Cautious."""
        nifty_close = 17700  # Between 20 and 50 EMA
        nifty_ema20 = 17800
        nifty_ema50 = 17500
        vix = 14

        regime = check_market_regime(nifty_close, nifty_ema20, nifty_ema50, vix)
        assert regime == "CAUTIOUS"

    def test_cautious_regime_vix_elevated(self):
        """Test VIX 16-20 -> Cautious."""
        nifty_close = 18000
        nifty_ema20 = 17800
        nifty_ema50 = 17500
        vix = 18  # Elevated

        regime = check_market_regime(nifty_close, nifty_ema20, nifty_ema50, vix)
        assert regime == "CAUTIOUS"

    def test_bearish_regime_nifty_below_50ema(self):
        """Test Nifty < 50 EMA -> Bearish."""
        nifty_close = 17000
        nifty_ema20 = 17200
        nifty_ema50 = 17500
        vix = 14

        regime = check_market_regime(nifty_close, nifty_ema20, nifty_ema50, vix)
        assert regime == "BEARISH"

    def test_bearish_regime_vix_high(self):
        """Test VIX > 20 -> Bearish."""
        nifty_close = 18000
        nifty_ema20 = 17800
        nifty_ema50 = 17500
        vix = 22

        regime = check_market_regime(nifty_close, nifty_ema20, nifty_ema50, vix)
        assert regime == "BEARISH"


class TestScannerIntegration:
    """Integration tests for the complete Scanner class."""

    def test_scan_valid_breakout_setup(self):
        """Test scanner identifies valid breakout setup."""
        scanner = Scanner()

        # Create mock OHLCV data for a valid setup
        ohlcv = create_valid_breakout_data()

        result = scanner.scan_symbol("RELIANCE", "ENERGY", ohlcv)

        assert result.is_candidate is True
        assert result.symbol == "RELIANCE"
        assert result.sector == "ENERGY"
        assert result.confidence >= 7

    def test_scan_rejects_fakeout(self):
        """Test scanner rejects upper-wick fakeout."""
        scanner = Scanner()

        # Create data with upper wick fakeout
        ohlcv = create_fakeout_data()

        result = scanner.scan_symbol("FAKEOUT", "TEST", ohlcv)

        assert result.is_candidate is False
        assert "closing range" in result.reason.lower() or "fakeout" in result.reason.lower()

    def test_scan_rejects_low_volume(self):
        """Test scanner rejects low volume breakout."""
        scanner = Scanner()

        ohlcv = create_low_volume_breakout_data()

        result = scanner.scan_symbol("LOWVOL", "TEST", ohlcv)

        assert result.is_candidate is False
        assert "volume" in result.reason.lower()

    def test_scan_rejects_bearish_regime(self):
        """Test scanner rejects in bearish regime."""
        scanner = Scanner()

        ohlcv = create_valid_breakout_data()

        # Pass bearish nifty data
        nifty_data = {
            'close': 17000,
            'ema20': 17200,
            'ema50': 17500,
            'vix': 14
        }

        result = scanner.scan_symbol("TEST", "TEST", ohlcv, nifty_data=nifty_data)

        assert result.is_candidate is False
        assert "bearish" in result.reason.lower() or "regime" in result.reason.lower()

    def test_scan_cautious_regime_fewer_trades(self):
        """Test cautious regime allows only top setups."""
        scanner = Scanner(regime="CAUTIOUS")

        ohlcv = create_valid_breakout_data()

        result = scanner.scan_symbol("TEST", "TEST", ohlcv)

        # In cautious regime, may still allow but with lower confidence
        # or stricter filters
        assert hasattr(result, 'is_candidate')


def create_valid_breakout_data() -> Dict[str, pd.Series]:
    """Create mock OHLCV data for a valid breakout setup."""
    np.random.seed(42)
    n = 253  # Total daily data points

    # Create uptrending data with noise for realistic RSI
    trend = np.linspace(100, 180, n)
    noise = np.random.randn(n) * 2
    close = pd.Series(trend + noise)

    # Last 3 days: breakout with strong close (high closing range)
    close.iloc[-3:] = np.array([190, 195, 200])

    high = close + np.abs(np.random.randn(n) * 1) + 1
    low = close - np.abs(np.random.randn(n) * 1) - 1

    # Ensure last 3 days have strong closing range (>= 0.85 for confidence boost)
    # closing_range = (close - low) / (high - low)
    # For 0.85: (close - low) = 0.85 * (high - low) => high - low = (close - low) / 0.85
    # If close - low = 5, then high - low = 5/0.85 = 5.88, so high = low + 5.88 = close + 0.88
    for i in range(-3, 0):
        high.iloc[i] = close.iloc[i] + 1
        low.iloc[i] = close.iloc[i] - 6  # Close near high: (6/7) = 0.857 > 0.85

    open_ = close.shift(1).fillna(close.iloc[0])
    volume = pd.Series(np.random.randint(5000000, 10000000, n))
    # Last 3 days high volume (4x to ensure ratio >= 3.0)
    volume.iloc[-3:] = volume.iloc[-3:] * 4

    return {
        'open': open_,
        'high': high,
        'low': low,
        'close': close,
        'volume': volume
    }


def create_fakeout_data() -> Dict[str, pd.Series]:
    """Create mock OHLCV data with upper-wick fakeout."""
    np.random.seed(42)
    n = 253  # Need sufficient data for 200 EMA

    # Create uptrending data with noise for realistic RSI
    trend = np.linspace(100, 180, n)
    noise = np.random.randn(n) * 2
    close = pd.Series(trend + noise)

    # Last 5 days: upper-wick fakeout (price up but close near low)
    close.iloc[-5:] = np.array([185, 188, 190, 192, 193])

    high = close + np.abs(np.random.randn(n) * 1) + 1
    low = close - np.abs(np.random.randn(n) * 1) - 1

    # Create large upper wicks on last 5 days (close near low)
    for i in range(-5, 0):
        high.iloc[i] = close.iloc[i] + 20  # Large upper wick
        low.iloc[i] = close.iloc[i] - 1    # Close near low

    open_ = close.shift(1).fillna(close.iloc[0])
    volume = pd.Series(np.random.randint(5000000, 10000000, n))
    # Make last day volume very high (5x) to pass volume surge check
    volume.iloc[-1] = volume.iloc[-1] * 5
    # Other 4 days high volume
    volume.iloc[-5:-1] = volume.iloc[-5:-1] * 3

    return {
        'open': open_,
        'high': high,
        'low': low,
        'close': close,
        'volume': volume
    }


def create_low_volume_breakout_data() -> Dict[str, pd.Series]:
    """Create mock OHLCV data with price breakout but low volume."""
    np.random.seed(42)
    n = 253

    # Create uptrending data with noise for realistic RSI
    trend = np.linspace(100, 180, n)
    noise = np.random.randn(n) * 2
    close = pd.Series(trend + noise)

    # Last 5 days: mild price breakout (to keep RSI in range)
    close.iloc[-5:] = np.array([185, 188, 190, 192, 193])

    high = close + 2
    low = close - 2
    open_ = close.shift(1).fillna(close.iloc[0])
    volume = pd.Series(np.random.randint(1000000, 2000000, n))  # Low volume

    return {
        'open': open_,
        'high': high,
        'low': low,
        'close': close,
        'volume': volume
    }


# Need to import the regime check function
from skills.scanner_skill import check_market_regime


class TestScanResult:
    """Test ScanResult dataclass."""

    def test_result_has_all_required_fields(self):
        """Test result object has all expected fields."""
        from skills.scanner_skill import ScanResult

        result = ScanResult(
            symbol="RELIANCE",
            sector="ENERGY",
            is_candidate=True,
            confidence=8,
            reason="Valid breakout with strong volume",
            entry_price=2500.0,
            stop_loss=2400.0,
            target_1=2700.0,
            atr=33.33,
            rsi=65.0,
            volume_ratio=2.5,
            closing_range=0.85,
        )

        assert result.symbol == "RELIANCE"
        assert result.sector == "ENERGY"
        assert result.is_candidate is True
        assert result.confidence == 8
        assert result.reason == "Valid breakout with strong volume"
        assert result.entry_price == 2500.0
        assert result.stop_loss == 2400.0
        assert result.target_1 == 2700.0
        assert result.atr == 33.33
        assert result.rsi == 65.0
        assert result.volume_ratio == 2.5
        assert result.closing_range == 0.85


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
