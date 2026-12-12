"""
Execution Skill - MegaBull REST API Bridge & Active Trade Lifecycle
"""

import csv
import io
import os
import threading
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import httpx

from config.settings import MEGABULL_BASE_URL

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass
API_BASE_URL = os.getenv("MEGABULL_BASE_URL") or os.getenv("MEGABULL_API_BASE_URL") or "https://api.megabull.in"
API_KEY = os.getenv("MEGABULL_API_KEY", "")
DRY_RUN = os.getenv("DRY_RUN", "True").strip().lower() in ("1", "true", "yes", "y")


@dataclass
class ExecutionConfig:
    base_url: str = API_BASE_URL
    api_key: str = API_KEY
    timeout: float = 15.0


class ExecutionSkill:
    """MegaBull paper-trading execution bridge."""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None, config: Optional[ExecutionConfig] = None):
        self.config = config or ExecutionConfig(
            base_url=base_url or API_BASE_URL,
            api_key=api_key if api_key is not None else API_KEY,
        )
        if base_url:
            self.config.base_url = base_url
        if api_key is not None:
            self.config.api_key = api_key
        self._client = None
        self._instruments: Dict[str, str] = {}
        self._instruments_lock = threading.Lock()

    @property
    def client(self):
        if self._client is None:
            self._client = httpx.Client(timeout=self.config.timeout)
        return self._client

    def _headers(self) -> Dict[str, str]:
        return {"api-key": self.config.api_key, "Content-Type": "application/json"}

    def _url(self, path: str) -> str:
        return f"{self.config.base_url.rstrip('/')}{path}"

    # ------------------------------------------------------------------
    # Instrument token lookup
    # ------------------------------------------------------------------
    def load_instruments(self) -> Dict[str, str]:
        """Download the instrument CSV and map trading symbols to tokens."""
        with self._instruments_lock:
            if self._instruments:
                return self._instruments
            resp = self.client.get(self._url("/api/marketwatch/instruments"), headers=self._headers())
            resp.raise_for_status()
            download_url = resp.json().get("downloadUrl")
            if not download_url:
                raise ValueError("MegaBull instruments response has no downloadUrl")
            csv_resp = httpx.get(download_url, timeout=30)
            csv_resp.raise_for_status()
            reader = csv.DictReader(io.StringIO(csv_resp.text))
            mapping = {}
            for row in reader:
                symbol = (row.get("tradingSymbol") or "").strip().upper()
                token = (row.get("instrumentToken") or "").strip()
                if symbol and token:
                    mapping[symbol] = token
            self._instruments = mapping
            return mapping

    def get_instrument_token(self, symbol: str) -> str:
        """Return the MegaBull instrument token for an NSE trading symbol."""
        s = str(symbol).strip().upper()
        if s.isdigit():
            return s
        try:
            token = self.load_instruments().get(s)
            if token:
                return token
        except Exception:
            pass
        return str(symbol)

    # ------------------------------------------------------------------
    # Broker interface
    # ------------------------------------------------------------------
    def get_ltp(self, symbol: str, instrument_token: Optional[str] = None) -> float:
        token = instrument_token or self.get_instrument_token(symbol)
        resp = self.client.get(self._url(f"/api/marketwatch/ltp/{token}"), headers=self._headers())
        resp.raise_for_status()
        data = resp.json()
        known_keys = ("ltp", "lastPrice", "last_traded_price", "price", "lastPrice")
        if isinstance(data, dict):
            for key in known_keys:
                if key in data and isinstance(data[key], (int, float, str)):
                    try:
                        val = float(data[key])
                        if val > 0:
                            return val
                    except (TypeError, ValueError):
                        pass
            # nested under known container keys
            for container in ("data", "result", "quote"):
                if container in data and isinstance(data[container], dict):
                    for key in known_keys:
                        if key in data[container]:
                            try:
                                val = float(data[container][key])
                                if val > 0:
                                    return val
                            except (TypeError, ValueError):
                                pass
        if isinstance(data, (int, float, str)):
            try:
                val = float(data)
                if val > 0:
                    return val
            except (TypeError, ValueError):
                pass
        raise ValueError(f"Could not parse LTP from response: {data}")

    def place_order(
        self,
        symbol: str,
        qty: int,
        side: str,
        product: str = "CNC",
        order_type: str = "LIMIT",
        price: Optional[float] = None,
        instrument_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        token = instrument_token or self.get_instrument_token(symbol)
        ot = order_type.upper()
        if ot == "MARKET":
            ot = "MKT"
        body = {
            "instrumentToken": str(token),
            "qty": int(qty),
            "type": str(side).upper(),
            "duration": str(product).upper(),
            "orderType": ot,
            "price": float(price) if price is not None else 0.0,
        }
        if ot == "SL" and price is not None:
            body["triggerPrice"] = float(price)
        if DRY_RUN:
            return {"status": "DRY_RUN", "dry_run": True, "order": body}
        resp = self.client.post(self._url("/api/order/buysell"), headers=self._headers(), json=body)
        resp.raise_for_status()
        return resp.json() if resp.content else {}

    def get_positions(self) -> List[Dict[str, Any]]:
        resp = self.client.get(self._url("/api/position/my"), headers=self._headers())
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("positions", "data", "result"):
                if key in data and isinstance(data[key], list):
                    return data[key]
        return []

    def get_funds(self) -> Dict[str, Any]:
        resp = self.client.get(self._url("/api/user/my"), headers=self._headers())
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, dict) else {"data": data}

    def get_holdings(self) -> List[Dict[str, Any]]:
        resp = self.client.get(self._url("/api/holding/my"), headers=self._headers())
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("holdings", "data", "result"):
                if key in data and isinstance(data[key], list):
                    return data[key]
        return []

    # ------------------------------------------------------------------
    # Big Bull Trailing Protocol helpers
    # ------------------------------------------------------------------
    def should_exit(self, current_price: float, current_sl: float) -> bool:
        return current_price <= current_sl

    def should_partial_book(self, current_price: float, target_1: float, partial_booked: bool) -> bool:
        return (not partial_booked) and current_price >= target_1

    def breakeven_sl(self, entry_price: float, buffer: float = 0.002) -> float:
        return entry_price * (1 + buffer)

    def trail_stop_loss(
        self,
        entry_price: float,
        current_sl: float,
        current_price: float,
        ema_10: float,
        atr: float,
        partial_booked: bool = False,
    ) -> float:
        if not partial_booked:
            return current_sl
        trail_ema = ema_10
        trail_atr = current_price - (1.5 * atr)
        new_sl = max(trail_ema, trail_atr)
        return max(current_sl, new_sl)

    def monitor_position(
        self,
        position: Dict[str, Any],
        ltp: float,
        ema_10: Optional[float] = None,
        atr: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        return self.manage_position(position, ltp, ema_10=ema_10, atr=atr)

    def check_exit(self, current_price: float, current_sl: float) -> bool:
        return self.should_exit(current_price, current_sl)

    def check_partial_profit(self, current_price: float, target_1: float, partial_booked: bool) -> bool:
        return self.should_partial_book(current_price, target_1, partial_booked)

    def manage_position(
        self,
        position: Dict[str, Any],
        ltp: float,
        ema_10: Optional[float] = None,
        atr: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """Return list of actions to take for a position given LTP."""
        actions: List[Dict[str, Any]] = []
        entry = float(position.get("entry_price", position.get("avgPrice", 0)))
        current_sl = float(position.get("current_sl", position.get("stop_loss", 0)))
        target_1 = float(position.get("target_1", position.get("target", 0)))
        partial_booked = bool(position.get("partial_booked", False))
        remaining_qty = int(position.get("remaining_qty", position.get("qty", 0)))
        symbol = position.get("symbol", position.get("tradingSymbol"))

        if self.should_exit(ltp, current_sl):
            actions.append({"action": "EXIT", "symbol": symbol, "qty": remaining_qty, "price": ltp, "reason": "SL breached"})
            return actions

        if self.should_partial_book(ltp, target_1, partial_booked):
            if remaining_qty <= 1:
                # skip partial booking; let full position run with trail
                pass
            else:
                half = max(1, remaining_qty // 2)
                if half >= remaining_qty:
                    half = remaining_qty - 1
                actions.append({"action": "PARTIAL_BOOK", "symbol": symbol, "qty": half, "price": ltp})
                new_sl = self.breakeven_sl(entry)
                actions.append({"action": "MOVE_SL", "symbol": symbol, "new_sl": new_sl})
                partial_booked = True
                remaining_qty = remaining_qty - half

        if partial_booked and ema_10 is not None and atr is not None and remaining_qty > 0:
            new_sl = self.trail_stop_loss(entry, current_sl, ltp, ema_10, atr, True)
            if new_sl > current_sl:
                actions.append({"action": "TRAIL_SL", "symbol": symbol, "new_sl": new_sl})

        return actions

    def execute_actions(self, actions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        results = []
        for a in actions:
            if a["action"] in ("EXIT", "PARTIAL_BOOK"):
                side = "SELL"
                qty = a["qty"]
                price = a.get("price")
                ot = "MKT" if a["action"] == "EXIT" else "LIMIT"
                try:
                    res = self.place_order(a["symbol"], qty, side, product="CNC", order_type=ot, price=price)
                    results.append({"action": a["action"], "result": res, "ok": True})
                except Exception as e:
                    results.append({"action": a["action"], "error": str(e), "ok": False})
            else:
                results.append({"action": a["action"], "ok": True, "detail": a})
        return results


# Module-level convenience
_default_skill: Optional[ExecutionSkill] = None


def _get_skill() -> ExecutionSkill:
    global _default_skill
    if _default_skill is None:
        _default_skill = ExecutionSkill()
    return _default_skill


def get_ltp(symbol, *args, **kwargs):
    return _get_skill().get_ltp(symbol, *args, **kwargs)


def place_order(symbol, qty, side, product="CNC", order_type="LIMIT", price=None, *args, **kwargs):
    return _get_skill().place_order(symbol, qty, side, product=product, order_type=order_type, price=price, *args, **kwargs)


def get_positions():
    return _get_skill().get_positions()


def get_funds():
    return _get_skill().get_funds()


# Aliases
MegaBullClient = ExecutionSkill
MegaBullAPI = ExecutionSkill
BrokerClient = ExecutionSkill
ExecutionEngine = ExecutionSkill


__all__ = [
    "ExecutionSkill",
    "ExecutionConfig",
    "get_ltp",
    "place_order",
    "get_positions",
    "get_funds",
]
