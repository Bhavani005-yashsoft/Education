"""Broker adapter interface."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class BrokerAdapter(ABC):
    @abstractmethod
    def get_funds(self) -> Dict[str, Any]: ...

    @abstractmethod
    def get_ltp(self, symbol: str, instrument_token: Optional[str] = None) -> float: ...

    @abstractmethod
    def get_positions(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_holdings(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def place_order(self, symbol, qty, side, product="CNC", order_type="LIMIT", price=None, instrument_token=None, client_order_id=None) -> Dict[str, Any]: ...

    @abstractmethod
    def get_order_status(self, client_order_id: str) -> Dict[str, Any]: ...

    @abstractmethod
    def load_instruments(self) -> Dict[str, str]: ...

    @abstractmethod
    def get_instrument_token(self, symbol: str) -> str: ...
