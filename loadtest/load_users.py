"""Create or remove the load-test customers (@load.example.com). Runs inside the backend image.

Usage: python /loadtest/load_users.py create 50 | delete
"""

import asyncio
import os
import sys
from datetime import date

from app.core.config import get_settings
from app.core.database import Database
from app.repositories.restaurant_repo import RestaurantRepo
from app.repositories.user_repo import UserRepo

DOMAIN = "@load.example.com"
# Temporary load-test users get their password from the environment.
PASSWORD = os.environ["LOAD_TEST_PASSWORD"]
COUNTRIES = ("SA", "EG", "KW", "AE")


async def main(action: str, count: int) -> None:
    database = Database(get_settings().database_url.get_secret_value())
    await database.open()
    try:
        if action == "create":
            countries = {row["code"]: row["id"] for row in await RestaurantRepo(database).list_countries()}
            for index in range(count):
                await UserRepo(database).insert_if_absent(
                    email=f"load-{index:03d}{DOMAIN}", password=PASSWORD, full_name=f"حمل {index}", role="customer",
                    restaurant_id=None, gender="female" if index % 2 else "male", birth_date=date(1990 + index % 15, 1, 1),
                    country_id=countries[COUNTRIES[index % len(COUNTRIES)]], ai_profile="", ai_profile_version=0,
                    email_verified=True,
                )
        else:
            pattern = "%" + DOMAIN
            await database.execute("delete from orders where user_id in (select id from users where email like %s)", (pattern,))
            await database.execute("delete from users where email like %s", (pattern,))
        row = await database.fetch_one("select count(*) as users from users where email like %s", ("%" + DOMAIN,))
        print(f"{action}: {row['users']} load-test users now exist")
    finally:
        await database.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0))
