"""Trade journal helpers."""

from database.db import get_session
from database.models import TradeEvent


def log_event(trade_id, symbol, event_type, detail=None):
    try:
        with get_session() as s:
            s.add(TradeEvent(trade_id=trade_id, symbol=symbol, event_type=event_type, detail=str(detail)[:4000] if detail is not None else None))
            s.commit()
    except Exception:
        pass
