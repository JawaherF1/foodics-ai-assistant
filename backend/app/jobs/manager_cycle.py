"""Weekly (and on demand): one manager cycle. Usage: python -m app.jobs.manager_cycle"""

import asyncio
import logging
from pathlib import Path

from app.agents.manager_agent import HISTORY_DIR, run_cycle
from app.core.prompt_store import PromptStore
from app.jobs.runtime import configure_logging, job_runtime

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


async def _main() -> None:
    store = PromptStore(PROMPTS_DIR, HISTORY_DIR)
    await store.ensure_initialized()
    async with job_runtime() as runtime:
        report = await run_cycle(runtime.database, runtime.llm, store)
    logging.getLogger(__name__).info("Decision: %s | cost %s USD | report %s", report["decision"], report["cost_usd"], report["report_id"])


if __name__ == "__main__":
    configure_logging()
    asyncio.run(_main())
