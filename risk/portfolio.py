"""Portfolio ledger helpers."""

from typing import List, Dict
import os
from datetime import date

PEAK_EQUITY_FILE = os.getenv("PEAK_EQUITY_FILE", "./peak_equity.txt")
DAILY_LOSS_FILE = os.getenv("DAILY_LOSS_FILE", "./daily_loss.txt")


def live_equity(broker) -> float:
    try:
        funds = broker.get_funds()
        # MegaBull funds shape: virtualMoney, virtualMoneyLeft, virtualMoneyBlocked
        for key in ("virtualMoneyLeft", "availableMargin", "available_margin", "equity", "net", "cash", "virtualMoney"):
            if key in funds:
                try:
                    val = float(funds[key])
                    if val > 0:
                        return val
                except (TypeError, ValueError):
                    pass
        # nested
        for v in funds.values():
            if isinstance(v, dict):
                for key in ("virtualMoneyLeft", "availableMargin", "equity", "net", "cash"):
                    if key in v:
                        try:
                            val = float(v[key])
                            if val > 0:
                                return val
                        except (TypeError, ValueError):
                            pass
        return 0.0
    except Exception:
        return 0.0


def _read_float(path):
    try:
        return float(open(path).read().strip())
    except Exception:
        return 0.0


def _write_float(path, val):
    try:
        with open(path, "w") as f:
            f.write(str(val))
    except Exception:
        pass


def update_peak_equity(equity: float) -> float:
    peak = _read_float(PEAK_EQUITY_FILE)
    if peak <= 0 or equity > peak:
        peak = equity
        _write_float(PEAK_EQUITY_FILE, peak)
    return peak


def daily_loss_exceeded(start_equity: float, current_equity: float, limit_pct: float = 0.02) -> bool:
    if start_equity <= 0:
        return False
    loss = (start_equity - current_equity) / start_equity
    return loss >= limit_pct


def drawdown_exceeded(current_equity: float, limit_pct: float = 0.10) -> bool:
    peak = update_peak_equity(current_equity)
    if peak <= 0:
        return False
    dd = (peak - current_equity) / peak
    return dd >= limit_pct


def correlation_guard(open_trades: List[Dict], new_trade: Dict, corr_matrix: Dict = None, threshold: float = 0.7, max_corr: int = 3) -> bool:
    """Return True if adding new_trade would breach correlation guard."""
    if not corr_matrix:
        return False
    high_corr = 0
    for t in open_trades:
        c = corr_matrix.get((t.get("symbol"), new_trade.get("symbol")), 0.0)
        if abs(c) >= threshold:
            high_corr += 1
    return high_corr >= max_corr


def reservations_ok(open_trades: List[Dict], new_trade: Dict, capital: float) -> bool:
    from skills.risk_governor_skill import validate_concentration_caps
    res = validate_concentration_caps(capital, open_trades, new_trade)
    return bool(res.is_valid)
