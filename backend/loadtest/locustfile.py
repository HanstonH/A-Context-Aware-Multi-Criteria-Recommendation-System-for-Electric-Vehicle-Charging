"""The simulated users (Locust).

MapUser:  someone using the map. Opens the station list once, then every 5-15 s does one
          of these, picked at random with these weights:
              8  get recommendations
              3  save a search to history
              2  read history
              2  check who's logged in
              2  open one station's details
              1  reopen the map (full station list)
              1  log in again
          STRESS=1 removes the pause, to find the most requests per second.
          TIME_SCALE=10 makes each user 10x as active, to stand in for 10x as many users.

ChatUser: someone asking the AI assistant a question every 1-3 s. How many: CHATTERS
          (default 0). Only runs when "ChatUser" is named on the command line.
"""

import os
import random
from pathlib import Path

from locust import HttpUser, between, constant, task

TOKENS = (Path(__file__).resolve().parent / ".tmp" / "tokens.txt").read_text().split()
STATION_IDS = ["TPE1733", "TPE0022", "28371994-STP6900001"]
TIMEOUT = 30  # seconds; slower than this counts as a failure


def spot():
    """A random position in greater Taipei."""
    return {"lat": 25.0 + random.random() * 0.1, "lng": 121.45 + random.random() * 0.15}


SCALE = float(os.getenv("TIME_SCALE", "1"))


class MapUser(HttpUser):
    # TIME_SCALE=10: each simulated user acts 10x as often, so N users send the traffic of
    # 10 x N real ones with only N open connections (Windows holds about 500 at most).
    wait_time = constant(0) if os.getenv("STRESS") == "1" else between(5 / SCALE, 15 / SCALE)

    def on_start(self):
        self.auth = {"Authorization": "Bearer " + random.choice(TOKENS)}
        self.client.get("/api/stations", name="GET /api/stations", timeout=TIMEOUT)

    @task(8)
    def recommend(self):
        self.client.post(
            "/api/recommend",
            json={**spot(), "battery_pct": random.randint(5, 95), "limit": 10, "lang": "zh"},
            name="POST /api/recommend",
            timeout=TIMEOUT,
        )

    @task(3)
    def save_history(self):
        self.client.post(
            "/api/history",
            json={"kind": "text", "query": random.choice(["台北101", "松山", "信義", "大安"])},
            headers=self.auth,
            name="POST /api/history",
            timeout=TIMEOUT,
        )

    @task(2)
    def read_history(self):
        self.client.get("/api/history", headers=self.auth, name="GET /api/history", timeout=TIMEOUT)

    @task(2)
    def me(self):
        self.client.get("/api/auth/me", headers=self.auth, name="GET /api/auth/me", timeout=TIMEOUT)

    @task(2)
    def station(self):
        self.client.get(
            f"/api/stations/{random.choice(STATION_IDS)}", name="GET /api/stations/<id>", timeout=TIMEOUT
        )

    @task(1)
    def reopen_map(self):
        self.client.get("/api/stations", name="GET /api/stations", timeout=TIMEOUT)

    @task(1)
    def login(self):
        i = random.randrange(len(TOKENS))
        self.client.post(
            "/api/auth/login",
            json={"email": f"user{i}@load.test", "password": "password123"},
            name="POST /api/auth/login",
            timeout=TIMEOUT,
        )


class ChatUser(HttpUser):
    wait_time = between(1, 3)
    fixed_count = int(os.getenv("CHATTERS", "0"))

    @task
    def chat(self):
        self.client.post(
            "/api/chat",
            json={**spot(), "battery_pct": 50, "message": "附近哪裡可以充電?"},
            name="POST /api/chat (fake AI)",
            timeout=TIMEOUT,
        )
