"""FastAPI monitoring API for the swing trading agent."""

from datetime import datetime
from typing import Any, Dict, List, Optional

import os

from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware

from database.db import get_trades, get_logs, get_snapshots, init_db, get_session
from database.models import Order, StrategyRun, RiskEvent, DailySnapshot
from core.kill_switch import is_killed, engage, release
from core.clock import is_trading_day, now_ist

app = FastAPI(title="Swing Trading Agent API", version="1.0.0")

_allowed = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in _allowed if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

try:
    init_db()
except Exception:
    pass

API_TOKEN = os.getenv("API_TOKEN", "")

# In-process scheduler (started on startup when ENABLE_SCHEDULER=true)
_runner = None


def get_runner():
    global _runner
    if _runner is not None:
        return _runner
    if os.getenv("ENABLE_SCHEDULER", "false").lower() != "true":
        return None
    try:
        from scheduler.market_runner import build_default_runner
        _runner = build_default_runner()
        _runner.start()
    except Exception as e:
        _runner = None
        print(f"scheduler start failed: {e}")
    return _runner


@app.on_event("startup")
def _startup():
    # Start scheduler if enabled (works for both `python main.py` and direct uvicorn).
    get_runner()


def require_token(x_api_token: Optional[str] = Header(default=None)):
    if API_TOKEN and x_api_token != API_TOKEN:
        raise HTTPException(status_code=401, detail="invalid token")
    return True


@app.get("/api/status")
def status() -> Dict[str, Any]:
    return {
        "status": "ok",
        "time": datetime.utcnow().isoformat(),
        "service": "swing-trading-agent",
        "killed": is_killed(),
        "trading_day": is_trading_day(),
    }


@app.get("/api/health")
def health() -> Dict[str, Any]:
    db_ok = True
    try:
        with get_session() as s:
            s.execute(__import__("sqlalchemy").text("SELECT 1"))
    except Exception as e:
        db_ok = False
    return {
        "app": "ok",
        "db": "ok" if db_ok else "error",
        "time_ist": now_ist().isoformat(),
        "killed": is_killed(),
    }


@app.get("/api/trades")
def trades(status: str = None) -> List[Dict[str, Any]]:
    rows = get_trades(status=status)
    out = []
    for r in rows:
        out.append({
            "id": r.id,
            "symbol": r.symbol,
            "sector": r.sector,
            "status": r.status,
            "initial_qty": r.initial_qty,
            "remaining_qty": r.remaining_qty,
            "entry_price": float(r.entry_price) if r.entry_price is not None else None,
            "current_sl": float(r.current_sl) if r.current_sl is not None else None,
            "target_1": float(r.target_1) if r.target_1 is not None else None,
            "partial_booked": bool(r.partial_booked),
            "trailing_mode": bool(r.trailing_mode),
            "realized_pnl": float(r.realized_pnl) if r.realized_pnl is not None else 0.0,
            "entry_reason": r.entry_reason,
            "opened_at": r.opened_at.isoformat() if r.opened_at else None,
            "closed_at": r.closed_at.isoformat() if r.closed_at else None,
            "client_order_id": r.client_order_id,
            "broker_order_id": r.broker_order_id,
            "strategy_version": r.strategy_version,
            "exit_reason": r.exit_reason,
        })
    return out


@app.get("/api/logs")
def logs(limit: int = 100) -> List[Dict[str, Any]]:
    rows = get_logs(limit=limit)
    out = []
    for r in rows:
        out.append({
            "id": r.id,
            "timestamp": r.timestamp.isoformat() if r.timestamp else None,
            "cycle": r.cycle,
            "symbol": r.symbol,
            "decision": r.decision,
            "confidence": r.confidence,
            "reasoning": r.reasoning,
        })
    return out


@app.get("/api/snapshots")
def snapshots(limit: int = 30) -> List[Dict[str, Any]]:
    rows = get_snapshots(limit=limit)
    out = []
    for r in rows:
        out.append({
            "date": r.date.isoformat() if r.date else None,
            "total_capital": float(r.total_capital) if r.total_capital is not None else None,
            "deployed_capital": float(r.deployed_capital) if r.deployed_capital is not None else None,
            "realized_pnl": float(r.realized_pnl) if r.realized_pnl is not None else 0.0,
            "unrealized_pnl": float(r.unrealized_pnl) if r.unrealized_pnl is not None else 0.0,
            "market_regime": r.market_regime,
        })
    return out


