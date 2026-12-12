"""Order management models and state machine."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class OrderStatus(str, Enum):
    NEW = "NEW"
    RISK_APPROVED = "RISK_APPROVED"
    SENT = "SENT"
    ACKED = "ACKED"
    PARTIAL = "PARTIAL"
    FILLED = "FILLED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    UNKNOWN = "UNKNOWN"


TERMINAL = {OrderStatus.FILLED, OrderStatus.REJECTED, OrderStatus.CANCELLED}


@dataclass
class Order:
    client_order_id: str
    symbol: str
    side: str  # BUY/SELL
    qty: int
    order_type: str = "LIMIT"
    price: Optional[float] = None
    product: str = "CNC"
    status: OrderStatus = OrderStatus.NEW
    broker_order_id: Optional[str] = None
    filled_qty: int = 0
    avg_fill_price: Optional[float] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    reason: Optional[str] = None


def can_transition(old: OrderStatus, new: OrderStatus) -> bool:
    if new in (OrderStatus.REJECTED, OrderStatus.CANCELLED, OrderStatus.UNKNOWN):
        return True
    order = [OrderStatus.NEW, OrderStatus.RISK_APPROVED, OrderStatus.SENT,
             OrderStatus.ACKED, OrderStatus.PARTIAL, OrderStatus.FILLED]
    if old in order and new in order:
        return order.index(new) >= order.index(old)
    return False
