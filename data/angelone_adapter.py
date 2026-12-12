"""Angel One broker adapter (free tier)."""

import os
import logging
from typing import Any, Dict, Optional
import pandas as pd

logger = logging.getLogger(__name__)


class AngelOneAdapter:
    name = "angelone"

    def __init__(self):
        self.api_key = os.getenv("ANGEL_API_KEY", "")
        self.client_code = os.getenv("ANGEL_CLIENT_CODE", "")
        self.password = os.getenv("ANGEL_PASSWORD", "")
        self.totp = os.getenv("ANGEL_TOTP", "")

    def _session(self):
        # best-effort login; returns auth token or None
        try:
            import httpx
            r = httpx.post("https://apiconnect.angelone.in/rest/auth/angelbroking/user/v1/loginByPassword", json={
                "clientcode": self.client_code,
                "password": self.password,
                "totp": self.totp,
            }, headers={"Content-Type": "application/json", "Accept": "application/json", "X-UserType": "USER", "X-SourceID": "WEB", "X-ClientLocalIP": "127.0.0.1", "X-ClientPublicIP": "127.0.0.1", "X-MACAddress": "00:00:00:00:00:00", "X-PrivateKey": self.api_key}, timeout=10)
            data = r.json()
            return data.get("data", {}).get("jwtToken")
        except Exception as e:
            logger.warning("angelone login failed: %s", e)
            return None

    def get_ltp(self, symbol: str) -> float:
        try:
            import httpx
            token = self._session()
            if not token:
                return 0.0
            r = httpx.post("https://apiconnect.angelone.in/rest/secure/angelbroking/market/v1/quote/", json={"mode": "LTP", "exchangeTokens": {"NSE": [symbol]}}, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json", "X-UserType": "USER", "X-SourceID": "WEB", "X-ClientLocalIP": "127.0.0.1", "X-ClientPublicIP": "127.0.0.1", "X-MACAddress": "00:00:00:00:00:00", "X-PrivateKey": self.api_key}, timeout=10)
            data = r.json()
            fetched = (data.get("data", {}) or {}).get("fetched", [])
            if fetched:
                return float(fetched[0].get("ltp", 0))
        except Exception as e:
            logger.warning("angelone ltp failed: %s", e)
        return 0.0

    def get_historical(self, symbol, interval="ONE_DAY", frm=None, to=None):
        return pd.DataFrame()

    def get_positions(self):
        return []

    def get_holdings(self):
        return []

    def get_funds(self):
        return {}

    def place_order(self, symbol, side, qty, order_type="MARKET", price=None, product="DELIVERY"):
        return {"status": "not_implemented"}