@app.get("/api/positions")
def positions() -> Dict[str, Any]:
    db_trades = get_trades(status="OPEN")
    broker = []
    try:
        from execution.megabull_broker import MegaBullBroker
        broker = MegaBullBroker().get_positions()
    except Exception as e:
        broker = [{"error": str(e)}]
    return {
        "db": [t.symbol for t in db_trades],
        "broker": broker,
    }


@app.get("/api/orders")
def orders(limit: int = 50) -> List[Dict[str, Any]]:
    with get_session() as s:
        rows = s.query(Order).order_by(Order.created_at.desc()).limit(limit).all()
        out = []
        for r in rows:
            out.append({
                "client_order_id": r.client_order_id,
                "broker_order_id": r.broker_order_id,
                "symbol": r.symbol,
                "side": r.side,
                "qty": r.qty,
                "filled_qty": r.filled_qty,
                "status": r.status,
                "order_type": r.order_type,
                "price": float(r.price) if r.price is not None else None,
                "avg_fill_price": float(r.avg_fill_price) if r.avg_fill_price is not None else None,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            })
        return out


@app.get("/api/risk")
def risk() -> Dict[str, Any]:
    from risk.portfolio import live_equity
    from execution.megabull_broker import MegaBullBroker
    broker = MegaBullBroker()
    eq = live_equity(broker)
    killed = is_killed()
    return {
        "equity": eq,
        "killed": killed,
        "max_drawdown_pct": 0.10,
    }


@app.get("/api/runs")
def runs(limit: int = 50) -> List[Dict[str, Any]]:
    with get_session() as s:
        rows = s.query(StrategyRun).order_by(StrategyRun.started_at.desc()).limit(limit).all()
        out = []
        for r in rows:
            out.append({
                "run_id": r.run_id,
                "cycle": r.cycle,
                "status": r.status,
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
                "candidates": r.candidates,
                "orders": r.orders,
                "errors": r.errors,
            })
        return out


@app.post("/api/kill-switch")
def kill_switch(engage_flag: bool = True, _: bool = Depends(require_token)):
    if engage_flag:
        engage("api")
    else:
        release()
    return {"killed": is_killed()}


@app.post("/api/arm-live")
def arm_live(token: str, _: bool = Depends(require_token)):
    expected = os.getenv("LIVE_ARM_TOKEN", "")
    if not expected or token != expected:
        raise HTTPException(status_code=403, detail="invalid arm token")
    os.environ["ALLOW_LIVE_ORDERS"] = "true"
    return {"armed": True}


@app.get("/api/screen")
def screen() -> Dict[str, Any]:
    import json, os
    path = "data/screened.json"
    if not os.path.exists(path):
        return {"status": "no_screen", "top5": []}
    try:
        with open(path) as f:
            return json.load(f)
    except Exception as e:
        return {"status": "error", "error": str(e), "top5": []}


@app.get("/api/plan/today")
def plan_today() -> Dict[str, Any]:
    from orchestrator.pre_market_plan import PreMarketPlan
    p = PreMarketPlan().get_today()
    if p is None:
        return {"status": "no_plan"}
    return p


@app.get("/api/plan/{d}")
def plan_date(d: str) -> Dict[str, Any]:
    from datetime import date as _date
    from database.db import get_session
    from database.models import DailyPlan
    try:
        dd = _date.fromisoformat(d)
    except ValueError:
        raise HTTPException(status_code=400, detail="bad date")
    with get_session() as s:
        row = s.query(DailyPlan).filter(DailyPlan.date == dd).first()
        if not row:
            raise HTTPException(status_code=404, detail="no plan")
        return {"date": row.date.isoformat(), "regime": row.regime,
                "risk_budget": float(row.risk_budget) if row.risk_budget is not None else 0.0,
                "candidates": row.candidates, "notes": row.notes}


@app.get("/api/jobs")
def jobs() -> Dict[str, Any]:
    r = get_runner()
    if r is None:
        return {"enabled": False, "jobs": []}
    try:
        return {"enabled": True, "jobs": [j.id for j in r.scheduler.get_jobs()]}
    except Exception as e:
        return {"enabled": True, "error": str(e), "jobs": []}


@app.post("/api/run/{job_id}")
def run_job(job_id: str, _: bool = Depends(require_token)) -> Dict[str, Any]:
    r = get_runner()
    if r is None:
        raise HTTPException(status_code=503, detail="scheduler disabled")
    try:
        return {"job": job_id, "result": r.run_now(job_id)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


__all__ = ["app"]
