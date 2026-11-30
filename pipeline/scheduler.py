"""Optional: run the pipeline once a day at RUN_HOUR:RUN_MINUTE in TIMEZONE (default 07:00 Asia/Kolkata).

    python -m pipeline.scheduler
"""
from __future__ import annotations

import asyncio
import logging
import sys
from datetime import datetime

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import load_settings, setup_logging
from .run import print_summary, run_pipeline

log = logging.getLogger("7am.scheduler")


def job() -> None:
    try:
        stats = asyncio.run(run_pipeline(load_settings(), samples=0, quiet=True))
        print_summary(stats)
    except Exception:  # keep the scheduler alive for tomorrow
        log.exception("Scheduled run failed")


def build_scheduler() -> tuple[BlockingScheduler, CronTrigger]:
    settings = load_settings()
    trigger = CronTrigger(hour=settings.run_hour, minute=settings.run_minute, timezone=settings.timezone)
    sched = BlockingScheduler(timezone=settings.timezone)
    sched.add_job(job, trigger, id="daily-edition", name="7AM Edition daily run", coalesce=True,
                  max_instances=1, misfire_grace_time=3 * 3600, replace_existing=True)
    return sched, trigger


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    settings = load_settings()
    setup_logging(settings)
    sched, trigger = build_scheduler()
    nxt = trigger.get_next_fire_time(None, datetime.now(trigger.timezone))
    log.info("Daily run at %02d:%02d %s (next %s)", settings.run_hour, settings.run_minute, settings.timezone,
             nxt.isoformat() if nxt else "?")
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
