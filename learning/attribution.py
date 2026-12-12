"""Attribution: per-strategy win rate, expectancy, avg hold, sample size."""

from database.db import get_trades
from collections import defaultdict


def compute_strategy_stats() -> dict:
    trades = get_trades()
    closed = [t for t in trades if t.status == "CLOSED"]
    stats = defaultdict(lambda: {"trades": 0, "wins": 0, "pnl": 0.0})
    for t in closed:
        key = t.strategy_version or "unknown"
        stats[key]["trades"] += 1
        if (t.realized_pnl or 0) > 0:
            stats[key]["wins"] += 1
        stats[key]["pnl"] += float(t.realized_pnl or 0)
    out = {}
    for k, v in stats.items():
        n = v["trades"]
        out[k] = {
            "trades": n,
            "win_rate": (v["wins"] / n) if n else 0.0,
            "expectancy": (v["pnl"] / n) if n else 0.0,
            "total_pnl": v["pnl"],
        }
    return out
