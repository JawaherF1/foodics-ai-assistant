"""Daily: one query so the Supabase free tier does not pause the project. Usage: python -m app.jobs.keep_alive"""

import asyncio
import logging
import sys

from app.jobs.runtime import configure_logging, job_runtime


async def _main() -> bool:
    async with job_runtime() as runtime:
        return await runtime.database.ping()


if __name__ == "__main__":
    configure_logging()
    is_alive = asyncio.run(_main())
    logging.getLogger(__name__).info("Database reachable: %s", is_alive)
    sys.exit(0 if is_alive else 1)
