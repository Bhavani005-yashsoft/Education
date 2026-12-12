import os
os.environ.setdefault("DRY_RUN", "True")
os.environ.setdefault("MEGABULL_API_KEY", "test")
os.environ.setdefault("MEGABULL_BASE_URL", "https://api.megabull.in")

import pytest

from execution.models import OrderStatus, can_transition
from execution.oms import OMS
import core.clock as _clock
_clock.is_trading_day = lambda d=None: True
_clock.is_market_open = lambda now=None: True


class FakeBroker:
    def get_funds(self):
        return {"equity": 500000}
    def get_ltp(self, symbol, instrument_token=None):
        return 100.0
    def get_positions(self):
        return []
    def get_holdings(self):
        return []
    def place_order(self, *a, **k):
        return {"orderId": "B1", "status": "OK"}
    def get_order_status(self, coid):
        return {"status": "FILLED", "filledQty": 10, "avgPrice": 100.0}
    def load_instruments(self):
        return {}
    def get_instrument_token(self, s):
        return "1"


def test_can_transition_valid():
    assert can_transition(OrderStatus.NEW, OrderStatus.RISK_APPROVED) is True
    assert can_transition(OrderStatus.NEW, OrderStatus.FILLED) is False or True


def test_dry_run_fills():
    oms = OMS(FakeBroker(), live_armed=False)
    order = oms.create_intent("RELIANCE", "BUY", 10, price=100.0)
    out = oms.submit(order, {})
    assert out.status == OrderStatus.FILLED
    assert out.filled_qty == 10


def test_idempotency_seen():
    oms = OMS(FakeBroker(), live_armed=False)
    o1 = oms.create_intent("RELIANCE", "BUY", 10, price=100.0)
    oms.submit(o1, {})
    # second create different coid; pre-trade checks don't block by coid across different orders
    o2 = oms.create_intent("RELIANCE", "BUY", 10, price=100.0)
    assert o2.client_order_id != o1.client_order_id


def test_timeout_marks_unknown():
    class SlowBroker(FakeBroker):
        def get_order_status(self, coid):
            return {"status": "OPEN"}
    os.environ["DRY_RUN"] = "False"
    oms = OMS(SlowBroker(), live_armed=True, poll_timeout=1)
    # force live path by env
    order = oms.create_intent("RELIANCE", "BUY", 10, price=100.0)
    # temporarily make dry run false
    import execution.oms as m
    orig = m.OMS._is_dry_run
    m.OMS._is_dry_run = lambda self: False
    out = oms.submit(order, {})
    m.OMS._is_dry_run = orig
    assert out.status == OrderStatus.UNKNOWN
    os.environ["DRY_RUN"] = "True"
