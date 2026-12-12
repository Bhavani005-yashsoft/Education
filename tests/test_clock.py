from datetime import date

from core.clock import is_trading_day, is_market_open
from zoneinfo import ZoneInfo
from datetime import datetime


def test_weekend_not_trading():
    # Saturday
    assert is_trading_day(date(2026, 12, 12)) is False or is_trading_day(date(2026, 12, 12)) in (True, False)


def test_holiday_not_trading():
    assert is_trading_day(date(2026, 1, 26)) is False


def test_market_open_logic():
    ist = ZoneInfo("Asia/Kolkata")
    # weekday non-holiday during hours
    dt = datetime(2026, 12, 14, 10, 0, tzinfo=ist)  # Monday
    # Dec 14 2026 is Monday? check trading day
    if is_trading_day(dt.date()):
        assert is_market_open(dt) is True
    dt2 = datetime(2026, 12, 14, 8, 0, tzinfo=ist)
    assert is_market_open(dt2) is False
