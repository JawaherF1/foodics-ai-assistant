"""Daily: fetch TikTok trends per country and map them to food topics. Usage: python -m app.jobs.trends"""

import asyncio
import logging

from app.agents.trend_agent import fetch_trends
from app.jobs.runtime import configure_logging, job_runtime


async def _main() -> None:
    async with job_runtime() as runtime:
        inserted = await fetch_trends(runtime.database, runtime.gateway, runtime.llm)
    logging.getLogger(__name__).info("Trends stored per country: %s", inserted)


if __name__ == "__main__":
    configure_logging()
    asyncio.run(_main())
