"""Integration fixtures: the real database and the running API. Test users use @pytest.example.com and are
removed after each test."""

import os
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import date
from uuid import UUID

import httpx
import pytest

from app.core.config import SECRETS_DIR, get_settings
from app.core.database import Database
from app.repositories.restaurant_repo import RestaurantRepo
from app.repositories.user_repo import UserRepo

API_URL = os.environ.get("API_URL", "http://backend:8000")
# Password of the seeded demo admin and restaurant owner; never stored in the repository.
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "")
TEST_EMAIL_DOMAIN = "@pytest.example.com"
TEST_PASSWORD = "Test-Password-123"

requires_stack = pytest.mark.skipif(
    not (SECRETS_DIR / "database_url").is_file(), reason="integration tests run inside the compose network"
)
requires_demo_password = pytest.mark.skipif(not DEMO_PASSWORD, reason="set DEMO_PASSWORD to log in as the demo admin/owner")


@pytest.fixture
async def database() -> AsyncIterator[Database]:
    db = Database(get_settings().database_url.get_secret_value())
    await db.open()
    yield db
    pattern = "%" + TEST_EMAIL_DOMAIN
    await db.execute("delete from orders where user_id in (select id from users where email like %s)", (pattern,))
    await db.execute("delete from users where email like %s", (pattern,))
    await db.close()


CreateCustomer = Callable[..., Awaitable[tuple[UUID, str]]]


@pytest.fixture
def create_customer(database: Database) -> CreateCustomer:
    async def create(country_code: str = "SA", gender: str = "female", birth_date: date = date(1995, 5, 5)) -> tuple[UUID, str]:
        countries = {row["code"]: row["id"] for row in await RestaurantRepo(database).list_countries()}
        email = f"pytest-{secrets.token_hex(4)}{TEST_EMAIL_DOMAIN}"
        user_id = await UserRepo(database).insert_if_absent(
            email=email, password=TEST_PASSWORD, full_name="عميل اختبار", role="customer", restaurant_id=None,
            gender=gender, birth_date=birth_date, country_id=countries[country_code], ai_profile="",
            ai_profile_version=0, email_verified=True,
        )
        return user_id, email

    return create


@pytest.fixture
async def api() -> AsyncIterator[Callable[[], httpx.AsyncClient]]:
    clients: list[httpx.AsyncClient] = []

    def new_client() -> httpx.AsyncClient:
        client = httpx.AsyncClient(base_url=API_URL, timeout=30)
        clients.append(client)
        return client

    yield new_client
    for client in clients:
        await client.aclose()


async def login(client: httpx.AsyncClient, email: str, password: str = TEST_PASSWORD) -> None:
    response = await client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
