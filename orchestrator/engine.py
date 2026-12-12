"""Orchestrator engine."""

import uuid
from datetime import datetime
from typing import Any, Callable, Dict, Optional

from core.kill_switch import is_killed
from database.db import get_session
from database.models import StrategyRun


class Engine:
    def __init__(self):
        self.lock = __import__("orchestrator.locks", fromlist=["JobLock"]).JobLock()

    def run_cycle(self, name: str, fn: Callable[[], Any]) -> Dict[str, Any]:
        run_id = uuid.uuid4().hex[:12]
        started = datetime.utcnow()
        run_row = None
        try:
            with get_session() as s:
                run_row = StrategyRun(run_id=run_id, cycle=name, started_at=started, status="RUNNING")
                s.add(run_row)
                s.commit()
        except Exception:
            pass
        acquired = self.lock.acquire(blocking=False)
        if not acquired:
            return {"run_id": run_id, "status": "skipped_locked"}
        try:
            result = fn(run_id)
            status = "OK"
            errors = None
            candidates = 0
            orders = 0
            if isinstance(result, dict):
                candidates = int(result.get("candidates", 0) or 0)
                orders = int(result.get("orders", 0) or 0)
                if result.get("error"):
                    status = "ERROR"
                    errors = str(result.get("error"))
            self._finish(run_id, status, candidates, orders, errors)
            return {"run_id": run_id, "status": status, "result": result}
        except Exception as e:
            self._finish(run_id, "ERROR", 0, 0, str(e))
            return {"run_id": run_id, "status": "ERROR", "error": str(e)}
        finally:
            self.lock.release()

    def _finish(self, run_id, status, candidates, orders, errors):
        try:
            with get_session() as s:
                row = s.query(StrategyRun).filter(StrategyRun.run_id == run_id).first()
                if row:
                    row.status = status
                    row.finished_at = datetime.utcnow()
                    row.candidates = candidates
                    row.orders = orders
                    row.errors = errors
                    s.commit()
        except Exception:
            pass
