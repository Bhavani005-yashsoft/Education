"""NSE provider fallback (best-effort)."""

from data.providers.base import DataProvider
from data.providers.yfinance_provider import YFinanceProvider


class NSEProvider(DataProvider):
    def __init__(self):
        self._yf = YFinanceProvider()

    def get_ohlcv(self, symbol, period="1y", interval="1d"):
        return self._yf.get_ohlcv(symbol, period=period, interval=interval)

    def get_index(self, name):
        return self._yf.get_index(name)

    def get_vix(self):
        return self._yf.get_vix()

    def get_index_ohlcv(self, symbol, period="1y", interval="1d"):
        return self._yf.get_index_ohlcv(symbol, period=period, interval=interval)
