import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.api import admin, auth, cart, catalog, chat, explore, health, manager, owner, preferences
from app.core.config import get_settings
from app.core.database import Database
from app.core.errors import register_error_handlers
from app.core.gateway import GatewayClient
from app.core.llm import LLMClient
from app.core.prompt_store import PromptStore
from app.core.rate_limit import SlidingWindowRateLimiter
from app.agents.manager_agent import HISTORY_DIR, PROMPTS_DIR
from app.services.conversation_service import close_idle_conversations

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

IDLE_SWEEP_SECONDS = 300


async def _sweep_idle_conversations(app: FastAPI) -> None:
    while True:
        await asyncio.sleep(IDLE_SWEEP_SECONDS)
        try:
            closed = await close_idle_conversations(app.state.database, app.state.llm)
            if closed:
                logger.info("Closed %d idle conversations", closed)
        except Exception:
            logger.exception("Idle conversation sweep failed")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.database = Database(settings.database_url.get_secret_value())
    await app.state.database.open()
    app.state.gateway = GatewayClient(settings.gateway_url)
    app.state.llm = LLMClient(settings.gateway_url)
    app.state.chat_rate_limiter = SlidingWindowRateLimiter(settings.chat_messages_per_minute, 60)
    app.state.prompt_store = PromptStore(PROMPTS_DIR, HISTORY_DIR)
    await app.state.prompt_store.ensure_initialized()
    app.state.manager_lock = asyncio.Lock()
    app.state.manager_last_decision = None
    app.state.background_tasks = set()
    sweeper = asyncio.create_task(_sweep_idle_conversations(app))
    try:
        yield
    finally:
        sweeper.cancel()
        with suppress(asyncio.CancelledError):
            await sweeper
        await app.state.llm.close()
        await app.state.gateway.close()
        await app.state.database.close()


app = FastAPI(title="Foodics AI Assistant", lifespan=lifespan)
register_error_handlers(app)
for router in (
    health.router,
    auth.router,
    catalog.public_router,
    catalog.router,
    cart.router,
    preferences.router,
    chat.router,
    explore.router,
    owner.router,
    admin.router,
    manager.router,
):
    app.include_router(router)
