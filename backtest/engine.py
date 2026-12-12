"""Backtest engine (basic simulation)."""

import pandas as pd
import numpy as np

COSTS = {
    "brokerage_pct": 0.0003,
    "stt_sell_pct": 0.001,
    "exchange_pct": 0.0000345,
    "gst_pct": 0.18,
    "stamp_buy_pct": 0.00015,
    "slippage_pct": 0.0005,
}


def apply_costs(price, side, qty):
    base = price * qty
    brokerage = base * COSTS["brokerage_pct"]
    stt = base * COSTS["stt_sell_pct"] if side == "SELL" else 0.0
    exchange = base * COSTS["exchange_pct"]
    gst = brokerage * COSTS["gst_pct"]
    stamp = base * COSTS["stamp_buy_pct"] if side == "BUY" else 0.0
    slippage = base * COSTS["slippage_pct"]
    total = brokerage + stt + exchange + gst + stamp + slippage
    return total


def run_backtest(strategy, data, config=None):
    """Run a simple backtest of a strategy over OHLCV data.

    data: dict symbol -> DataFrame with open/high/low/close/volume, or a single DataFrame.
    Returns metrics dict.
    """
    config = config or {}
    if isinstance(data, pd.DataFrame):
        data = {"SYM": data}
    trades = []
    for sym, df in data.items():
        if df is None or df.empty or len(df) < 230:
            continue
        df = df.copy()
        for i in range(210, len(df) - 1):
            window = df.iloc[: i + 1]
            ohlcv = {
                "open": window["open"],
                "high": window["high"],
                "low": window["low"],
                "close": window["close"],
                "volume": window["volume"],
            }
            from strategy.base import MarketContext
            ctx = MarketContext(
                symbol=sym, sector="NA", ohlcv=ohlcv,
                nifty={}, vix=15, regime="BULLISH",
                weekly_close=window["close"].resample("W").last() if hasattr(window["close"], "resample") else None,
            )
            try:
                sig = strategy.evaluate(ctx)
            except Exception:
                sig = None
            if sig is None:
                continue
            entry = float(sig.entry_price)
            sl = float(sig.initial_sl)
            target = float(sig.target_1)
            side = getattr(sig, "side", "long")
            # simulate forward
            for j in range(i + 1, len(df)):
                low = float(df["low"].iloc[j])
                high = float(df["high"].iloc[j])
                close = float(df["close"].iloc[j])
                if side == "short":
                    if high >= sl:
                        exit_px = sl; outcome = "loss"; break
                    if low <= target:
                        exit_px = target; outcome = "win"; break
                else:
                    if low <= sl:
                        exit_px = sl; outcome = "loss"; break
                    if high >= target:
                        exit_px = target; outcome = "win"; break
                exit_px = close
                outcome = "timeout"
            else:
                exit_px = float(df["close"].iloc[-1])
                outcome = "timeout"
            qty = 1
            if side == "short":
                cost = apply_costs(entry, "SELL", qty) + apply_costs(exit_px, "BUY", qty)
                pnl = (entry - exit_px) * qty - cost
            else:
                cost = apply_costs(entry, "BUY", qty) + apply_costs(exit_px, "SELL", qty)
                pnl = (exit_px - entry) * qty - cost
            trades.append({"symbol": sym, "entry": entry, "exit": exit_px, "pnl": pnl, "outcome": outcome})
    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] <= 0]
    total_pnl = sum(t["pnl"] for t in trades)
    win_rate = len(wins) / len(trades) if trades else 0.0
    max_dd = 0.0
    peak = 0.0
    equity = 0.0
    for t in trades:
        equity += t["pnl"]
        peak = max(peak, equity)
        dd = peak - equity
        max_dd = max(max_dd, dd)
    return {
        "trades": len(trades),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": win_rate,
        "total_pnl": total_pnl,
        "expectancy": (total_pnl / len(trades)) if trades else 0.0,
        "max_drawdown": max_dd,
    }
