"""Strategy interface."""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Protocol
import pandas as pd


@dataclass
class Signal:
    symbol: str
    sector: str
    setup_name: str
    entry_price: float
    initial_sl: float
    target_1: float
    atr: float
    rsi: float
    volume_ratio: float
    closing_range: float
    regime: str
    confidence: int
    reasons: list = field(default_factory=list)
    feature_snapshot: dict = field(default_factory=dict)
    strategy_version: str = "1.0.0"
    config_version: str = "1.0.0"
    side: str = "long"  # long | short


@dataclass
class MarketContext:
    symbol: str
    sector: str
    ohlcv: Dict[str, pd.Series]
    nifty: Dict[str, Any]
    vix: float
    regime: str
    weekly_close: Optional[pd.Series] = None


class Strategy(Protocol):
    name: str
    version: str

    def evaluate(self, context: MarketContext) -> Optional[Signal]:
        ...
