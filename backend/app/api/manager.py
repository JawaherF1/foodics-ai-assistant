import asyncio
import logging
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.agents import manager_agent
from app.core.auth import get_database, require_role
from app.core.database import Database
from app.core.errors import AppError
from app.schemas.auth import SessionUser
from app.schemas.chat import ChatHistory
from app.services import manager_chat_service

logger = logging.getLogger(__name__)
admin = require_role("admin")
router = APIRouter(prefix="/admin/manager", tags=["manager"], dependencies=[Depends(admin)])


class ManagerChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class ManagerStatus(BaseModel):
    is_running: bool
    last_decision: str | None


@router.get("/results")
async def results() -> list[dict[str, str]]:
    return manager_agent.read_results()


@router.get("/reports")
async def reports() -> list[dict[str, Any]]:
    return manager_agent.list_reports()


@router.get("/status", response_model=ManagerStatus)
async def status(request: Request) -> ManagerStatus:
    return ManagerStatus(is_running=request.app.state.manager_lock.locked(), last_decision=request.app.state.manager_last_decision)


@router.post("/run", response_model=ManagerStatus, status_code=202)
async def run_now(request: Request) -> ManagerStatus:
    state = request.app.state
    if state.manager_lock.locked():
        raise AppError(409, "manager_running", "دورة المدير تعمل الآن.")

    async def run_in_background() -> None:
        async with state.manager_lock:
            try:
                report = await manager_agent.run_cycle(state.database, state.llm, state.prompt_store)
                state.manager_last_decision = report["decision"]
            except Exception:
                logger.exception("Manager cycle crashed")
                state.manager_last_decision = "crashed (see logs)"

    state.manager_task = asyncio.create_task(run_in_background())
    await asyncio.sleep(0)
    return ManagerStatus(is_running=True, last_decision=state.manager_last_decision)


@router.get("/chat", response_model=ChatHistory)
async def chat_history(user: SessionUser = Depends(admin), database: Database = Depends(get_database)) -> ChatHistory:
    return await manager_chat_service.history_for(database, user)


@router.post("/chat", response_model=ChatHistory)
async def chat(
    body: ManagerChatRequest, request: Request, user: SessionUser = Depends(admin), database: Database = Depends(get_database)
) -> ChatHistory:
    return await manager_chat_service.send(database, request.app.state.llm, user, body.content.strip())


@router.post("/chat/new", response_model=ChatHistory)
async def chat_new(user: SessionUser = Depends(admin), database: Database = Depends(get_database)) -> ChatHistory:
    return await manager_chat_service.new_chat(database, user)
