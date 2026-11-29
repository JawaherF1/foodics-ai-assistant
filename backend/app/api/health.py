from fastapi import APIRouter, Request

from app.schemas.health import HealthResponse
from app.services.health import check_health

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    return await check_health(request.app.state.database)
