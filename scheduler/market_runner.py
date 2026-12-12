"""Market runner - APScheduler jobs synced to IST."""

import os
from datetime import datetime, time
from typing import Any, Callable, Dict, List, Optional

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    from backports.zoneinfo import ZoneInfo  # type: ignore

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

IST = ZoneInfo("Asia/Kolkata")


class MarketRunner:
    """Schedules pre-market, watchdog, EOD scan, and post-market jobs in IST."""

    def __init__(
        self,
        pre_market: Optional[Callable[[], Any]] = None,
        watchdog: Optional[Callable[[], Any]] = None,
        eod_scan: Optional[Callable[[], Any]] = None,
        post_market: Optional[Callable[[], Any]] = None,
        scheduler: Optional[BackgroundScheduler] = None,
    ):
        self.pre_market = pre_market or (lambda: None)
        self.watchdog = watchdog or (lambda: None)
        self.eod_scan = eod_scan or (lambda: None)
        self.post_market = post_market or (lambda: None)
        self.scheduler = scheduler or BackgroundScheduler(timezone=IST)
        self._started = False

    def _run_watchdog(self):
        now = datetime.now(IST).time()
        if time(9, 15) <= now <= time(15, 15):
            return self.watchdog()
        return {"status": "skipped_outside_market_window"}

    def setup(self):
        weekdays = "mon-fri"
        # 08:45 AM pre-market
        self.scheduler.add_job(self.pre_market, CronTrigger(day_of_week=weekdays, hour=8, minute=45, timezone=IST), id="pre_market", replace_existing=True)
        # Watchdog every 3 min, guarded to 09:15-15:15
        self.scheduler.add_job(self._run_watchdog, CronTrigger(day_of_week=weekdays, minute="*/3", hour="9-15", timezone=IST), id="watchdog", replace_existing=True)
        # 03:15 PM EOD scan
        self.scheduler.add_job(self.eod_scan, CronTrigger(day_of_week=weekdays, hour=15, minute=15, timezone=IST), id="eod_scan", replace_existing=True)
        # 03:45 PM post-market
        self.scheduler.add_job(self.post_market, CronTrigger(day_of_week=weekdays, hour=15, minute=45, timezone=IST), id="post_market", replace_existing=True)
        return self

    def start(self):
        if not self._started:
            if not self.scheduler.get_jobs():
                self.setup()
            self.scheduler.start()
            self._started = True
        return self

    def stop(self):
        if self._started:
            self.scheduler.shutdown(wait=False)
            self._started = False
        return self

    def run_now(self, job_id: str):
        mapping = {
            "pre_market": self.pre_market,
            "watchdog": self.watchdog,
            "eod_scan": self.eod_scan,
            "post_market": self.post_market,
        }
        fn = mapping.get(job_id)
        if fn is None:
            raise ValueError(f"Unknown job: {job_id}")
        return fn()


def start_scheduler(runner: Optional[MarketRunner] = None) -> MarketRunner:
    r = runner or build_default_runner()
    r.start()
    return r


def build_default_runner() -> MarketRunner:
    """Build a runner wired to the orchestrator cycles."""
    try:
        from orchestrator.cycles import Cycles
        from orchestrator.engine import Engine
        cycles = Cycles()
        engine = Engine()
    except Exception as e:
        cycles = None
        engine = None
        _err = e

    def pre_market():
        if cycles is None:
            return {"status": "error", "error": str(_err)}
        return engine.run_cycle("pre_market", lambda rid: cycles.pre_market(rid))

    def watchdog():
        if cycles is None:
            return {"status": "error", "error": str(_err)}
        return engine.run_cycle("watchdog", lambda rid: cycles.watchdog(rid))

    def eod_scan():
        if cycles is None:
            return {"status": "error", "error": str(_err)}
        return engine.run_cycle("eod_scan", lambda rid: cycles.eod_scan(rid))

    def post_market():
        if cycles is None:
            return {"status": "error", "error": str(_err)}
        return engine.run_cycle("post_market", lambda rid: cycles.post_market(rid))

    return MarketRunner(pre_market=pre_market, watchdog=watchdog, eod_scan=eod_scan, post_market=post_market).setup()


__all__ = ["MarketRunner", "build_default_runner", "IST"]
