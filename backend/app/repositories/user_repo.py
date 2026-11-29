from datetime import date, datetime
from uuid import UUID

from app.core.database import Executor, Row


class UserRepo:
    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def insert_if_absent(
        self,
        *,
        email: str,
        password: str,
        full_name: str,
        role: str,
        restaurant_id: UUID | None,
        gender: str | None,
        birth_date: date | None,
        country_id: UUID | None,
        ai_profile: str,
        ai_profile_version: int,
        email_verified: bool,
    ) -> UUID | None:
        """Returns the new user's id, or None when the email already exists (the row is left untouched)."""
        row = await self._executor.fetch_one(
            """
            insert into users (email, password, full_name, role, restaurant_id, gender, birth_date,
                               country_id, ai_profile, ai_profile_version, email_verified)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            on conflict (email) do nothing
            returning id
            """,
            (
                email,
                password,
                full_name,
                role,
                restaurant_id,
                gender,
                birth_date,
                country_id,
                ai_profile,
                ai_profile_version,
                email_verified,
            ),
        )
        return row["id"] if row else None

    async def get_login_record(self, email: str) -> Row | None:
        return await self._executor.fetch_one(
            "select id, password, email_verified from users where email = %s",
            (email,),
        )

    async def get_session_user(self, user_id: UUID) -> Row | None:
        return await self._executor.fetch_one(
            """
            select u.id, u.email, u.full_name, u.role, u.restaurant_id, u.gender, u.birth_date,
                   u.country_id, c.code as country_code, c.name as country_name, c.currency
            from users u
            left join countries c on c.id = u.country_id
            where u.id = %s and u.email_verified
            """,
            (user_id,),
        )

    async def email_exists(self, email: str) -> bool:
        row = await self._executor.fetch_one("select 1 as found from users where email = %s", (email,))
        return row is not None

    async def create_customer(
        self,
        *,
        email: str,
        password: str,
        full_name: str,
        gender: str,
        birth_date: date,
        country_id: UUID,
    ) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into users (email, password, full_name, role, gender, birth_date, country_id, email_verified)
            values (%s, %s, %s, 'customer', %s, %s, %s, false)
            returning id
            """,
            (email, password, full_name, gender, birth_date, country_id),
        )
        return row["id"]

    async def create_restaurant_owner(
        self, *, email: str, password: str, full_name: str, restaurant_id: UUID, country_id: UUID
    ) -> UUID:
        row = await self._executor.fetch_one(
            """
            insert into users (email, password, full_name, role, restaurant_id, country_id, email_verified)
            values (%s, %s, %s, 'restaurant', %s, %s, true)
            returning id
            """,
            (email, password, full_name, restaurant_id, country_id),
        )
        return row["id"]

    async def set_otp(self, user_id: UUID, otp_code: str | None, expires_at: datetime | None) -> None:
        await self._executor.execute(
            "update users set otp_code = %s, otp_expires_at = %s where id = %s",
            (otp_code, expires_at, user_id),
        )

    async def get_otp_record(self, email: str) -> Row | None:
        return await self._executor.fetch_one(
            "select id, full_name, otp_code, otp_expires_at, email_verified from users where email = %s",
            (email,),
        )

    async def mark_email_verified(self, user_id: UUID) -> None:
        await self._executor.execute(
            "update users set email_verified = true, otp_code = null, otp_expires_at = null where id = %s",
            (user_id,),
        )

    async def get_ai_profile(self, user_id: UUID) -> Row | None:
        return await self._executor.fetch_one(
            "select ai_profile, ai_profile_version from users where id = %s",
            (user_id,),
        )

    async def save_ai_profile(self, user_id: UUID, ai_profile: str, expected_version: int) -> bool:
        """Optimistic locking: saves only if nobody saved since expected_version was read."""
        updated_rows = await self._executor.execute(
            """
            update users set ai_profile = %s, ai_profile_version = ai_profile_version + 1
            where id = %s and ai_profile_version = %s
            """,
            (ai_profile, user_id, expected_version),
        )
        return updated_rows == 1
