"""Order management system."""

import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from core.kill_switch import is_killed
from execution.models import Order, OrderStatus, can_transition, TERMINAL
from database.db import get_session
from database.models import Order as DBOrder, OrderEvent as DBOrderEvent, SwingTrade


class OMS:
    def __init__(self, broker, live_armed: bool = False, poll_timeout: int = 30):
        self.broker = broker
        self.live_armed = live_armed
        self.poll_timeout = poll_timeout
        self._seen: set = set()

    def _is_dry_run(self) -> bool:
        import os
        return os.getenv("DRY_RUN", "True").strip().lower() in ("1", "true", "yes", "y")

    def new_client_order_id(self, symbol: str) -> str:
        return f"{symbol}-{uuid.uuid4().hex[:12]}"

    def create_intent(self, symbol, side, qty, order_type="LIMIT", price=None, product="CNC") -> Order:
        coid = self.new_client_order_id(symbol)
        order = Order(
            client_order_id=coid, symbol=symbol, side=side, qty=qty,
            order_type=order_type, price=price, product=product, status=OrderStatus.NEW,
        )
        self._persist(order)
        return order

    def _persist(self, order: Order) -> None:
        try:
            with get_session() as s:
                row = DBOrder(
                    client_order_id=order.client_order_id,
                    broker_order_id=order.broker_order_id,
                    symbol=order.symbol,
                    side=order.side,
                    qty=order.qty,
                    filled_qty=order.filled_qty,
                    order_type=order.order_type,
                    product=order.product,
                    price=order.price,
                    avg_fill_price=order.avg_fill_price,
                    status=order.status.value,
                    reason=order.reason,
                )
                s.add(row)
                s.commit()
        except Exception:
            pass

    def _update(self, order: Order) -> None:
        try:
            with get_session() as s:
                row = s.query(DBOrder).filter(DBOrder.client_order_id == order.client_order_id).first()
                if row:
                    row.status = order.status.value
                    row.broker_order_id = order.broker_order_id
                    row.filled_qty = order.filled_qty
                    row.avg_fill_price = order.avg_fill_price
                    row.reason = order.reason
                    row.updated_at = datetime.utcnow()
                    s.commit()
        except Exception:
            pass

    def _event(self, coid, old, new, raw=None) -> None:
        try:
            with get_session() as s:
                s.add(DBOrderEvent(client_order_id=coid, from_status=old, to_status=new, raw=str(raw)[:4000]))
                s.commit()
        except Exception:
            pass

    def transition(self, order: Order, new_status: OrderStatus, raw=None) -> bool:
        if not can_transition(order.status, new_status):
            return False
        old = order.status.value
        order.status = new_status
        order.updated_at = datetime.utcnow()
        self._update(order)
        self._event(order.client_order_id, old, new_status.value, raw)
        return True

    def pre_trade_checks(self, order: Order, context: dict) -> (bool, str):
        if is_killed():
            return False, "kill switch engaged"
        if not self.live_armed and not self._is_dry_run():
            return False, "live not armed"
        # market open
        from core.clock import is_trading_day, is_market_open, now_ist
        now = now_ist()
        if not is_trading_day(now.date()):
            return False, "not a trading day"
        # allow pre-market? entries at 15:15 within market; require market open-ish
        if order.client_order_id in self._seen:
            return False, "duplicate client order id"
        # no open order same symbol handled by caller
        return True, "ok"

    def submit(self, order: Order, context: dict = None) -> Order:
        context = context or {}
        ok, reason = self.pre_trade_checks(order, context)
        if not ok:
            self.transition(order, OrderStatus.REJECTED, {"reason": reason})
            order.reason = reason
            return order
        self.transition(order, OrderStatus.RISK_APPROVED)
        # dry run
        if self._is_dry_run():
            self.transition(order, OrderStatus.SENT, {"dry_run": True})
            self.transition(order, OrderStatus.ACKED, {"dry_run": True})
            self.transition(order, OrderStatus.FILLED, {"dry_run": True})
            order.filled_qty = order.qty
            order.avg_fill_price = order.price
            order.broker_order_id = "DRYRUN"
            self._update(order)
            self._seen.add(order.client_order_id)
            return order
        # live
        self.transition(order, OrderStatus.SENT)
        try:
            res = self.broker.place_order(
                order.symbol, order.qty, order.side, product=order.product,
                order_type=order.order_type, price=order.price, client_order_id=order.client_order_id,
            )
            order.broker_order_id = res.get("orderId") or res.get("order_id") or res.get("id")
            self.transition(order, OrderStatus.ACKED, res)
        except Exception as e:
            self.transition(order, OrderStatus.UNKNOWN, {"error": str(e)})
            order.reason = str(e)
            return order
        # poll
        self._poll(order)
        self._seen.add(order.client_order_id)
        return order

    def _poll(self, order: Order) -> None:
        deadline = time.time() + self.poll_timeout
        while time.time() < deadline:
            ref = order.broker_order_id or order.client_order_id
            st = self.broker.get_order_status(ref)
            status_str = str(st.get("status") or st.get("orderStatus") or "").upper()
            if status_str in ("FILLED", "COMPLETE", "COMPLETED"):
                order.filled_qty = int(st.get("filledQty") or st.get("filled_qty") or order.qty)
                ap = st.get("avgPrice") or st.get("average_price") or st.get("price")
                if ap is not None:
                    order.avg_fill_price = float(ap)
                self.transition(order, OrderStatus.FILLED, st)
                return
            if status_str in ("REJECTED",):
                self.transition(order, OrderStatus.REJECTED, st)
                order.reason = st.get("message") or st.get("reason")
                return
            if status_str in ("CANCELLED",):
                self.transition(order, OrderStatus.CANCELLED, st)
                return
            if status_str in ("PARTIAL", "OPEN", "PENDING"):
                self.transition(order, OrderStatus.PARTIAL, st)
            time.sleep(2)
        # timeout -> unknown
        self.transition(order, OrderStatus.UNKNOWN, {"timeout": True})
        order.reason = "timeout"

    def reconcile(self) -> List[dict]:
        mismatches = []
        try:
            db_trades = []
            try:
                from database.db import get_trades
                db_trades = get_trades(status="OPEN")
            except Exception:
                pass
            broker_positions = []
            try:
                broker_positions = list(self.broker.get_positions() or [])
            except Exception:
                broker_positions = []
            try:
                holdings = list(self.broker.get_holdings() or [])
            except Exception:
                holdings = []
            bmap = {}
            for p in broker_positions + holdings:
                sym = p.get("tradingSymbol") or p.get("symbol") or p.get("tradingsymbol") or p.get("instrumentName")
                if sym:
                    bmap[str(sym).upper()] = p
            for t in db_trades:
                sym = t.symbol.upper()
                bp = bmap.get(sym)
                if bp is None:
                    mismatches.append({"symbol": sym, "issue": "missing_broker_position"})
                    continue
                bq = int(bp.get("qty") or bp.get("quantity") or 0)
                if bq != int(t.remaining_qty):
                    mismatches.append({"symbol": sym, "issue": "qty_mismatch", "db": t.remaining_qty, "broker": bq})
        except Exception as e:
            mismatches.append({"error": str(e)})
        return mismatches
