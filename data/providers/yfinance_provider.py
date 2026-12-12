"""YFinance data provider."""

import time
from typing import Any, Dict
import pandas as pd
import yfinance as yf

from data.providers.base import DataProvider


class YFinanceProvider(DataProvider):
    def __init__(self, retries: int = 3, timeout: int = 30):
        self.retries = retries
        self.timeout = timeout

    def _retry(self, fn):
        last = None
        for i in range(self.retries):
            try:
                return fn()
            except Exception as e:
                last = e
                time.sleep(1 + i)
        raise last

    def get_ohlcv(self, symbol: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
        ticker = f"{symbol}.NS"

        def fetch():
            t = yf.Ticker(ticker)
            df = t.history(period=period, interval=interval, auto_adjust=True)
            if df is None or df.empty:
                raise ValueError(f"No data for {symbol}")
            df = df.rename(columns={
                "Open": "open", "High": "high", "Low": "low",
                "Close": "close", "Volume": "volume",
            })
            # ensure tz-naive IST-ish (yfinance returns tz-aware UTC)
            if df.index.tz is not None:
                df.index = df.index.tz_convert("Asia/Kolkata").tz_localize(None)
            return df[["open", "high", "low", "close", "volume"]]

        return self._retry(fetch)

    def get_index(self, name: str) -> Dict[str, Any]:
        mapping = {"NIFTY": "^NSEI", "NIFTY50": "^NSEI", "VIX": "^INDIAVIX"}
        ticker = mapping.get(name.upper(), name)

        def fetch():
            t = yf.Ticker(ticker)
            hist = t.history(period="5d", interval="1d")
            if hist is None or hist.empty:
                raise ValueError(f"No index data for {name}")
            last = hist.iloc[-1]
            return {
                "name": name,
                "close": float(last["Close"]),
                "open": float(last["Open"]),
                "high": float(last["High"]),
                "low": float(last["Low"]),
            }

        return self._retry(fetch)

    def get_vix(self) -> float:
        d = self.get_index("VIX")
        return float(d["close"])

    def get_index_ohlcv(self, symbol: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
        # symbol like ^NSEI
        def fetch():
            t = yf.Ticker(symbol)
            df = t.history(period=period, interval=interval, auto_adjust=True)
            if df is None or df.empty:
                raise ValueError(f"No data for {symbol}")
            df = df.rename(columns={
                "Open": "open", "High": "high", "Low": "low",
                "Close": "close", "Volume": "volume",
            })
            if df.index.tz is not None:
                df.index = df.index.tz_convert("Asia/Kolkata").tz_localize(None)
            return df[["open", "high", "low", "close", "volume"]]
        return self._retry(fetch)
