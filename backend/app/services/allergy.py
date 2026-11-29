from app.core.database import Executor, Row
from app.repositories.preference_repo import PreferenceRepo
from app.schemas.auth import SessionUser


class AllergyProfile:
    """The customer's active allergens, used to warn (never block) on dishes."""

    def __init__(self, active_allergens: dict[str, str]) -> None:
        self._names_by_code = active_allergens

    @property
    def codes(self) -> set[str]:
        return set(self._names_by_code)

    def warnings_for(self, dish_allergen_codes: list[str]) -> list[str]:
        return [self._names_by_code[code] for code in dish_allergen_codes if code in self._names_by_code]


async def load_allergy_profile(executor: Executor, user: SessionUser) -> AllergyProfile:
    if user.role != "customer":
        return AllergyProfile({})
    preferences: list[Row] = await PreferenceRepo(executor).list_active(user.id)
    return AllergyProfile(
        {row["allergen_code"]: row["allergen_name"] for row in preferences if row["type"] == "allergy" and row["allergen_code"]}
    )
