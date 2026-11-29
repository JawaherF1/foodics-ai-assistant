"""Nightly: rewrite one report per customer segment. Usage: python -m app.jobs.segments"""

import asyncio
import logging

from app.agents.segment_agent import run_segment_learning
from app.jobs.runtime import configure_logging, job_runtime


async def _main() -> None:
    async with job_runtime() as runtime:
        written = await run_segment_learning(runtime.database, runtime.llm)
    logging.getLogger(__name__).info("Segment reports written: %s", written)


if __name__ == "__main__":
    configure_logging()
    asyncio.run(_main())
