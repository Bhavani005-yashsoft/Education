"""
Scanner Skill - Multi-Timeframe Technical & Price Action Engine
Filters 500+ NSE stocks down to 3-5 high-probability institutional setups.
"""

from dataclasses import dataclass
from typing import Dict, List, Any, Optional, Tuple
import pandas as pd
import numpy as np
import pandas_ta_classic as ta


@dataclass
class ScanResult:
    """Result of scanning a single symbol."""
    symbol: str
    sector: str
    is_candidate: bool
    confidence: int  # 1-10
    reason: str
    entry_price: float = 0.0
    stop_loss: float = 0.0
    target_1: float = 0.0
    atr: float = 0.0
    rsi: float = 0.0
    volume_ratio: float = 0.0
    closing_range: float = 0.0


@dataclass
class ScanConfig:
    """Configuration for scanner."""
    ema_short: int = 20
    ema_medium: int = 50
    ema_long: int = 200
    ema_trailing: int = 10
    atr_period: int = 14
    rsi_period: int = 14
    volume_lookback: int = 20
    consolidation_lookback: int = 20
    min_avg_turnover_crore: float = 10.0
    volume_surge_multiplier: float = 2.0
    min_closing_range: float = 0.70
    rsi_min: float = 55.0
    rsi_max: float = 75.0


def calculate_ema(series: pd.Series, period: int) -> pd.Series:
    """Calculate Exponential Moving Average."""
    if len(series) < period:
        return pd.Series([np.nan] * len(series), index=series.index)
    return ta.ema(series, length=period)


def calculate_atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """Calculate Average True Range."""
    if len(high) < period:
        return pd.Series([np.nan] * len(high), index=high.index)
    return ta.atr(high, low, close, length=period)


