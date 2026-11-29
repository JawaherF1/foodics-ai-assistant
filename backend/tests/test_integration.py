"""Integration tests against the real database and the running API (Phase 14 and 15 checklists)."""

import asyncio
import secrets

from app.core.database import Database
from app.repositories.preference_repo import PreferenceRepo
from app.repositories.user_repo import UserRepo
from app.services import preference_service
from tests.conftest import DEMO_PASSWORD, TEST_EMAIL_DOMAIN, CreateCustomer, login, requires_demo_password, requires_stack

pytestmark = requires_stack


async def _first_dish(client, restaurant_index: int = 0) -> dict:
    restaurants = (await client.get("/restaurants")).json()["restaurants"]
    menu = (await client.get(f"/restaurants/{restaurants[restaurant_index]['id']}/menu")).json()
    return menu["categories"][0]["dishes"][0]


async def test_registration_with_otp_and_returning_user(api, database: Database) -> None:
    client = api()
    email = f"pytest-{secrets.token_hex(4)}{TEST_EMAIL_DOMAIN}"
    response = await client.post("/auth/register", json={
        "full_name": "مستخدم جديد", "email": email, "password": "Strong-Pass-1", "gender": "male",
        "birth_date": "1998-03-03", "country_code": "EG", "allergen_codes": ["gluten", "sesame"],
    })
    assert response.status_code == 201, response.text

    blocked = await client.post("/auth/login", json={"email": email, "password": "Strong-Pass-1"})
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "email_not_verified"
    assert (await client.post("/auth/verify-otp", json={"email": email, "code": "000000"})).status_code == 400

    otp = (await UserRepo(database).get_otp_record(email))["otp_code"]
    verified = await client.post("/auth/verify-otp", json={"email": email, "code": otp})
    assert verified.status_code == 200 and verified.json()["country_code"] == "EG"

    returning = api()
    await login(returning, email, "Strong-Pass-1")
    allergies = {p["allergen_code"] for p in (await returning.get("/me/preferences")).json() if p["type"] == "allergy"}
    assert allergies == {"gluten", "sesame"}


async def test_country_isolation(api, create_customer: CreateCustomer) -> None:
    _, saudi_email = await create_customer("SA")
    _, egyptian_email = await create_customer("EG")
    saudi, egyptian = api(), api()
    await login(saudi, saudi_email)
    await login(egyptian, egyptian_email)

    saudi_ids = {r["id"] for r in (await saudi.get("/restaurants")).json()["restaurants"]}
    egyptian_ids = {r["id"] for r in (await egyptian.get("/restaurants")).json()["restaurants"]}
    assert saudi_ids and egyptian_ids and not saudi_ids & egyptian_ids

    egyptian_restaurant = next(iter(egyptian_ids))
    assert (await saudi.get(f"/restaurants/{egyptian_restaurant}/menu")).status_code == 404
    egyptian_dish = await _first_dish(egyptian)
    assert (await saudi.get(f"/dishes/{egyptian_dish['id']}")).status_code == 404
    assert (await saudi.post("/cart/items", json={"dish_id": egyptian_dish["id"]})).status_code == 404
    explore = (await saudi.get("/explore")).json()
    assert explore["dishes"] and all(dish["restaurant_id"] in saudi_ids for dish in explore["dishes"])


async def test_users_data_never_mixes(api, create_customer: CreateCustomer) -> None:
    _, first_email = await create_customer("SA")
    _, second_email = await create_customer("SA")
    first, second = api(), api()
    await login(first, first_email)
    await login(second, second_email)

    dish = await _first_dish(first)
    cart = (await first.post("/cart/items", json={"dish_id": dish["id"]})).json()
    item_id = cart["items"][0]["id"]
    assert (await second.get("/cart")).json()["items"] == []
    assert (await second.patch(f"/cart/items/{item_id}", json={"quantity": 5})).status_code == 404
    assert (await second.delete(f"/cart/items/{item_id}")).status_code == 404
    assert (await first.get("/cart")).json()["items"][0]["quantity"] == 1


async def test_cart_is_single_restaurant_and_hides_the_others(api, create_customer: CreateCustomer) -> None:
    _, email = await create_customer("SA")
    client = api()
    await login(client, email)
    first_dish = await _first_dish(client, 0)
    other_dish = await _first_dish(client, 1)

    await client.post("/cart/items", json={"dish_id": first_dish["id"]})
    conflict = await client.post("/cart/items", json={"dish_id": other_dish["id"]})
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "cart_restaurant_conflict"
    listing = (await client.get("/restaurants")).json()
    assert [r["id"] for r in listing["restaurants"]] == [first_dish["restaurant_id"]]
    assert (await client.get(f"/restaurants/{other_dish['restaurant_id']}/menu")).status_code == 409

    await client.delete("/cart")
    assert len((await client.get("/restaurants")).json()["restaurants"]) > 1


