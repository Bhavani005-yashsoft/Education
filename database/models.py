"""SQLAlchemy models for the swing trading agent."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    Integer,
    Numeric,
    String,
    Text,
    JSON,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class SwingTrade(Base):
    __tablename__ = "swing_trades"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(32), nullable=False)
    sector = Column(String(64), nullable=False)
    status = Column(String(16), nullable=False, default="OPEN")
    initial_qty = Column(Integer, nullable=False)
    remaining_qty = Column(Integer, nullable=False)
    entry_price = Column(Numeric(10, 2), nullable=False)
    current_sl = Column(Numeric(10, 2), nullable=False)
    target_1 = Column(Numeric(10, 2), nullable=False)
    partial_booked = Column(Boolean, nullable=False, default=False)
    trailing_mode = Column(Boolean, nullable=False, default=False)
    realized_pnl = Column(Numeric(12, 2), default=0.00)
    entry_reason = Column(Text, nullable=True)
    opened_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    closed_at = Column(DateTime, nullable=True)
    # new fields
    client_order_id = Column(String(64), nullable=True)
    broker_order_id = Column(String(64), nullable=True)
    strategy_version = Column(String(32), nullable=True)
    config_version = Column(String(32), nullable=True)
    entry_costs = Column(Numeric(12, 2), default=0.00)
    exit_costs = Column(Numeric(12, 2), default=0.00)
    mae = Column(Numeric(10, 2), nullable=True)
    mfe = Column(Numeric(10, 2), nullable=True)
    exit_reason = Column(String(32), nullable=True)
    atr = Column(Numeric(10, 2), nullable=True)
    rsi = Column(Numeric(10, 2), nullable=True)


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    cycle = Column(String(32), nullable=False)
    symbol = Column(String(32), nullable=True)
    decision = Column(String(32), nullable=False)
    confidence = Column(Integer, nullable=True)
    reasoning = Column(Text, nullable=True)


class DailySnapshot(Base):
    __tablename__ = "daily_snapshots"

    date = Column(Date, primary_key=True)
    total_capital = Column(Numeric(14, 2), nullable=False)
    deployed_capital = Column(Numeric(14, 2), nullable=False)
    realized_pnl = Column(Numeric(12, 2), nullable=False, default=0.00)
    unrealized_pnl = Column(Numeric(12, 2), nullable=False, default=0.00)
    market_regime = Column(String(32), nullable=False)


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    client_order_id = Column(String(64), unique=True, nullable=False)
    broker_order_id = Column(String(64), nullable=True)
    symbol = Column(String(32), nullable=False)
    side = Column(String(8), nullable=False)
    qty = Column(Integer, nullable=False)
    filled_qty = Column(Integer, default=0)
    order_type = Column(String(16), default="LIMIT")
    product = Column(String(8), default="CNC")
    price = Column(Numeric(10, 2), nullable=True)
    avg_fill_price = Column(Numeric(10, 2), nullable=True)
    status = Column(String(16), nullable=False, default="NEW")
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class OrderEvent(Base):
    __tablename__ = "order_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    client_order_id = Column(String(64), nullable=False)
    from_status = Column(String(16), nullable=True)
    to_status = Column(String(16), nullable=False)
    raw = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class TradeEvent(Base):
    __tablename__ = "trade_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    trade_id = Column(Integer, nullable=True)
    symbol = Column(String(32), nullable=False)
    event_type = Column(String(32), nullable=False)
    detail = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class StrategyRun(Base):
    __tablename__ = "strategy_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), nullable=False)
    cycle = Column(String(32), nullable=False)
    started_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime, nullable=True)
    status = Column(String(16), default="RUNNING")
    candidates = Column(Integer, default=0)
    orders = Column(Integer, default=0)
    errors = Column(Text, nullable=True)


class RiskEvent(Base):
    __tablename__ = "risk_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(32), nullable=True)
    rule = Column(String(64), nullable=False)
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DataQuality(Base):
    __tablename__ = "data_quality"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(32), nullable=False)
    source = Column(String(32), nullable=False)
    ok = Column(Boolean, nullable=False)
    reason = Column(Text, nullable=True)
    checked_at = Column(DateTime, default=datetime.utcnow)


class StrategyConfig(Base):
    __tablename__ = "strategy_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), nullable=False)
    version = Column(String(32), nullable=False)
    params = Column(Text, nullable=True)
    approved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class DailyPlan(Base):
    __tablename__ = "daily_plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(Date, nullable=False, unique=True)
    regime = Column(String(32), nullable=True)
    risk_budget = Column(Numeric(14, 2), nullable=True)
    candidates = Column(JSON, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    strategy = Column(String(64), nullable=False)
    config_hash = Column(String(64), nullable=True)
    data_hash = Column(String(64), nullable=True)
    metrics = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


__all__ = [
    "Base", "SwingTrade", "AgentLog", "DailySnapshot",
    "Order", "OrderEvent", "TradeEvent", "StrategyRun",
    "RiskEvent", "DataQuality", "StrategyConfig", "BacktestRun", "DailyPlan",
]
