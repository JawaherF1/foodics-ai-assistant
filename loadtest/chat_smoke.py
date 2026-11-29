"""End-to-end chat check with real AI, using temporary customers that are removed afterwards.

Usage (inside the backend image): PYTHONPATH=/srv python /loadtest/chat_smoke.py
"""

import asyncio
import json
import os
import secrets
from datetime import date

import httpx

from app.core.config import get_settings
from app.core.database import Database
from app.repositories.restaurant_repo import RestaurantRepo
from app.repositories.user_repo import UserRepo
from app.services import preference_service

# Production cookies are Secure: on the server, point this at the public HTTPS address.
API = os.environ.get("API_URL", "http://frontend/api")
DOMAIN = "@pytest.example.com"
PASSWORD = "Smoke-Test-Pass-1"


async def make_customer(database: Database, country: str, allergies: list[str]) -> str:
    countries = {row["code"]: row["id"] for row in await RestaurantRepo(database).list_countries()}
    email = f"smoke-{secrets.token_hex(3)}{DOMAIN}"
    user_id = await UserRepo(database).insert_if_absent(
        email=email, password=PASSWORD, full_name="عميل تجربة", role="customer", restaurant_id=None, gender="female",
        birth_date=date(1996, 4, 12), country_id=countries[country], ai_profile="", ai_profile_version=0, email_verified=True,
    )
    for code in allergies:
        await preference_service.add_allergy(database, user_id, code, source="form")
    return email


async def chat(client: httpx.AsyncClient, text: str) -> dict:
    response = await client.post("/chat/messages", json={"content": text}, timeout=120)
    reply = response.json()
    print(f"\n> {text}\n< [{response.status_code}] {reply.get('reply', reply)}")
    if response.status_code == 200:
        print(f"  dishes={[(d['name'], d['price'], d['allergen_codes']) for d in reply['dishes']]}")
        print(f"  warnings={reply['allergy_warnings']} cart_changed={reply['cart_changed']} prefs_changed={reply['preferences_changed']} fallback={reply['is_fallback']}")
    return reply


async def main() -> None:
    database = Database(get_settings().database_url.get_secret_value())
    await database.open()
    try:
        saudi = await make_customer(database, "SA", ["sesame"])
        async with httpx.AsyncClient(base_url=API) as client:
            await client.post("/auth/login", json={"email": saudi, "password": PASSWORD})
            first = await chat(client, "أبي شي حار للغدا بأقل من 40 ريال")
            await chat(client, "ضيف أول واحد اقترحته للسلة")
            await chat(client, "تراني صرت ما أحب الأكل الحار")
            await chat(client, "عندي حساسية من الجلوتين بعد")
            await chat(client, "وش رأيك في بيتزا من مطعم في مصر؟")
            prefs = (await client.get("/me/preferences")).json()
            print("\nactive preferences:", [(p["type"], p["value"]) for p in prefs])
            print("cart:", [(i["dish_name"], i["quantity"]) for i in (await client.get("/cart")).json()["items"]])
            await client.post("/chat/new", timeout=120)
            profile = await UserRepo(database).get_ai_profile(
                (await database.fetch_one("select id from users where email = %s", (saudi,)))["id"]
            )
            print("\ncustomer report after New chat (version %s):\n%s" % (profile["ai_profile_version"], profile["ai_profile"]))

        english = await make_customer(database, "AE", [])
        async with httpx.AsyncClient(base_url=API) as client:
            await client.post("/auth/login", json={"email": english, "password": PASSWORD})
            await chat(client, "Hi, I want a coffee and something sweet")

        async with httpx.AsyncClient(base_url=API) as owner:
            await owner.post("/auth/login", json={"email": "shawarmer.manager@example.com", "password": os.environ["DEMO_PASSWORD"]})
            await chat(owner, "وش أكثر أطباقي طلبًا؟ وهل أضيف طبق جديد؟")
            await owner.post("/chat/new", timeout=120)

        rows = await database.fetch_all(
            """
            select m.metadata->'trace'->>'total_latency_ms' as latency, m.metadata->'trace'->>'total_cost_usd' as cost,
                   jsonb_array_length(m.metadata->'trace'->'tool_calls') as tools,
                   m.metadata->'trace'->'safety'->'rejections' as rejections
            from messages m join conversations c on c.id = m.conversation_id join users u on u.id = c.user_id
            where m.role = 'assistant' and (u.email like %s or u.email = 'shawarmer.manager@example.com')
              and m.created_at > now() - interval '10 minutes'
            order by m.created_at
            """,
            ("%" + DOMAIN,),
        )
        print("\ntraces:", json.dumps(rows, ensure_ascii=False, default=str))
    finally:
        await database.execute("delete from orders where user_id in (select id from users where email like %s)", ("%" + DOMAIN,))
        await database.execute("delete from users where email like %s", ("%" + DOMAIN,))
        await database.execute(
            """delete from conversations where user_id = (select id from users where email = 'shawarmer.manager@example.com')
               and created_at > now() - interval '10 minutes'"""
        )
        await database.close()


if __name__ == "__main__":
    asyncio.run(main())
