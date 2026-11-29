from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.auth import get_database, require_role
from app.core.database import Database
from app.schemas.auth import SessionUser
from app.schemas.preferences import AddAllergyRequest, Preference
from app.services import preference_service

router = APIRouter(prefix="/me/preferences", tags=["preferences"])
customer = require_role("customer")


@router.get("", response_model=list[Preference])
async def list_preferences(user: SessionUser = Depends(customer), database: Database = Depends(get_database)) -> list[Preference]:
    return await preference_service.list_active(database, user)


@router.post("/allergies", response_model=list[Preference])
async def add_allergy(
    body: AddAllergyRequest, user: SessionUser = Depends(customer), database: Database = Depends(get_database)
) -> list[Preference]:
    await preference_service.add_allergy(database, user.id, body.allergen_code, source="form")
    return await preference_service.list_active(database, user)


@router.post("/{preference_id}/deactivate", response_model=list[Preference])
async def deactivate(
    preference_id: UUID, user: SessionUser = Depends(customer), database: Database = Depends(get_database)
) -> list[Preference]:
    await preference_service.deactivate(database, user, preference_id)
    return await preference_service.list_active(database, user)
