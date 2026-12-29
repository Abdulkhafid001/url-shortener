import random
import uuid

from locust import HttpUser, between, task

COUNT = 1000                                   # must match: manage.py seed_links --count 1000
CODES = [f"t{i:05d}" for i in range(1, COUNT + 1)]
HOT = CODES[:200]                              # top 20% of links get about 80% of traffic


def pick_code():
    return random.choice(HOT) if random.random() < 0.8 else random.choice(CODES)


class Reader(HttpUser):
    """Anonymous visitors following short links (about 99% of traffic)."""
    weight = 99
    wait_time = between(0.01, 0.1)

    @task
    def redirect(self):
        # allow_redirects=False: measure OUR server, not example.com
        with self.client.get(f"/{pick_code()}/", allow_redirects=False,
                             name="/[code]/", catch_response=True) as r:
            if r.status_code != 302:
                r.failure(f"expected 302, got {r.status_code}")


class Writer(HttpUser):
    """Logged-in user creating links (about 1% of traffic)."""
    weight = 1
    wait_time = between(1, 3)

    def on_start(self):
        self.client.get("/login/")
        self.client.post("/login/", {
            "username": "loadtest",
            "password": "loadtest-pass-123",
            "csrfmiddlewaretoken": self.client.cookies.get("csrftoken"),
        })

    @task
    def create(self):
        token = self.client.cookies.get("csrftoken")  # rotates on login, so read it fresh
        with self.client.post("/v1/urls/",
                              json={"long_url": f"https://example.com/new/{uuid.uuid4()}"},
                              headers={"X-CSRFToken": token},
                              name="/v1/urls/ [create]", catch_response=True) as r:
            if r.status_code != 201:
                r.failure(f"expected 201, got {r.status_code}")
