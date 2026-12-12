"""Trading cycles."""

import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from core.clock import is_trading_day, now_ist
from core.kill_switch import is_killed
from data.providers.yfinance_provider import YFinanceProvider
from data.quality import validate_ohlcv
from risk.circuit_breaker import CircuitBreaker
from risk.portfolio import live_equity
from strategy.registry import get_strategy
from execution.oms import OMS
from execution.megabull_broker import MegaBullBroker
from config.watchlist import WATCHLIST, SECTOR_MAPPING
from database.db import get_session, get_trades
from database.models import AgentLog, DailySnapshot, DataQuality


class Cycles:
    def __init__(self):
        self.broker = MegaBullBroker()
        self.oms = OMS(self.broker, live_armed=(os.getenv("ALLOW_LIVE_ORDERS", "false").lower() in ("1", "true", "yes", "y")))
        self.provider = YFinanceProvider()
        self.strategy = get_strategy("swing_breakout")
        self.cb = CircuitBreaker(500000.0)
        self._state: Dict[str, Any] = {"regime": "NEUTRAL", "candidates": [], "watchlist": [w[0] for w in WATCHLIST]}

    def pre_market(self, run_id: str = None) -> Dict[str, Any]:
        now = now_ist()
        if not is_trading_day(now.date()):
            return {"status": "holiday_skip"}
        if is_killed():
            return {"status": "killed"}
        # reconcile
        mism = self.oms.reconcile()
        # regime via nifty
        try:
            nd = self.provider.get_index("NIFTY")
            vix = self.provider.get_vix()
            hist = self.provider.get_index_ohlcv("^NSEI", period="1y", interval="1d")
            import pandas as pd
            close = hist["close"]
            ema20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
            ema50 = float(close.ewm(span=50, adjust=False).mean().iloc[-1])
            nifty_close = float(close.iloc[-1])
        except Exception as e:
            return {"status": "error", "error": str(e)}
        self._state["vix"] = vix
        self._state["nifty"] = {"close": nifty_close, "ema_20": ema20, "ema_50": ema50}
        from skills.scanner_skill import check_market_regime
        regime = check_market_regime(nifty_close, ema20, ema50, vix)
        self._state["regime"] = regime
        # update cb equity
        eq = live_equity(self.broker)
        if eq > 0:
            self.cb.new_day(eq)
            try:
                from risk.portfolio import drawdown_exceeded
                from core.kill_switch import engage
                if drawdown_exceeded(eq, 0.10):
                    engage("auto_drawdown")
            except Exception:
                pass
        # Pre-market plan generation (best-effort)
        try:
            from orchestrator.pre_market_plan import PreMarketPlan
            from strategy.selector import select
            from strategy.base import MarketContext
            cands = []
            nifty_ret_20 = 0.0
            try:
                nc = self.provider.get_index_ohlcv("^NSEI", period="3mo", interval="1d")["close"]
                if len(nc) >= 21:
                    nifty_ret_20 = float(nc.iloc[-1] / nc.iloc[-21] - 1.0)
            except Exception:
                pass
            for sym, sector in WATCHLIST[:20]:
                try:
                    df = self.provider.get_ohlcv(sym, period="1y", interval="1d")
                    from skills.stock_screener import screen_symbol
                    sr = screen_symbol(sym, sector, df, regime, nifty_ret_20=nifty_ret_20)
                    if not sr.passed:
                        continue
                    ohlcv = {c: df[c] for c in ("open","high","low","close","volume")}
                    weekly = df["close"].resample("W").last()
                    mctx = MarketContext(symbol=sym, sector=sector, ohlcv=ohlcv,
                                         nifty=self._state.get("nifty",{}), vix=self._state.get("vix",15),
                                         regime=regime, weekly_close=weekly)
                    res = select(regime, mctx, top_n=1)
                    if res:
                        sig = res[0]["signal"]
                        cands.append({"symbol": sym, "sector": sector, "strategy": res[0]["strategy"],
                                      "entry": sig.entry_price, "sl": sig.initial_sl, "target": sig.target_1,
                                      "confidence": sig.confidence, "rs_score": sr.rs_score,
                                      "rvol": sr.rvol, "regime_fit": sr.regime_fit})
                except Exception:
                    continue
            # rank by composite score desc
            try:
                from skills.stock_screener import screen_symbol as _ss
            except Exception:
                pass
            PreMarketPlan().generate(__import__("datetime").date.today(), WATCHLIST,
                                    None, cands, eq if eq>0 else 500000.0,
                                    f"regime={regime} vix={vix}")
        except Exception:
            pass
        return {"status": "ok", "regime": regime, "vix": vix, "mismatches": mism}

    def watchdog(self, run_id: str = None) -> Dict[str, Any]:
        now = now_ist()
        if not is_trading_day(now.date()):
            return {"status": "holiday_skip"}
        if is_killed():
            return {"status": "killed"}
        actions_taken = 0
        try:
            trades = get_trades(status="OPEN")
        except Exception:
            trades = []
        for t in trades:
            try:
                ltp = self.broker.get_ltp(t.symbol)
            except Exception:
                continue
            # compute ema10/atr from history for trailing
            ema_10 = None
            atr = None
            try:
                df = self.provider.get_ohlcv(t.symbol, period="1y", interval="1d")
                close = df["close"]
                high = df["high"]; low = df["low"]
                ema_10 = float(close.ewm(span=10, adjust=False).mean().iloc[-1])
                # atr14
                import pandas as pd
                tr = pd.concat([high-low, (high-close.shift()).abs(), (low-close.shift()).abs()], axis=1).max(axis=1)
                atr = float(tr.rolling(14).mean().iloc[-1])
            except Exception:
                pass
            pos = {
                "symbol": t.symbol,
                "entry_price": float(t.entry_price),
                "current_sl": float(t.current_sl),
                "target_1": float(t.target_1),
                "partial_booked": bool(t.partial_booked),
                "remaining_qty": int(t.remaining_qty),
            }
            from skills.execution_skill import ExecutionSkill
            sk = ExecutionSkill()
            acts = sk.manage_position(pos, ltp, ema_10=ema_10, atr=atr)
            new_sl = float(t.current_sl)
            partial = bool(t.partial_booked)
            remaining = int(t.remaining_qty)
            for a in acts:
                if a["action"] in ("EXIT", "PARTIAL_BOOK"):
                    side = "SELL"
                    qty = int(a["qty"])
                    try:
                        order = self.oms.create_intent(t.symbol, side, qty, order_type="MKT" if a["action"] == "EXIT" else "LIMIT", price=ltp)
                        order = self.oms.submit(order, {})
                        if order.status.value in ("FILLED", "COMPLETE", "COMPLETED", "ACKED", "SENT", "PARTIAL"):
                            actions_taken += 1
                            if a["action"] == "EXIT":
                                remaining = 0
                                # close trade
                                try:
                                    with get_session() as s:
                                        from database.models import SwingTrade
                                        row = s.query(SwingTrade).filter(SwingTrade.id == t.id).first()
                                        if row:
                                            row.status = "CLOSED"
                                            row.closed_at = datetime.utcnow()
                                            row.exit_reason = a.get("reason", "SL")
                                            row.remaining_qty = 0
                                            exit_px = float(order.avg_fill_price or ltp)
                                            pnl = (exit_px - float(t.entry_price)) * int(t.remaining_qty)
                                            row.realized_pnl = pnl
                                            s.commit()
                                except Exception:
                                    pass
                                try:
                                    from learning.journal import log_event
                                    log_event(t.id, t.symbol, "EXIT", {"price": ltp, "reason": a.get("reason")})
                                except Exception:
                                    pass
                            else:
                                remaining = max(0, remaining - qty)
                                partial = True
                                try:
                                    from learning.journal import log_event
                                    log_event(t.id, t.symbol, "PARTIAL_BOOK", {"qty": qty, "price": ltp})
                                except Exception:
                                    pass
                    except Exception:
                        pass
                elif a["action"] in ("MOVE_SL", "TRAIL_SL"):
                    new_sl = float(a.get("new_sl", new_sl))
                    if new_sl > float(t.current_sl):
                        try:
                            with get_session() as s:
                                from database.models import SwingTrade
                                row = s.query(SwingTrade).filter(SwingTrade.id == t.id).first()
                                if row:
                                    row.current_sl = new_sl
                                    row.partial_booked = partial
                                    row.remaining_qty = remaining
                                    row.trailing_mode = True
                                    s.commit()
                        except Exception:
                            pass
            # persist sl/partial/remaining if changed
            if remaining != int(t.remaining_qty) or partial != bool(t.partial_booked) or new_sl != float(t.current_sl):
                try:
                    with get_session() as s:
                        from database.models import SwingTrade
                        row = s.query(SwingTrade).filter(SwingTrade.id == t.id).first()
                        if row and row.status == "OPEN":
                            row.current_sl = new_sl
                            row.partial_booked = partial
                            row.remaining_qty = remaining
                            s.commit()
                except Exception:
                    pass
        # macro shock check: tighten SL if vix spike
        try:
            vix = self.provider.get_vix()
            if vix > 20:
                # tighten all open trades' SL to 1x ATR? log only
                self._log_agent("watchdog", None, "MACRO_SHOCK", 0, f"VIX {vix} > 20")
        except Exception:
            pass
        return {"status": "ok", "actions": actions_taken}

    def eod_scan(self, run_id: str = None) -> Dict[str, Any]:
        now = now_ist()
        if not is_trading_day(now.date()):
            return {"status": "holiday_skip"}
        if is_killed():
            return {"status": "killed"}
        regime = self._state.get("regime", "NEUTRAL")
        # circuit breaker checks
        eq = live_equity(self.broker)
        if eq > 0:
            if not self.cb.check_daily_loss(eq):
                return {"status": "daily_loss_stop"}
            if not self.cb.check_drawdown(eq):
                from core.kill_switch import engage
                try: engage("auto_drawdown")
                except Exception: pass
                return {"status": "drawdown_halt"}
        candidates_found = 0
        orders_placed = 0
        open_trades = []
        try:
            open_trades = get_trades(status="OPEN")
        except Exception:
            open_trades = []
        open_list = [{"symbol": t.symbol, "sector": t.sector, "entry_price": float(t.entry_price),
                      "stop_loss": float(t.current_sl), "quantity": int(t.remaining_qty)} for t in open_trades]

        max_positions = 5 if regime == "BULLISH" else 3
        if len(open_trades) >= max_positions:
            return {"status": "max_positions", "candidates": 0, "orders": 0}

        # nifty 20-day return for relative strength
        nifty_ret_20 = 0.0
        try:
            nifty_hist = self.provider.get_index_ohlcv("^NSEI", period="3mo", interval="1d")
            nc = nifty_hist["close"]
            if len(nc) >= 21:
                nifty_ret_20 = float(nc.iloc[-1] / nc.iloc[-21] - 1.0)
        except Exception:
            pass

        approved = []   # candidate trades that pass all gates
        screened = []   # all screen results for API/output
        for sym, sector in WATCHLIST:
            if is_killed():
                break
            if sym in [t.symbol for t in open_trades]:
                continue
            try:
                df = self.provider.get_ohlcv(sym, period="1y", interval="1d")
            except Exception:
                self._log_dq(sym, "yfinance", False, "fetch failed")
                continue
            ok, errs = validate_ohlcv(df)
            self._log_dq(sym, "yfinance", ok, ";".join(errs) if errs else "ok")
            if not ok:
                continue
            # --- screening filter (mandatory) ---
            try:
                from skills.stock_screener import screen_symbol
                sr = screen_symbol(sym, sector, df, regime, nifty_ret_20=nifty_ret_20)
                screened.append(sr)
                if not sr.passed:
                    self._log_agent("eod_scan", sym, "SKIP", 0, f"screen fail: {sr.reasons}")
                    continue
            except Exception as e:
                self._log_agent("eod_scan", sym, "SKIP", 0, f"screen error: {e}")
                continue
            ohlcv = {c: df[c] for c in ("open", "high", "low", "close", "volume")}
            try:
                weekly = df["close"].resample("W").last()
            except Exception:
                weekly = None
            from strategy.base import MarketContext
            mctx = MarketContext(symbol=sym, sector=sector, ohlcv=ohlcv,
                                 nifty=self._state.get("nifty", {}), vix=self._state.get("vix", 15),
                                 regime=regime, weekly_close=weekly)
            sig = None
            try:
                from strategy.selector import select
                cands = select(regime, mctx, top_n=3)
                if cands:
                    sig = cands[0]["signal"]
                    try:
                        sr.strategy = cands[0].get("strategy", sr.strategy)
                    except Exception:
                        pass
            except Exception:
                sig = None
            if sig is None:
                try:
                    sig = self.strategy.evaluate(mctx)
                    sr.strategy = getattr(self.strategy, "name", sr.strategy)
                except Exception:
                    sig = None
            if sig is None:
                continue
            candidates_found += 1
            # keep strategy name from selector if not already set
            if not sr.strategy:
                sr.strategy = getattr(sig, "strategy_version", "") or ""
            # current affairs gate
            try:
                from skills.current_affairs_skill import CurrentAffairsSkill
                ca = CurrentAffairsSkill()
                ca_res = ca.analyze(sym, technical_context=f"breakout entry {sig.entry_price}")
                if getattr(ca_res, "earnings_blackout", False):
                    self._log_agent("eod_scan", sym, "SKIP", sig.confidence, f"earnings blackout {getattr(ca_res,'next_earnings_date',None)}")
                    continue
                if str(getattr(ca_res, "decision", "REJECT")).upper() != "APPROVE":
                    self._log_agent("eod_scan", sym, "SKIP", sig.confidence, f"current affairs reject: {getattr(ca_res,'thesis','')}")
                    continue
            except Exception as e:
                self._log_agent("eod_scan", sym, "SKIP", sig.confidence, f"current affairs error: {e}")
                continue
            # risk validation
            from skills.risk_governor_skill import RiskGovernor
            gov = RiskGovernor(capital=eq if eq > 0 else 500000.0, regime=regime)
            rv = gov.validate_new_trade(sym, sector, sig.entry_price, sig.atr, open_positions=open_list)
            if not rv.is_valid:
                self._log_risk(sym, "risk_governor", rv.reason)
                continue
            new_trade = {"symbol": sym, "sector": sector, "entry_price": sig.entry_price,
                         "stop_loss": sig.initial_sl, "quantity": rv.quantity}
            from risk.portfolio import reservations_ok
            if not reservations_ok(open_list, new_trade, eq if eq > 0 else 500000.0):
                self._log_risk(sym, "concentration", "cap breach")
                continue
            approved.append({
                "symbol": sym, "sector": sector, "sig": sig, "rv": rv,
                "new_trade": new_trade, "score": sr.score, "sr": sr,
            })

        # rank approved by composite score desc, place top slots
        approved.sort(key=lambda x: x["score"], reverse=True)
        slots = max_positions - len(open_trades)
        for item in approved[:slots]:
            if is_killed():
                break
            sym = item["symbol"]
            sector = item["sector"]
            sig = item["sig"]
            rv = item["rv"]
            new_trade = item["new_trade"]
            order = self.oms.create_intent(sym, "BUY", rv.quantity, order_type="LIMIT", price=sig.entry_price)
            order = self.oms.submit(order, {})
            if order.status.value in ("FILLED", "ACKED", "SENT", "PARTIAL"):
                orders_placed += 1
                open_trades.append(type("T", (), {"symbol": sym})())
                open_list.append(new_trade)
                self._persist_trade(sym, sector, rv.quantity, sig, order)
                self._log_agent("eod_scan", sym, "BUY", sig.confidence, f"entry {sig.entry_price}")
                try:
                    from learning.journal import log_event
                    log_event(None, sym, "ENTRY", {"qty": rv.quantity, "price": sig.entry_price, "order": order.client_order_id})
                except Exception:
                    pass

        # store screened for API/output
        try:
            from skills.stock_screener import format_table
            passed_list = sorted([r for r in screened if r.passed], key=lambda x: x.score, reverse=True)
            self._state["screened"] = [r.__dict__ for r in passed_list]
            top5_tbl = format_table(passed_list[:5])
            self._state["screened_top5"] = top5_tbl
            import json, os
            os.makedirs("data", exist_ok=True)
            with open("data/screened.json", "w") as f:
                json.dump({"regime": regime, "top5": top5_tbl, "all": [r.__dict__ for r in passed_list]}, f, default=str)
        except Exception:
            pass

        try:
            from core.heartbeat import beat
            beat("eod_scan")
        except Exception:
            pass
        return {"status": "ok", "candidates": candidates_found, "orders": orders_placed}

    def post_market(self, run_id: str = None) -> Dict[str, Any]:
        now = now_ist()
        if not is_trading_day(now.date()):
            return {"status": "holiday_skip"}
        # reconcile
        mism = self.oms.reconcile()
        # snapshot
        try:
            eq = live_equity(self.broker)
            if eq <= 0:
                eq = 500000.0
            with get_session() as s:
                from datetime import date
                snap = DailySnapshot(
                    date=date.today(),
                    total_capital=eq,
                    deployed_capital=0.0,
                    realized_pnl=0.0,
                    unrealized_pnl=0.0,
                    market_regime=self._state.get("regime", "NEUTRAL"),
                )
                # upsert
                existing = s.query(DailySnapshot).filter(DailySnapshot.date == date.today()).first()
                if existing:
                    existing.total_capital = eq
                    existing.market_regime = self._state.get("regime", "NEUTRAL")
                else:
                    s.add(snap)
                s.commit()
        except Exception as e:
            return {"status": "error", "error": str(e), "mismatches": mism}
        # compute metrics
        try:
            from learning.metrics import compute_metrics
            m = compute_metrics()
            self._log_agent("post_market", None, "METRICS", 0, str(m))
        except Exception:
            pass
        return {"status": "ok", "mismatches": mism}

    def _persist_trade(self, symbol, sector, qty, sig, order):
        try:
            with get_session() as s:
                from database.models import SwingTrade
                st = SwingTrade(
                    symbol=symbol, sector=sector, status="OPEN",
                    initial_qty=qty, remaining_qty=qty,
                    entry_price=sig.entry_price, current_sl=sig.initial_sl,
                    target_1=sig.target_1, partial_booked=False, trailing_mode=False,
                    entry_reason=",".join(sig.reasons),
                    client_order_id=order.client_order_id,
                    broker_order_id=order.broker_order_id,
                    strategy_version=sig.strategy_version,
                    config_version=sig.config_version,
                    atr=sig.atr, rsi=sig.rsi,
                )
                s.add(st)
                s.commit()
        except Exception:
            pass

    def _log_agent(self, cycle, symbol, decision, confidence, reasoning):
        try:
            with get_session() as s:
                s.add(AgentLog(cycle=cycle, symbol=symbol, decision=decision, confidence=confidence, reasoning=reasoning))
                s.commit()
        except Exception:
            pass

    def _log_risk(self, symbol, rule, reason):
        try:
            with get_session() as s:
                from database.models import RiskEvent
                s.add(RiskEvent(symbol=symbol, rule=rule, reason=reason))
                s.commit()
        except Exception:
            pass

    def _log_dq(self, symbol, source, ok, reason):
        try:
            with get_session() as s:
                s.add(DataQuality(symbol=symbol, source=source, ok=ok, reason=reason))
                s.commit()
        except Exception:
            pass
