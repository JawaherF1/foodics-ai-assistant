"""Shared setup for command-line jobs: the same Database, gateway and LLM clients as the API."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from app.core.config import get_settings
from app.core.database import Database
from app.core.gateway import GatewayClient
from app.core.llm import LLMClient


@dataclass
class JobRuntime:
    database: Database
    gateway: GatewayClient
    llm: LLMClient


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def job_runtime() -> AsyncIterator[JobRuntime]:
    settings = get_settings()
    runtime = JobRuntime(
        database=Database(settings.database_url.get_secret_value()),
        gateway=GatewayClient(settings.gateway_url),
        llm=LLMClient(settings.gateway_url),
    )
    await runtime.database.open()
    try:
        yield runtime
    finally:
        await runtime.llm.close()
        await runtime.gateway.close()
        await runtime.database.close()
