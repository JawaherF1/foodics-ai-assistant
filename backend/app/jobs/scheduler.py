"""Runs the periodic jobs (the cron of this deployment). Usage: python -m app.jobs.scheduler

All times are UTC. Each job runs in its own process, so a failing job never stops the scheduler.
"""

import asyncio
import logging
import sys
from dataclasses import dataclass
from datetime import date, datetime, timezone

from app.jobs.runtime import configure_logging

logger = logging.getLogger(__name__)

CHECK_EVERY_SECONDS = 60
# Jobs start only in the first minutes of their hour, so restarting the scheduler later in that hour
# does not run them a second time.
START_WINDOW_MINUTES = 5


@dataclass(frozen=True)
class ScheduledJob:
    module: str
    hour: int
    weekday: int | None = None  # Monday = 0; None = every day


SCHEDULE = (
    ScheduledJob("app.jobs.segments", hour=1),
    ScheduledJob("app.jobs.trends", hour=3),
    ScheduledJob("app.jobs.keep_alive", hour=6),
    ScheduledJob("app.jobs.manager_cycle", hour=2, weekday=6),
)


async def _run(job: ScheduledJob) -> None:
    logger.info("Starting %s", job.module)
    process = await asyncio.create_subprocess_exec(sys.executable, "-m", job.module)
    exit_code = await process.wait()
    logger.log(logging.INFO if exit_code == 0 else logging.ERROR, "%s finished with exit code %d", job.module, exit_code)


async def main() -> None:
    last_run: dict[str, date] = {}
    while True:
        now = datetime.now(timezone.utc)
        for job in SCHEDULE:
            is_due = (
                now.hour == job.hour
                and now.minute < START_WINDOW_MINUTES
                and (job.weekday is None or now.weekday() == job.weekday)
            )
            if is_due and last_run.get(job.module) != now.date():
                last_run[job.module] = now.date()
                asyncio.create_task(_run(job))
        await asyncio.sleep(CHECK_EVERY_SECONDS)


if __name__ == "__main__":
    configure_logging()
    logger.info("Scheduler started: %s", ", ".join(f"{job.module}@{job.hour:02d}:00" for job in SCHEDULE))
    asyncio.run(main())
