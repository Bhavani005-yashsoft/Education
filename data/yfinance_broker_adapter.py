"""yfinance fallback broker adapter (historical only, no orders)."""

import logging
from typing import Any, Dict
import pandas as pd

logger = logging.getLogger(__name__)


class YFinanceBrokerAdapter:
    name = "yfinance"

    def __init__(self):
        from data.providers.yfinance_provider import YFinanceProvider
        self.provider = YFinanceProvider()

    def get_ltp(self, symbol: str) -> float:
        try:
            return float(self.provider.get_ltp(symbol))
        except Exception:
            return 0.0

    def get_historical(self, symbol, interval="1d", frm=None, to=None):
        try:
            return self.provider.get_ohlcv(symbol, period="1y", interval=interval)
        except Exception:
            return pd.DataFrame()

    def get_positions(self):
        return []

    def get_holdings(self):
        return []

    def get_funds(self):
        return {}

    def place_order(self, symbol, side, qty, order_type="MKT", price=None, product="CNC"):
        return {"status": "not_supported", "message": "yfinance adapter cannot place orders"}