async def test_checkout_snapshots_name_and_price(api, create_customer: CreateCustomer) -> None:
    _, email = await create_customer("SA")
    client = api()
    await login(client, email)
    dish = await _first_dish(client)
    await client.post("/cart/items", json={"dish_id": dish["id"], "quantity": 3})
    placed = (await client.post("/cart/checkout")).json()
    assert float(placed["total"]) == float(dish["price"]) * 3
    order = (await client.get("/orders")).json()[0]
    assert order["items"][0]["dish_name"] == dish["name"]
    assert float(order["items"][0]["unit_price"]) == float(dish["price"])


async def test_allergy_warning_never_blocks_and_adds_removal_note(api, database: Database, create_customer: CreateCustomer) -> None:
    user_id, email = await create_customer("SA")
    await preference_service.add_allergy(database, user_id, "sesame", source="form")
    client = api()
    await login(client, email)
    restaurants = (await client.get("/restaurants")).json()["restaurants"]
    warned = None
    for restaurant in restaurants:
        menu = (await client.get(f"/restaurants/{restaurant['id']}/menu")).json()
        warned = next((d for c in menu["categories"] for d in c["dishes"] if "sesame" in d["allergen_codes"] and d["is_available"]), None)
        if warned:
            break
    assert warned and warned["allergy_warnings"], "seed data should contain a sesame dish in Saudi Arabia"
    cart = await client.post("/cart/items", json={"dish_id": warned["id"]})
    assert cart.status_code == 200
    assert cart.json()["items"][0]["allergy_warnings"]


async def test_preference_update_keeps_history(database: Database, create_customer: CreateCustomer) -> None:
    user_id, _ = await create_customer("KW")
    await preference_service.save_preference(database, user_id, "like", "الأكل الحار")
    await preference_service.save_preference(database, user_id, "dislike", "الأكل الحار")
    await preference_service.save_preference(database, user_id, "budget", "3 دينار")
    await preference_service.save_preference(database, user_id, "budget", "5 دينار")

    active = await PreferenceRepo(database).list_active(user_id)
    assert {(p["type"], p["value"]) for p in active} == {("dislike", "الأكل الحار"), ("budget", "5 دينار")}
    total = await database.fetch_one("select count(*) as rows from user_preferences where user_id = %s", (user_id,))
    assert total["rows"] == 4  # old rows are deactivated, never deleted


async def test_two_simultaneous_orders_on_one_restaurant(api, create_customer: CreateCustomer) -> None:
    clients = []
    for _ in range(2):
        _, email = await create_customer("SA")
        client = api()
        await login(client, email)
        clients.append(client)
    dish = await _first_dish(clients[0])
    for client in clients:
        await client.post("/cart/items", json={"dish_id": dish["id"]})

    results = await asyncio.gather(*(client.post("/cart/checkout") for client in clients))
    assert [r.status_code for r in results] == [200, 200]
    assert results[0].json()["id"] != results[1].json()["id"]


async def test_concurrent_report_saves_do_not_lose_updates(database: Database, create_customer: CreateCustomer) -> None:
    user_id, _ = await create_customer("AE")
    users = UserRepo(database)
    version = (await users.get_ai_profile(user_id))["ai_profile_version"]
    saved = await asyncio.gather(
        users.save_ai_profile(user_id, "تقرير من المحادثة الأولى", version),
        users.save_ai_profile(user_id, "تقرير من المحادثة الثانية", version),
    )
    assert sorted(saved) == [False, True]  # the loser re-reads and merges (conversation_service)
    assert (await users.get_ai_profile(user_id))["ai_profile_version"] == version + 1


async def test_roles_are_enforced(api, create_customer: CreateCustomer) -> None:
    _, email = await create_customer("SA")
    customer = api()
    await login(customer, email)
    assert (await customer.get("/admin/overview")).status_code == 403
    assert (await customer.get("/owner/restaurant")).status_code == 403
    anonymous = api()
    assert (await anonymous.get("/restaurants")).status_code == 401
    assert (await anonymous.get("/explore")).status_code == 401


async def test_logout_revokes_the_session(api, create_customer: CreateCustomer) -> None:
    _, email = await create_customer("SA")
    client = api()
    await login(client, email)
    stolen_cookie = client.cookies.get("foodics_session")
    await client.post("/auth/logout")
    thief = api()
    thief.cookies.set("foodics_session", stolen_cookie)
    assert (await thief.get("/auth/me")).status_code == 401


