from fastapi import APIRouter, Depends, Request

from app.core.auth import get_database, require_role
from app.core.database import Database
from app.core.errors import AppError
from app.schemas.auth import SessionUser
from app.schemas.chat import ChatHistory, ChatMessageRequest, ChatReply
from app.services import conversation_service

router = APIRouter(prefix="/chat", tags=["chat"])
chat_user = require_role("customer", "restaurant")


@router.post("/messages", response_model=ChatReply)
async def send_message(
    body: ChatMessageRequest,
    request: Request,
    user: SessionUser = Depends(chat_user),
    database: Database = Depends(get_database),
) -> ChatReply:
    if not request.app.state.chat_rate_limiter.allow(str(user.id)):
        raise AppError(429, "rate_limited", "رسائل كثيرة خلال دقيقة. انتظر قليلًا ثم حاول.")
    return await conversation_service.send_message(
        database, request.app.state.llm, user, body.content.strip(), body.restaurant_id
    )


@router.get("/current", response_model=ChatHistory)
async def current(user: SessionUser = Depends(chat_user), database: Database = Depends(get_database)) -> ChatHistory:
    return await conversation_service.get_open_history(database, user)


@router.post("/new", response_model=ChatHistory)
async def new_chat(
    request: Request, user: SessionUser = Depends(chat_user), database: Database = Depends(get_database)
) -> ChatHistory:
    await conversation_service.close_open_conversation(database, request.app.state.llm, user)
    return ChatHistory(conversation_id=None, messages=[])
