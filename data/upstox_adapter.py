"""Upstox broker adapter (free tier)."""

import os
import logging
from typing import Any, Dict, Optional
import pandas as pd

logger = logging.getLogger(__name__)


class UpstoxAdapter:
    name = "upstox"

    def __init__(self):
        self.access_token = os.getenv("UPSTOX_ACCESS_TOKEN", "")
        self.base = "https://api.upstox.com/v2"

    def _headers(self):
        return {"Authorization": f"Bearer {self.access_token}", "Accept": "application/json"}

    def get_ltp(self, symbol: str) -> float:
        try:
            import httpx
            # instrument key mapping left to caller; use search
            r = httpx.get(f"{self.base}/market-quote/ltp", params={"instrument_key": symbol}, headers=self._headers(), timeout=10)
            data = r.json()
            # best-effort parse
            for v in (data.get("data") or {}).values():
                if isinstance(v, dict) and "last_price" in v:
                    return float(v["last_price"])
        except Exception as e:
            logger.warning("upstox ltp failed: %s", e)
        return 0.0

    def get_historical(self, symbol, interval="1d", frm=None, to=None):
        # placeholder: return empty; real impl uses /historical-candle
        return pd.DataFrame()

    def get_positions(self):
        try:
            import httpx
            r = httpx.get(f"{self.base}/portfolio/short-term-positions", headers=self._headers(), timeout=10)
            return r.json().get("data", [])
        except Exception as e:
            logger.warning("upstox positions failed: %s", e)
            return []

    def get_holdings(self):
        try:
            import httpx
            r = httpx.get(f"{self.base}/portfolio/long-term-holdings", headers=self._headers(), timeout=10)
            return r.json().get("data", [])
        except Exception as e:
            logger.warning("upstox holdings failed: %s", e)
            return []

    def get_funds(self):
        try:
            import httpx
            r = httpx.get(f"{self.base}/user/get-funds-and-margin", params={"segment": "SEC"}, headers=self._headers(), timeout=10)
            return r.json().get("data", {})
        except Exception as e:
            logger.warning("upstox funds failed: %s", e)
            return {}

    def place_order(self, symbol, side, qty, order_type="MKT", price=None, product="CNC"):
        try:
            import httpx
            payload = {
                "quantity": qty,
                "product": product,
                "validity": "DAY",
                "price": price or 0,
                "tag": "swing-agent",
                "instrument_token": symbol,
                "order_type": order_type,
                "transaction_type": "BUY" if side.upper() == "BUY" else "SELL",
                "disclosed_quantity": 0,
                "trigger_price": 0,
                "is_amo": False,
            }
            r = httpx.post(f"{self.base}/order/place", json=payload, headers=self._headers(), timeout=10)
            return r.json()
        except Exception as e:
            logger.warning("upstox place_order failed: %s", e)
            return {"status": "error", "message": str(e)}