async def test_cart_quantity_is_capped_in_the_service(database: Database, create_customer: CreateCustomer, api) -> None:
    from app.services import cart_service
    from app.schemas.auth import SessionUser

    user_id, email = await create_customer("SA")
    client = api()
    await login(client, email)
    dish = await _first_dish(client)
    user = SessionUser(**await UserRepo(database).get_session_user(user_id))
    cart = await cart_service.add_item(database, user, dish["id"], 10_000)
    assert cart.items[0].quantity == 50


async def test_first_two_cart_adds_at_the_same_moment(api, create_customer: CreateCustomer) -> None:
    _, email = await create_customer("SA")
    client = api()
    await login(client, email)
    dish = await _first_dish(client)
    results = await asyncio.gather(*(client.post("/cart/items", json={"dish_id": dish["id"]}) for _ in range(2)))
    assert [r.status_code for r in results] == [200, 200]
    assert (await client.get("/cart")).json()["items"][0]["quantity"] == 2


async def test_otp_is_cleared_after_five_wrong_attempts(api, database: Database) -> None:
    client = api()
    email = f"pytest-{secrets.token_hex(4)}{TEST_EMAIL_DOMAIN}"
    await client.post("/auth/register", json={
        "full_name": "تجربة الرمز", "email": email, "password": "Strong-Pass-1", "gender": "female",
        "birth_date": "1999-09-09", "country_code": "SA", "allergen_codes": [],
    })
    statuses = [(await client.post("/auth/verify-otp", json={"email": email, "code": "000000"})).status_code for _ in range(6)]
    assert statuses[:5] == [400] * 5 and statuses[5] == 429
    assert (await UserRepo(database).get_otp_record(email))["otp_code"] is None


@requires_demo_password
async def test_owner_edits_and_deletes_only_unordered_own_dishes(api) -> None:
    owner = api()
    await login(owner, "shawarmer.manager@example.com", DEMO_PASSWORD)
    name = f"طبق اختبار {secrets.token_hex(3)}"
    created = (await owner.post("/owner/dishes", json={
        "name": name, "category_name": "شاورما", "price": "9",
        "ingredients": [{"name": "خبز صاج", "is_removable": False, "allergen_codes": []}],
    })).json()
    dish = next(d for d in created["dishes"] if d["name"] == name)
    try:
        updated = await owner.put(f"/owner/dishes/{dish['id']}", json={
            "name": name, "category_name": "شاورما", "price": "12",
            "ingredients": [{"name": "خبز صاج", "is_removable": False, "allergen_codes": []}],
        })
        assert next(d for d in updated.json()["dishes"] if d["id"] == dish["id"])["price"] == "12.00"
        ordered = next(d for d in created["dishes"] if d["name"] != name)
        blocked = await owner.delete(f"/owner/dishes/{ordered['id']}")
        assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "dish_has_orders"
    finally:
        assert (await owner.delete(f"/owner/dishes/{dish['id']}")).status_code == 200


@requires_demo_password
async def test_admin_creates_restaurant_with_owner_who_can_add_dishes(api) -> None:
    admin = api()
    await login(admin, "admin@example.com", DEMO_PASSWORD)
    cuisine_id = (await admin.get("/admin/cuisines")).json()[0]["id"]
    owner_email = f"pytest-owner-{secrets.token_hex(3)}{TEST_EMAIL_DOMAIN}"
    restaurant_name = f"مطعم اختبار {secrets.token_hex(3)}"
    created = await admin.post("/admin/restaurants", json={
        "name": restaurant_name, "country_code": "KW", "cuisine_id": cuisine_id,
        "owner_name": "صاحب اختبار", "owner_email": owner_email, "owner_password": "Owner-Pass-123",
    })
    assert created.status_code == 201, created.text
    restaurant = next(r for r in created.json() if r["name"] == restaurant_name)
    assert restaurant["owner_emails"] == [owner_email]
    try:
        owner = api()
        await login(owner, owner_email, "Owner-Pass-123")
        mine = (await owner.get("/owner/restaurant")).json()
        assert mine["name"] == restaurant_name and mine["country_code"] == "KW"
        added = await owner.post("/owner/dishes", json={
            "name": "طبق أول", "category_name": "رئيسي", "price": "2.5",
            "ingredients": [{"name": "خبز صاج", "is_removable": False, "allergen_codes": []}],
        })
        assert added.status_code == 201 and len(added.json()["dishes"]) == 1
        duplicate = await admin.post("/admin/restaurants", json={
            "name": restaurant_name + " 2", "country_code": "KW", "cuisine_id": cuisine_id,
            "owner_name": "آخر", "owner_email": owner_email, "owner_password": "Owner-Pass-123",
        })
        assert duplicate.status_code == 409
    finally:
        assert (await admin.delete(f"/admin/restaurants/{restaurant['id']}")).status_code == 200
    gone = api()
    assert (await gone.post("/auth/login", json={"email": owner_email, "password": "Owner-Pass-123"})).status_code == 401