def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Calculate Relative Strength Index."""
    return ta.rsi(series, length=period)


def calculate_volume_ratio(volumes: pd.Series, lookback: int = 20) -> pd.Series:
    """Calculate volume ratio (current vs lookback average)."""
    # Use shifted rolling mean to get average of PREVIOUS lookback periods
    avg_volume = volumes.rolling(window=lookback).mean().shift(1)
    return volumes / avg_volume


def calculate_closing_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    """Calculate closing range = (Close - Low) / (High - Low)."""
    return (close - low) / (high - low)


def check_weekly_trend(weekly_close: pd.Series, ema_period: int = 20) -> bool:
    """Check if weekly close > weekly EMA."""
    if len(weekly_close) < ema_period:
        return False
    ema = calculate_ema(weekly_close, ema_period)
    # Convert numpy bool to Python bool
    return bool(weekly_close.iloc[-1] > ema.iloc[-1])


def check_daily_trend_structure(daily_close: pd.Series, ema_medium: int = 50, ema_long: int = 200) -> bool:
    """Check if Daily Close > 50 EMA > 200 EMA (Stage 2 Uptrend)."""
    if len(daily_close) < ema_long:
        return False
    ema50 = calculate_ema(daily_close, ema_medium)
    ema200 = calculate_ema(daily_close, ema_long)
    current_close = daily_close.iloc[-1]
    # Convert numpy bool to Python bool
    return bool(current_close > ema50.iloc[-1] > ema200.iloc[-1])


def check_breakout_volume(
    prices: pd.Series,
    lookback: int = 20,
    volume_multiplier: float = 2.0,
    volumes: Optional[pd.Series] = None,
) -> bool:
    """Check if price breaks above consolidation high with volume surge."""
    if len(prices) < lookback + 1:
        return False

    # Consolidation high (excluding current day)
    consolidation_high = prices.iloc[-(lookback+1):-1].max()
    current_price = prices.iloc[-1]

    # Price breakout
    price_breakout = bool(current_price > consolidation_high)

    # Volume confirmation
    volume_surge = False
    if volumes is not None and len(volumes) >= lookback + 1:
        avg_volume = volumes.iloc[-(lookback+1):-1].mean()
        current_volume = volumes.iloc[-1]
        volume_surge = bool(current_volume >= (volume_multiplier * avg_volume))
    elif volumes is None:
        # If no volume data provided, just check price breakout
        volume_surge = True

    return bool(price_breakout and volume_surge)


def check_closing_range_filter(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    min_range: float = 0.70,
) -> list:
    """Check closing range filter for each day (reject upper-wick fakeouts)."""
    closing_range = calculate_closing_range(high, low, close)
    return [bool(x) for x in (closing_range >= min_range)]


def check_rsi_momentum(rsi: pd.Series, rsi_min: float = 55.0, rsi_max: float = 75.0) -> list:
    """Check RSI momentum guardrail (55 <= RSI <= 75)."""
    return [bool(x) for x in ((rsi >= rsi_min) & (rsi <= rsi_max))]


def check_liquidity(
    prices: pd.Series,
    volumes: pd.Series,
    lookback: int = 20,
    min_turnover_crore: float = 10.0,
    is_asm: bool = False,
    is_gsm: bool = False,
) -> bool:
    """Check liquidity & surveillance filters."""
    # Exclude ASM/GSM
    if is_asm or is_gsm:
        return False

    if len(prices) < lookback or len(volumes) < lookback:
        return False

    # Average daily turnover in Crores
    avg_turnover = (prices.iloc[-lookback:] * volumes.iloc[-lookback:]).mean() / 1e7
    return bool(avg_turnover > min_turnover_crore)


def check_market_regime(
    nifty_close: float,
    nifty_ema20: float,
    nifty_ema50: float,
    vix: float,
) -> str:
    """
    Determine market regime:
    - BULLISH: Nifty > 20 EMA > 50 EMA AND VIX < 16
    - CAUTIOUS: Nifty between EMAs OR VIX 16-20
    - BEARISH: Nifty < 50 EMA OR VIX > 20
    """
    # Bearish conditions (veto)
    if nifty_close < nifty_ema50 or vix > 20:
        return "BEARISH"

    # Bullish conditions
    if nifty_close > nifty_ema20 > nifty_ema50 and vix < 16:
        return "BULLISH"

    # Otherwise cautious
    return "CAUTIOUS"


class Scanner:
    """
    Multi-Timeframe Technical & Price Action Scanner.
    Filters stocks based on institutional-grade criteria.
    """

    def __init__(self, config: Optional[ScanConfig] = None, regime: str = "BULLISH"):
        self.config = config or ScanConfig()
        self.regime = regime

    def scan_symbol(
        self,
        symbol: str,
        sector: str,
        daily_ohlcv: Dict[str, pd.Series],
        weekly_ohlcv: Optional[Dict[str, pd.Series]] = None,
        nifty_data: Optional[Dict[str, float]] = None,
    ) -> ScanResult:
        """
        Scan a single symbol for swing trade setup.

        Args:
            symbol: Stock symbol
            sector: Stock sector
            daily_ohlcv: Dict with 'open', 'high', 'low', 'close', 'volume' Series
            weekly_ohlcv: Optional weekly OHLCV data
            nifty_data: Optional dict with nifty close, ema20, ema50, vix

        Returns:
            ScanResult with candidate status and details
        """
        # Extract daily data
        daily_open = daily_ohlcv['open']
        daily_high = daily_ohlcv['high']
        daily_low = daily_ohlcv['low']
        daily_close = daily_ohlcv['close']
        daily_volume = daily_ohlcv['volume']

        # Need sufficient data
        min_required = max(self.config.ema_long, self.config.consolidation_lookback) + 5
        if len(daily_close) < min_required:
            return ScanResult(
                symbol=symbol,
                sector=sector,
                is_candidate=False,
                confidence=0,
                reason=f"Insufficient data: {len(daily_close)} days < {min_required}",
            )

        # 1. Check market regime (if nifty data provided)
        if nifty_data:
            regime = check_market_regime(
                nifty_data.get('close', 0),
                nifty_data.get('ema20', 0),
                nifty_data.get('ema50', 0),
                nifty_data.get('vix', 20),
            )
            if regime == "BEARISH":
                return ScanResult(
                    symbol=symbol,
                    sector=sector,
                    is_candidate=False,
                    confidence=0,
                    reason="Bearish market regime - new entries blocked",
                )
            elif regime == "CAUTIOUS":
                # In cautious regime, be more selective
                pass  # Continue but with stricter checks

        # 2. Liquidity filter
        if not check_liquidity(
            daily_close,
            daily_volume,
            self.config.volume_lookback,
            self.config.min_avg_turnover_crore,
        ):
            return ScanResult(
                symbol=symbol,
                sector=sector,
                is_candidate=False,
                confidence=0,
                reason="Insufficient liquidity (avg turnover < ₹10 Cr)",
            )

        # 3. Higher timeframe alignment (weekly)
        if weekly_ohlcv and 'close' in weekly_ohlcv:
            if not check_weekly_trend(weekly_ohlcv['close'], self.config.ema_short):
                return ScanResult(
                    symbol=symbol,
                    sector=sector,
                    is_candidate=False,
                    confidence=0,
                    reason="Weekly trend not bullish (close < 20 EMA)",
                )

        # 4. Daily trend structure (Stage 2 uptrend)
        if not check_daily_trend_structure(
            daily_close,
            self.config.ema_medium,
            self.config.ema_long,
        ):
            return ScanResult(
                symbol=symbol,
                sector=sector,
                is_candidate=False,
                confidence=0,
                reason="Daily trend not in Stage 2 uptrend (Close < 50 EMA < 200 EMA)",
            )

        # 5. Calculate indicators
        atr_series = calculate_atr(daily_high, daily_low, daily_close, self.config.atr_period)
        rsi_series = calculate_rsi(daily_close, self.config.rsi_period)
        volume_ratio_series = calculate_volume_ratio(daily_volume, self.config.volume_lookback)
        closing_range_series = calculate_closing_range(daily_high, daily_low, daily_close)

        current_atr = atr_series.iloc[-1]
        current_rsi = rsi_series.iloc[-1]
        current_volume_ratio = volume_ratio_series.iloc[-1]
        current_closing_range = closing_range_series.iloc[-1]

        # 6. RSI momentum guardrail
        if not (self.config.rsi_min <= current_rsi <= self.config.rsi_max):
            return ScanResult(
                symbol=symbol,
                sector=sector,
                is_candidate=False,
                confidence=0,
                reason=f"RSI {current_rsi:.1f} outside momentum range [{self.config.rsi_min}-{self.config.rsi_max}]",
                atr=current_atr,
                rsi=current_rsi,
                volume_ratio=current_volume_ratio,
                closing_range=current_closing_range,
            )

        # 7. Breakout & volume confirmation
        if not check_breakout_volume(
            daily_close,
            self.config.consolidation_lookback,
            self.config.volume_surge_multiplier,
            daily_volume,
        ):
            return ScanResult(
                symbol=symbol,
                sector=sector,
                is_candidate=False,
                confidence=0,
                reason="No valid breakout with volume surge",
                atr=current_atr,
                rsi=current_rsi,
                volume_ratio=current_volume_ratio,
                closing_range=current_closing_range,
            )

        # 8. Closing range filter (reject upper-wick fakeouts)
        if current_closing_range < self.config.min_closing_range:
            return ScanResult(
                symbol=symbol,
                sector=sector,
                is_candidate=False,
                confidence=0,
                reason=f"Upper-wick fakeout: closing range {current_closing_range:.2f} < {self.config.min_closing_range}",
                atr=current_atr,
                rsi=current_rsi,
                volume_ratio=current_volume_ratio,
                closing_range=current_closing_range,
            )

        # All filters passed - calculate entry levels
        entry_price = daily_close.iloc[-1]
        stop_loss = entry_price - (1.5 * current_atr)
        target_1 = entry_price + (2.0 * (entry_price - stop_loss))

        # Confidence scoring (1-10)
        confidence = 5
        if current_volume_ratio >= 3.0:
            confidence += 1
        if current_closing_range >= 0.85:
            confidence += 1
        if current_rsi >= 65:
            confidence += 1
        if weekly_ohlcv and check_weekly_trend(weekly_ohlcv['close'], self.config.ema_short):
            confidence += 1
        confidence = min(confidence, 10)

        return ScanResult(
            symbol=symbol,
            sector=sector,
            is_candidate=True,
            confidence=confidence,
            reason="Valid breakout setup with strong volume and clean close",
            entry_price=entry_price,
            stop_loss=stop_loss,
            target_1=target_1,
            atr=current_atr,
            rsi=current_rsi,
            volume_ratio=current_volume_ratio,
            closing_range=current_closing_range,
        )

    def scan_universe(
        self,
        universe: List[Tuple[str, str]],
        daily_data: Dict[str, Dict[str, pd.Series]],
        weekly_data: Optional[Dict[str, Dict[str, pd.Series]]] = None,
        nifty_data: Optional[Dict[str, float]] = None,
    ) -> List[ScanResult]:
        """
        Scan entire universe of symbols.

        Args:
            universe: List of (symbol, sector) tuples
            daily_data: Dict mapping symbol -> daily OHLCV dict
            weekly_data: Optional dict mapping symbol -> weekly OHLCV dict
            nifty_data: Optional Nifty data for regime check

        Returns:
            List of ScanResults sorted by confidence (descending)
        """
        results = []
        for symbol, sector in universe:
            if symbol not in daily_data:
                continue
            weekly_ohlcv = weekly_data.get(symbol) if weekly_data else None
            result = self.scan_symbol(symbol, sector, daily_data[symbol], weekly_ohlcv, nifty_data)
            results.append(result)

        # Sort by confidence descending, only return candidates
        candidates = [r for r in results if r.is_candidate]
        candidates.sort(key=lambda x: x.confidence, reverse=True)
        return candidates
