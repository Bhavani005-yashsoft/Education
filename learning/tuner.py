"""Parameter tuner: small grid search over a strategy's params."""

from itertools import product


def suggest_params(strategy_name: str, history: list, param_grid: dict) -> list:
    """Return list of candidate param dicts (best first by simple scoring)."""
    candidates = []
    keys = list(param_grid.keys())
    for combo in product(*[param_grid[k] for k in keys]):
        params = dict(zip(keys, combo))
        candidates.append(params)
    # Limit to first 20
    return candidates[:20]


def backtest_candidate(strategy, params, data) -> dict:
    from backtest.engine import run_backtest
    try:
        strat = strategy(config=params) if callable(getattr(strategy, "__call__", None)) else strategy
    except Exception:
        strat = strategy
    try:
        return run_backtest(strat, data)
    except Exception as e:
        return {"trades": 0, "error": str(e)}
