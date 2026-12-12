"""Trade metrics computation."""

from database.db import get_trades


def compute_metrics():
    trades = get_trades()
    closed = [t for t in trades if t.status == "CLOSED"]
    wins = [t for t in closed if (t.realized_pnl or 0) > 0]
    losses = [t for t in closed if (t.realized_pnl or 0) <= 0]
    total_pnl = sum(float(t.realized_pnl or 0) for t in closed)
    win_rate = len(wins) / len(closed) if closed else 0.0
    avg_win = (sum(float(t.realized_pnl or 0) for t in wins) / len(wins)) if wins else 0.0
    avg_loss = (sum(float(t.realized_pnl or 0) for t in losses) / len(losses)) if losses else 0.0
    return {
        "trades": len(closed),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": win_rate,
        "total_pnl": total_pnl,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
    }
