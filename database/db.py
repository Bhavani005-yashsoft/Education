"""Database connection pool and CRUD helpers."""

import os
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.models import Base

DATABASE_URL = os.getenv("DATABASE_URL") or os.getenv("MYSQL_URI") or "sqlite:///./agent.db"

engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)


def init_db():
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_session():
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_trades(status=None):
    from database.models import SwingTrade
    with get_session() as s:
        q = s.query(SwingTrade)
        if status:
            q = q.filter(SwingTrade.status == status)
        rows = q.all()
        # detach
        for r in rows:
            s.expunge(r)
        return rows


def get_logs(limit=100):
    from database.models import AgentLog
    with get_session() as s:
        rows = s.query(AgentLog).order_by(AgentLog.timestamp.desc()).limit(limit).all()
        for r in rows:
            s.expunge(r)
        return rows


def get_snapshots(limit=30):
    from database.models import DailySnapshot
    with get_session() as s:
        rows = s.query(DailySnapshot).order_by(DailySnapshot.date.desc()).limit(limit).all()
        for r in rows:
            s.expunge(r)
        return rows


__all__ = ["engine", "SessionLocal", "init_db", "get_session", "get_trades", "get_logs", "get_snapshots", "DATABASE_URL"]
