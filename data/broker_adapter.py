"""Abstract broker adapter interface (Phase C)."""

from typing import Any, Dict, Optional, Protocol
import pandas as pd


class BrokerAdapter(Protocol):
    name: str

    def get_ltp(self, symbol: str) -> float: ...
    def get_historical(self, symbol: str, interval: str = "1d", frm: str = None, to: str = None) -> pd.DataFrame: ...
    def get_positions(self) -> Any: ...
    def get_holdings(self) -> Any: ...
    def get_funds(self) -> Dict[str, Any]: ...
    def place_order(self, symbol: str, side: str, qty: int, order_type: str = "MKT", price: float = None, product: str = "CNC") -> Dict[str, Any]: ...


def select_adapter() -> "BrokerAdapter":
    import os
    choice = os.getenv("BROKER", "megabull").lower()
    if choice == "upstox":
        from data.upstox_adapter import UpstoxAdapter
        return UpstoxAdapter()
    if choice == "angelone":
        from data.angelone_adapter import AngelOneAdapter
        return AngelOneAdapter()
    if choice == "yfinance":
        from data.yfinance_broker_adapter import YFinanceBrokerAdapter
        return YFinanceBrokerAdapter()
    from execution.megabull_broker import MegaBullBroker
    return MegaBullBroker()
