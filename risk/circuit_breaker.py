"""Circuit breaker for daily loss / drawdown halts."""

from core.kill_switch import is_killed, engage


class CircuitBreaker:
    def __init__(self, capital: float):
        self.peak_equity = capital
        self.daily_start_equity = capital

    def check_daily_loss(self, equity: float, limit_pct: float = 0.02) -> bool:
        loss = (self.daily_start_equity - equity) / self.daily_start_equity
        if loss >= limit_pct:
            engage("daily_loss_stop")
            return False
        return True

    def check_drawdown(self, equity: float, limit_pct: float = 0.10) -> bool:
        if equity > self.peak_equity:
            self.peak_equity = equity
        dd = (self.peak_equity - equity) / self.peak_equity
        if dd >= limit_pct:
            engage("max_drawdown_halt")
            return False
        return True

    def new_day(self, equity: float) -> None:
        self.daily_start_equity = equity
        if equity > self.peak_equity:
            self.peak_equity = equity
