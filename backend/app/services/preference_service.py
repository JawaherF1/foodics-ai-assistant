from typing import Literal
from uuid import UUID

from app.core.database import Database, Executor
from app.core.errors import AppError
from app.repositories.dish_repo import DishRepo
from app.repositories.preference_repo import PreferenceRepo
from app.schemas.auth import SessionUser
from app.schemas.preferences import Preference, PreferenceType

Source = Literal["chat", "form"]


async def list_active(database: Database, user: SessionUser) -> list[Preference]:
    return [Preference(**row) for row in await PreferenceRepo(database).list_active(user.id)]


async def add_allergy(executor: Executor, user_id: UUID, allergen_code: str, source: Source) -> str:
    """Adds an active allergy (no duplicate). Returns the allergen's display name."""
    allergen = await DishRepo(executor).find_allergen_by_code(allergen_code)
    if allergen is None:
        raise AppError(422, "unknown_allergen", "نوع الحساسية غير معروف.")
    preferences = PreferenceRepo(executor)
    if not await preferences.has_active_allergy(user_id, allergen["id"]):
        await preferences.insert(
            user_id=user_id,
            preference_type="allergy",
            value=allergen["name"],
            allergen_id=allergen["id"],
            ingredient_id=None,
            source=source,
            is_active=True,
        )
    return allergen["name"]


async def save_preference(database: Database, user_id: UUID, preference_type: PreferenceType, value: str) -> None:
    """Never deletes: deactivates the row being replaced, then inserts the new one."""
    if preference_type == "allergy":
        raise AppError(422, "use_add_allergy", "استخدم إضافة الحساسية لأنواع الحساسية.")
    async with database.transaction() as tx:
        preferences = PreferenceRepo(tx)
        await preferences.deactivate_superseded(user_id, preference_type, value)
        await preferences.insert(
            user_id=user_id,
            preference_type=preference_type,
            value=value.strip(),
            allergen_id=None,
            ingredient_id=None,
            source="chat",
            is_active=True,
        )


async def deactivate(database: Database, user: SessionUser, preference_id: UUID) -> None:
    if not await PreferenceRepo(database).deactivate(preference_id, user.id):
        raise AppError(404, "preference_not_found", "التفضيل غير موجود.")
