"""IST clock and NSE trading calendar helpers."""

from datetime import date, datetime, time
from typing import Set

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    from backports.zoneinfo import ZoneInfo  # type: ignore

IST = ZoneInfo("Asia/Kolkata")

# NSE holidays (approximate 2026 list; update annually)
NSE_HOLIDAYS_2026: Set[date] = {
    date(2026, 1, 26),  # Republic Day
    date(2026, 3, 3),   # Holi
    date(2026, 4, 2),   # Ram Navami
    date(2026, 4, 3),   # Good Friday
    date(2026, 4, 14),  # Dr Ambedkar Jayanti
    date(2026, 5, 1),   # Maharashtra Day
    date(2026, 5, 25),  # Buddha Purnima
    date(2026, 6, 26),  # Muharram
    date(2026, 8, 15),  # Independence Day
    date(2026, 9, 4),   # Ganesh Chaturthi
    date(2026, 10, 2),  # Gandhi Jayanti
    date(2026, 10, 20), # Dussehra
    date(2026, 11, 9),  # Diwali (Laxmi Puja)
    date(2026, 11, 10), # Diwali (Balipratipada)
    date(2026, 11, 24), # Guru Nanak Jayanti
    date(2026, 12, 25), # Christmas
}


def now_ist() -> datetime:
    return datetime.now(IST)


def is_trading_day(d: date = None) -> bool:
    d = d or now_ist().date()
    if d.weekday() >= 5:  # Sat/Sun
        return False
    if d in NSE_HOLIDAYS_2026:
        return False
    return True


def is_market_open(now: datetime = None) -> bool:
    now = now or now_ist()
    if not is_trading_day(now.date()):
        return False
    t = now.timetz().replace(tzinfo=None) if now.tzinfo else now.time()
    return time(9, 15) <= t <= time(15, 30)


def market_open_time() -> time:
    return time(9, 15)


def market_close_time() -> time:
    return time(15, 30)
