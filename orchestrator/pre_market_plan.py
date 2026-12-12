"""Pre-market plan engine (Phase D)."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
import json

from database.db import get_session
from database.models import DailyPlan
from config.watchlist import WATCHLIST, SECTOR_MAPPING
from skills.market_regime_skill import determine_market_regime


class PreMarketPlan:
    def __init__(self):
        pass

    def generate(self, d: date, universe: List[tuple], regime_params: Any,
                candidates: List[Dict[str, Any]], risk_budget: float, notes: str = "") -> Dict[str, Any]:
        plan = {
            "date": d.isoformat(),
            "regime": getattr(regime_params, "regime", "UNKNOWN").value if hasattr(getattr(regime_params, "regime", None), "value") else str(getattr(regime_params, "regime", "UNKNOWN")),
            "risk_budget": risk_budget,
            "candidates": candidates,
            "notes": notes,
        }
        # persist (idempotent per date)
        try:
            with get_session() as s:
                existing = s.query(DailyPlan).filter(DailyPlan.date == d).first()
                if existing:
                    existing.regime = plan["regime"]
                    existing.risk_budget = risk_budget
                    existing.candidates = candidates
                    existing.notes = notes
                else:
                    s.add(DailyPlan(date=d, regime=plan["regime"], risk_budget=risk_budget,
                                    candidates=candidates, notes=notes))
                s.commit()
        except Exception:
            pass
        return plan

    def get_today(self) -> Optional[Dict[str, Any]]:
        try:
            with get_session() as s:
                row = s.query(DailyPlan).filter(DailyPlan.date == date.today()).first()
                if not row:
                    return None
                return {"date": row.date.isoformat(), "regime": row.regime,
                        "risk_budget": float(row.risk_budget) if row.risk_budget is not None else 0.0,
                        "candidates": row.candidates, "notes": row.notes}
        except Exception:
            return None
