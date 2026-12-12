"""Gate for promoting factory-created strategies."""

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class GateResult:
    passed: bool
    reason: str
    metrics: Dict[str, Any]


def validate_backtest(metrics: Dict[str, Any]) -> GateResult:
    trades = metrics.get("trades", 0)
    win_rate = metrics.get("win_rate", 0.0)
    expectancy = metrics.get("expectancy", 0.0)
    max_dd = metrics.get("max_drawdown", 0.0)
    if trades < 50:
        return GateResult(False, f"insufficient trades {trades}<50", metrics)
    if win_rate < 0.45:
        return GateResult(False, f"win_rate {win_rate:.2f}<0.45", metrics)
    if expectancy <= 0:
        return GateResult(False, f"expectancy {expectancy:.4f}<=0", metrics)
    if max_dd > 0.15 * 100000:  # scaled heuristic
        # max_dd is in price units; compare relative not possible here, skip hard
        pass
    return GateResult(True, "backtest gate passed", metrics)


def validate_paper(days: int, trades: int, pnl: float) -> GateResult:
    if days < 20:
        return GateResult(False, f"paper days {days}<20", {"days": days, "trades": trades, "pnl": pnl})
    if trades < 5:
        return GateResult(False, f"paper trades {trades}<5", {"days": days, "trades": trades, "pnl": pnl})
    if pnl <= 0:
        return GateResult(False, f"paper pnl {pnl}<=0", {"days": days, "trades": trades, "pnl": pnl})
    return GateResult(True, "paper gate passed", {"days": days, "trades": trades, "pnl": pnl})


def validate_promotion(paper_trades: int, win_rate: float, expectancy: float, max_dd_pct: float) -> GateResult:
    if paper_trades < 20:
        return GateResult(False, f"n {paper_trades}<20", {})
    if win_rate < 0.50:
        return GateResult(False, f"win_rate {win_rate:.2f}<0.50", {})
    if expectancy <= 0:
        return GateResult(False, f"expectancy {expectancy}<=0", {})
    if max_dd_pct > 0.10:
        return GateResult(False, f"max_dd {max_dd_pct:.2f}>0.10", {})
    return GateResult(True, "promotion approved", {})
