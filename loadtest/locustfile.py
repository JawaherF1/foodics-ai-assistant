"""Load test: ~50 concurrent customers browsing, using the cart and (with LOAD_CHAT=1) chatting.

Run (see README): users are created first with load_users.py and removed afterwards.
"""

import itertools
import os
import random

from locust import HttpUser, between, task

USER_COUNT = int(os.environ.get("LOAD_USER_COUNT", "50"))
# Temporary load-test users get their password from the environment.
PASSWORD = os.environ["LOAD_TEST_PASSWORD"]
CHAT_ENABLED = os.environ.get("LOAD_CHAT") == "1"
CHAT_MESSAGES = ("أبي شي حار", "عندك أطباق نباتية؟", "وش أرخص وجبة؟", "I want a burger", "اقترح لي حلا")
_user_numbers = itertools.cycle(range(USER_COUNT))


class Customer(HttpUser):
    wait_time = between(1, 3)

    def on_start(self) -> None:
        email = f"load-{next(_user_numbers):03d}@load.example.com"
        self.client.post("/api/auth/login", json={"email": email, "password": PASSWORD}, name="login")
        restaurants = self.client.get("/api/restaurants", name="restaurants").json().get("restaurants", [])
        self.restaurant_ids = [restaurant["id"] for restaurant in restaurants]

    @task(4)
    def browse_menu(self) -> None:
        if self.restaurant_ids:
            self.client.get(f"/api/restaurants/{random.choice(self.restaurant_ids)}/menu", name="menu")

    @task(2)
    def explore(self) -> None:
        self.client.get("/api/explore", name="explore")

    @task(2)
    def cart_round_trip(self) -> None:
        if not self.restaurant_ids:
            return
        menu = self.client.get(f"/api/restaurants/{self.restaurant_ids[0]}/menu", name="menu").json()
        dishes = [dish for category in menu.get("categories", []) for dish in category["dishes"] if dish["is_available"]]
        if dishes:
            self.client.post("/api/cart/items", json={"dish_id": random.choice(dishes)["id"]}, name="cart add")
            self.client.get("/api/cart", name="cart")
            self.client.delete("/api/cart", name="cart clear")

    @task(3)
    def chat(self) -> None:
        if CHAT_ENABLED:
            self.client.post("/api/chat/messages", json={"content": random.choice(CHAT_MESSAGES)}, name="chat message")
