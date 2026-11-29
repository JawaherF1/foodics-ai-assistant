from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.core.auth import get_database, require_role
from app.core.database import Database
from app.schemas.auth import SessionUser
from app.schemas.catalog import ExplorePage
from app.services import explore_service

router = APIRouter(prefix="/explore", tags=["explore"])
customer = require_role("customer")


@router.get("", response_model=ExplorePage)
async def explore(
    request: Request,
    offset: int = Query(default=0, ge=0, le=1000),
    limit: int = Query(default=18, ge=1, le=60),
    user: SessionUser = Depends(customer),
    database: Database = Depends(get_database),
) -> ExplorePage:
    return await explore_service.get_explore_page(database, request.app.state.llm, user, offset, limit)


@router.post("/{dish_id}/reject", status_code=204)
async def reject(dish_id: UUID, user: SessionUser = Depends(customer), database: Database = Depends(get_database)) -> None:
    await explore_service.reject_suggestion(database, user, dish_id)
