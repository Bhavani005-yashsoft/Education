"""MegaBull broker adapter."""

import os
from typing import Any, Dict, List, Optional

from skills.execution_skill import ExecutionSkill


class MegaBullBroker:
    def __init__(self, api_key=None, base_url=None):
        self.skill = ExecutionSkill(api_key=api_key, base_url=base_url)

    def get_funds(self):
        return self.skill.get_funds()

    def get_ltp(self, symbol, instrument_token=None):
        # strict parse: ensure numeric
        val = self.skill.get_ltp(symbol, instrument_token=instrument_token)
        if val is None:
            raise ValueError("LTP None")
        f = float(val)
        if f <= 0:
            raise ValueError(f"Invalid LTP {f}")
        return f

    def get_positions(self):
        return self.skill.get_positions()

    def get_holdings(self):
        return self.skill.get_holdings()

    def load_instruments(self):
        return self.skill.load_instruments()

    def get_instrument_token(self, symbol):
        return self.skill.get_instrument_token(symbol)

    def place_order(self, symbol, qty, side, product="CNC", order_type="LIMIT", price=None, instrument_token=None, client_order_id=None):
        body_extra = {}
        if client_order_id:
            body_extra["clientOrderId"] = client_order_id
        # ExecutionSkill.place_order doesn't accept client_order_id; pass via monkey? We'll store mapping separately.
        res = self.skill.place_order(symbol, qty, side, product=product, order_type=order_type, price=price, instrument_token=instrument_token)
        if isinstance(res, dict) and client_order_id:
            res.setdefault("clientOrderId", client_order_id)
        return res

    def get_order_status(self, order_ref: str) -> Dict[str, Any]:
        # MegaBull has no per-order status endpoint; search order book by id.
        try:
            resp = self.skill.client.get(self.skill._url("/api/order/my"), headers=self.skill._headers())
            if resp.status_code == 200:
                data = resp.json()
                open_orders = data.get("open") if isinstance(data, dict) else None
                executed = data.get("executed") if isinstance(data, dict) else None
                all_orders = []
                if isinstance(open_orders, list):
                    all_orders.extend(open_orders)
                if isinstance(executed, list):
                    all_orders.extend(executed)
                if not all_orders and isinstance(data, list):
                    all_orders = data
                if not all_orders and isinstance(data, dict):
                    all_orders = data.get("orders") or data.get("data") or []
                for o in all_orders:
                    if str(o.get("id")) == str(order_ref):
                        return o
        except Exception:
            pass
        return {"status": "UNKNOWN", "id": order_ref}

    def get_order_book(self):
        try:
            resp = self.skill.client.get(self.skill._url("/api/order/my"), headers=self.skill._headers())
            if resp.status_code == 200:
                data = resp.json()
                return data if isinstance(data, list) else (data.get("orders") or data.get("data") or [])
        except Exception:
            return []
        return []
